"""Layer 3: `attr disclose` -- the disclosure statement.

Spec §7b/§11 (`docs/superpowers/specs/2026-08-19-palimpsest-unit-identity-and-
root-granularity-design.md`): a per-file or per-project statement assembling
data that already exists in `AnalysisResult` -- agent sessions and commits,
token totals, live hulls, broken-and-rewritten spans, capture gaps -- plus
the two limits on the claim, stated in the output rather than left implicit.
No new analysis is computed here: every substantive number comes from
`reports.audit()` and `reports.worklist()`, which are already tested and
already the authoritative Layer 1/2 verdicts. This module only re-presents
them for a reader who is not going to run four separate commands and
reconstruct the picture themselves.

**The gate is deliberately not `reports._is_open_descent`.** That gate requires
a token-clean sentence (zero known-agent tokens AND zero unknown tokens) that
still measurably descends from a root -- on a corpus that is 96% `unknown`
(spec §1), almost every sentence has an unknown token somewhere nearby, so
`_is_open_descent` is nearly always False even where there is plainly a story
to tell (a known-agent token sitting right next to an unknown one is the
common case, not the rare one). Gating disclosure on it would produce an empty
statement for a file full of agent tokens. The gate here is "anything with a
story to disclose": any known-agent token (token layer, no threshold), any
currently-live taint root, or any taint root that has broken (both threshold-
governed, Layer 2) -- checked directly against `result.lineages`, not proxied
through worklist item shape, so the answer does not depend on incidental hull
nullness.

**Agent sessions deliberately scope to current token origins plus current
(non-superseded) taint roots, not `SentenceLineage.ancestry`.** A superseded
root -- one demoted by a later re-taint -- is already surfaced in full,
per-sentence, by `attr lineage`'s ANCESTOR listing; folding that same history
into a project-wide session list here would bury "who touched this file, and
when" under every rewrite the file has ever had, rather than clarifying it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from attribution.breakrule import is_broken
from attribution.config import DEFAULT_THRESHOLDS
from attribution.models import AnalysisResult
from attribution.reports import (
    _RESERVED_STATES,
    _caveat_dicts,
    _compact_json,
    _format_hull,
    _known_agents,
    _selected_paths,
    WorkItem,
    audit,
    worklist,
)
from attribution.runs import WATERMARK_CAVEATS

# Spec §11, first limit ("the material one"): §4.6's presumption is "any
# post-baseline in-scope change not claimed by an agent hook is human", and
# `watcher_core.py` implements exactly that -- text pasted from a chat window
# is captured and recorded as human-authored, not unknown, because no hook
# claimed it, so no root is ever minted for it. This is the worst case the
# system can produce under the author's own standard (spec §2a): verbatim
# machine prose, recorded as the author's own, reported clean. Say what the
# claim actually is, not what a reader might infer it to be.
_PASTE_GAP = (
    "This system tracks machine text that entered through a hooked agent. "
    "Text pasted from a chat window is captured and recorded as "
    "human-authored -- not unknown -- because no hook claimed it, so no root "
    "is minted for it and nothing in this statement can surface it. The "
    'claim this disclosure supports is "machine text that entered through a '
    'hooked agent is tracked", not "this draft contains no undisclosed '
    'machine text." The only mechanical check against this gap would be a '
    "watermark scan over the human- and baseline-attributed spans; `attr "
    "runs` does not provide it -- it reports only spans already attributed "
    "to a hooked agent, not the human-labelled spans this gap lives in. "
    "Such a scan, if built, would carry the same weaknesses `attr runs` "
    "states for the agent side: a run of tens of tokens, the provider's own "
    "detection key, degraded reliability under heavy interleaved revision, "
    f"and {WATERMARK_CAVEATS[-1]}"
)

# Spec §11, second limit: if a model supplies an outline or a line of
# argument in conversation and the author types every word themselves, no
# token is agent-authored and the ledger is blind in principle -- not a bug,
# since spec §2a rules ideation out of scope by the author's own standard.
# State it anyway, or a reader may infer the ledger's silence means nothing
# happened.
_IDEATION_BOUNDARY = (
    "The ideation boundary: if a model supplies an outline or a line of "
    "argument in conversation and the author types out every word, no token "
    "is agent-authored, so this ledger has nothing to see and nothing to "
    "disclose. That is by design, not a gap in capture -- ideas arriving "
    "from a model in conversation are not tracked; what is tracked is "
    "machine-written text that is still present."
)


@dataclass(frozen=True)
class AgentSession:
    """One `(agent, commit)` currently visible in the disclosed scope, with
    the `CommitInfo` metadata that names when it happened and how it was
    captured. Not a UI "session" grouping -- one row per commit, since that
    is the unit `CommitInfo` actually carries."""

    agent: str
    commit: str
    authored_at: str
    capture: str

    def to_dict(self) -> dict[str, object]:
        return {
            "agent": self.agent,
            "authored_at": self.authored_at,
            "capture": self.capture,
            "commit": self.commit,
        }


def _surviving(item: WorkItem) -> str:
    """The " (N agent tokens still present)" annotation for a REWRITTEN row.

    A broken root is a Layer 2 claim about WORDING; it says nothing about
    whether the span is token-clean, and the branch already knows this (see
    `test_descent_integration.py::test_broken_worklist_can_include_a_sentence
    _with_surviving_agent_tokens`, and spec §4.1's recorded split caveat,
    where a bare sentence split breaks a lineage over wording no word of
    which changed). `attr worklist --broken` survives the mismatch because
    its rows carry an `agent_tokens` column; `disclose` dropped it, so
    verbatim machine bytes became invisible under a header that positively
    claimed the span was rewritten -- at exactly the layer meant for a
    supervisor (final review, item 1). Unresolved-origin tokens are named
    too: `unknown` is not evidence either way, but it is likewise not
    evidence of a rewrite.

    Presentational only. Nothing here changes which spans `worklist(broken=
    True)` selects, or any measurement behind them.
    """
    surviving = []
    if item.agent_tokens:
        plural = "s" if item.agent_tokens != 1 else ""
        surviving.append(f"{item.agent_tokens} agent token{plural} still present")
    if item.unknown_tokens:
        plural = "s" if item.unknown_tokens != 1 else ""
        surviving.append(
            f"{item.unknown_tokens} unresolved-origin token{plural} still present"
        )
    return f" ({'; '.join(surviving)})" if surviving else ""


@dataclass(frozen=True)
class DisclosureReport:
    paths: tuple[str, ...]
    has_story: bool
    ledger_tip: str
    known_agent_tokens: int
    unknown_tokens: int
    agent_totals: dict[str, int]
    sessions: tuple[AgentSession, ...]
    live_spans: tuple[WorkItem, ...]
    broken_spans: tuple[WorkItem, ...]
    caveats: tuple[dict[str, object], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "agent_totals": self.agent_totals,
            "broken_spans": [item.to_dict() for item in self.broken_spans],
            "caveats": list(self.caveats),
            "has_story": self.has_story,
            "known_agent_tokens": self.known_agent_tokens,
            "ledger_tip": self.ledger_tip,
            "limits": {"ideation_boundary": _IDEATION_BOUNDARY, "paste_gap": _PASTE_GAP},
            "live_spans": [item.to_dict() for item in self.live_spans],
            "paths": list(self.paths),
            "sessions": [session.to_dict() for session in self.sessions],
            "unknown_tokens": self.unknown_tokens,
        }

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def text(self) -> str:
        scope = ", ".join(self.paths) if self.paths else "(no files)"
        # A disclosure that overstates its own completeness is worse than no
        # disclosure (task brief) -- but silence is a claim too, and printing
        # the empty string was the one rendering a reader could only take one
        # way: "this draft contains no undisclosed machine text" (final
        # review, item 3). That is exactly the inference spec §11 exists to
        # block, and `has_story=False` is exactly the paste-gap scenario --
        # prose pasted out of a chat window is captured and recorded HUMAN
        # (§4.6's presumption), so no root is minted and the token layer
        # reads clean. So say what was and was not found, in scope, and then
        # state the two limits, rather than manufacture either a
        # clean-looking report or a silence that reads as one.
        if not self.has_story:
            return "\n".join(
                [
                    f"DISCLOSURE: {scope} (ledger tip={self.ledger_tip})",
                    "",
                    f"No hooked-agent contribution is recorded for {scope} at "
                    f"ledger tip {self.ledger_tip}: no known-agent token "
                    "survives in this scope, and no taint root -- live or "
                    "broken -- is measured in it. That is a statement about "
                    "what capture saw, not a clean bill of health. Read it "
                    "against the limits below, which say what this silence "
                    "can and cannot rule out.",
                    "",
                    "LIMITS OF THIS DISCLOSURE:",
                    _PASTE_GAP,
                    _IDEATION_BOUNDARY,
                ]
            )
        lines = [f"DISCLOSURE: {scope} (ledger tip={self.ledger_tip})", ""]
        lines.append("TOKEN TOTALS (current, token layer, no threshold):")
        lines.append(f"  known-agent: {self.known_agent_tokens}")
        for agent, count in self.agent_totals.items():
            lines.append(f"    {agent}: {count}")
        lines.append(
            f"  unresolved origin (unknown): {self.unknown_tokens} -- "
            "pre-baseline or conflicting capture history, not evidence "
            "either way"
        )
        lines.append("")
        lines.append(
            "AGENT SESSIONS (commits currently touching this scope -- agent, "
            "commit, when, how captured):"
        )
        if self.sessions:
            for session in self.sessions:
                lines.append(
                    f"  {session.agent}\t{session.commit}\t"
                    f"{session.authored_at}\t{session.capture}"
                )
        else:
            lines.append("  none")
        lines.append("")
        lines.append(
            "SURVIVING MACHINE WORDING NOT VISIBLE ABOVE (spans where no "
            "token itself reads as agent-authored, but a live root still "
            "measures identity against it -- in addition to, not instead "
            "of, the known-agent tokens counted above):"
        )
        if self.live_spans:
            for item in self.live_spans:
                # `_format_hull`, never raw interpolation: a root that has
                # measured nothing carries `(None, None)`, which prints as
                # the literal `path:None-None` otherwise (final review,
                # item 7).
                lines.append(
                    f"  {item.path}:{_format_hull(item.hull_start, item.hull_end)}"
                )
        else:
            lines.append("  none currently measured")
        lines.append("")
        lines.append(
            "REWRITTEN (every measured taint root broken; surviving agent "
            "tokens, where noted, are still counted above -- a break is a "
            "claim about WORDING, not a guarantee the span is token-clean; "
            "style check advised, see `attr worklist --broken`):"
        )
        if self.broken_spans:
            for item in self.broken_spans:
                lines.append(f"  {item.path}:{item.start}-{item.end}{_surviving(item)}")
        else:
            lines.append("  none")
        lines.append("")
        lines.append("CAPTURE GAPS:")
        if self.caveats:
            for caveat in self.caveats:
                paths = ", ".join(caveat["paths"])
                lines.append(
                    f"  {caveat['capture']} commit {caveat['commit']} "
                    f"({caveat['agent']}) covers {paths}"
                )
        else:
            lines.append("  none")
        lines.append("")
        lines.append("LIMITS OF THIS DISCLOSURE:")
        lines.append(_PASTE_GAP)
        lines.append(_IDEATION_BOUNDARY)
        return "\n".join(lines)


def _infer_agents(result: AnalysisResult, selected: tuple[str, ...]) -> frozenset[str]:
    """Every non-reserved agent identity visible in the selected paths, from
    either current token origins or a current taint root -- the same two
    sources `_agent_touch_commits` reads. A root can name an agent with no
    currently-surviving token of its own (the sentence was rewritten, but the
    root's identity still holds or has broken), so token origins alone would
    under-count here.

    Used only when the caller (a standalone test, typically) does not supply
    `hooked_agents` -- this deployment's actual configured agent set can
    always be supplied explicitly; this is a fallback for callers that have
    none.
    """
    seen = {
        attributed.origin.agent
        for file in result.files
        if file.path in selected
        for attributed in file.tokens
    }
    seen |= {
        root.agent
        for record in result.lineages
        if record.path in selected
        for root in record.roots
    }
    return frozenset(seen - _RESERVED_STATES)


def _has_root_of_kind(
    result: AnalysisResult,
    selected: tuple[str, ...],
    thresholds: dict[str, float],
    *,
    broken: bool,
) -> bool:
    """True if any taint root in the selected paths is currently broken (or,
    with `broken=False`, currently live) -- checked one root at a time, never
    "every root in the sentence", so a sentence with one live and one broken
    root still counts for both."""
    for record in result.lineages:
        if record.path not in selected:
            continue
        for frontier in record.frontiers:
            if is_broken(frontier, thresholds) == broken:
                return True
    return False


def _agent_touch_commits(
    result: AnalysisResult, selected: tuple[str, ...], known: frozenset[str]
) -> dict[str, set[str]]:
    """`agent -> {commit sha, ...}` for every commit currently visible in the
    selected paths for that agent -- from current token origins (an unedited
    agent-authored span) and current taint roots (a root whose origin token
    no longer survives because the sentence was rewritten, but the root still
    names the commit that touched it). See the module docstring for why
    superseded ancestry is deliberately excluded.
    """
    by_agent: dict[str, set[str]] = {}
    for file in result.files:
        if file.path not in selected:
            continue
        for attributed in file.tokens:
            agent = attributed.origin.agent
            if agent in known:
                by_agent.setdefault(agent, set()).add(attributed.origin.commit)
    for record in result.lineages:
        if record.path not in selected:
            continue
        for root in record.roots:
            if root.agent in known:
                by_agent.setdefault(root.agent, set()).add(root.commit)
    return by_agent


def _sessions(
    result: AnalysisResult,
    selected: tuple[str, ...],
    known_sorted: list[str],
) -> tuple[AgentSession, ...]:
    commit_lookup = {commit.commit: commit for commit in result.commits}
    commit_order = {commit.commit: index for index, commit in enumerate(result.commits)}
    touches = _agent_touch_commits(result, selected, frozenset(known_sorted))
    return tuple(
        AgentSession(
            agent,
            commit,
            commit_lookup[commit].authored_at,
            commit_lookup[commit].capture,
        )
        for agent in known_sorted
        for commit in sorted(
            touches.get(agent, ()),
            key=lambda commit: commit_order.get(commit, len(commit_order)),
        )
        # A commit named by a token origin or a root is always expected to
        # resolve against `result.commits` in a real analysis; a caller that
        # hands over an incomplete `commits` tuple (common in a standalone
        # test fixture) simply gets no session row for it, rather than a
        # crash or a fabricated one.
        if commit in commit_lookup
    )


def disclose(
    result: AnalysisResult,
    paths: Iterable[str] | None = None,
    *,
    hooked_agents: Iterable[str] | None = None,
    thresholds: dict[str, float] | None = None,
) -> DisclosureReport:
    """Assemble the Layer 3 disclosure statement for `paths` (`None` = every
    file currently in `result` -- the per-project statement; a specific path
    tuple -- the per-file statement).

    Computes nothing that `audit()`/`worklist()` do not already compute.
    """
    selected = _selected_paths(result, paths)
    resolved_thresholds = thresholds if thresholds is not None else DEFAULT_THRESHOLDS
    known = (
        frozenset(_known_agents(hooked_agents))
        if hooked_agents is not None
        else _infer_agents(result, selected)
    )
    known_sorted = sorted(known)

    audit_report = audit(result, selected, False, hooked_agents=known_sorted)
    live_report = worklist(
        result, selected, False, hooked_agents=known_sorted, thresholds=resolved_thresholds
    )
    broken_report = worklist(
        result,
        selected,
        False,
        hooked_agents=known_sorted,
        thresholds=resolved_thresholds,
        broken=True,
    )
    # `live_report.items` is the FULL non-broken worklist -- every status,
    # not just the token-clean "descended" tier. An ordinary, unedited,
    # agent-authored sentence gets a real hull too (`_work_item` calls
    # `_sentence_hull` unconditionally), so filtering on `hull_start is not
    # None` alone double-counts it: once under TOKEN TOTALS (it has agent
    # tokens) and again here, under a header that specifically promises "no
    # token itself reads as agent-authored". Only `status == "descended"` --
    # equivalently `agent_tokens == 0 and unknown_tokens == 0`, exactly what
    # `_descended_work_item` already guarantees -- belongs in this section.
    live_spans = tuple(item for item in live_report.items if item.status == "descended")
    broken_spans = broken_report.items

    has_story = bool(
        audit_report.known_agent_tokens
        or _has_root_of_kind(result, selected, resolved_thresholds, broken=False)
        or _has_root_of_kind(result, selected, resolved_thresholds, broken=True)
    )

    agent_totals = {
        agent: audit_report.totals[agent]
        for agent in known_sorted
        if audit_report.totals.get(agent)
    }

    return DisclosureReport(
        selected,
        has_story,
        result.ledger_tip,
        audit_report.known_agent_tokens,
        audit_report.unknown_tokens,
        agent_totals,
        _sessions(result, selected, known_sorted),
        live_spans,
        broken_spans,
        _caveat_dicts(result, selected),
    )
