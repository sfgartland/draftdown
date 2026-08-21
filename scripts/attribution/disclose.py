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

**Counts are reported with denominators, and the machine figure is reported
as a floor.** A count printed alone is true and unreadable: handed "26,311
known-agent tokens" with no total beside it, a reader supplies a denominator,
and the flattering one is always available. So every count here -- known-agent,
human, uncertain, unresolved -- is printed as a share of one stated total, per
artifact and for the scope, and the coverage fraction (what part of the scope
capture established an author for at all) is printed next to it. The human
total in particular was previously omitted, and that omission flatters: without
it the machine figure has nothing to be measured against. None of this is a new
measurement -- `Composition` re-sorts one `audit()` report, which is the
authoritative Layer 1 verdict and already counts every one of these states.

What the numbers must not become is an estimate. `_FLOOR` states, in prose next
to them, why the known-agent share is a lower bound: every capture failure the
system knows about (the paste gap, a hook or watcher outage, a declined bash
sweep, pre-baseline text) moves machine text OUT of the known-agent column, and
none moves human text INTO it. Hence no headline "X% machine" line anywhere in
the output.

**Agent sessions deliberately scope to current token origins plus current
(non-superseded) taint roots, not `SentenceLineage.ancestry`.** A superseded
root -- one demoted by a later re-taint -- is already surfaced in full,
per-sentence, by `attr lineage`'s ANCESTOR listing; folding that same history
into a project-wide session list here would bury "who touched this file, and
when" under every rewrite the file has ever had, rather than clarifying it.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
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
    AuditReport,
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

# Spec §11, the direction of the error. Counts alone are true and unreadable:
# a reader handed "26,311 known-agent tokens" with no denominator supplies one,
# and the flattering denominator is always available. Worse, a reader who does
# see the denominator may take the known-agent share for an estimate of how
# much of the draft the machine wrote. It is not an estimate; it is a lower
# bound, and it is a lower bound for a structural reason -- every capture
# failure this system knows about moves machine text OUT of the known-agent
# column, and no failure moves human text INTO it. Say that, in prose, next to
# the numbers, or the numbers do the reader's arguing for them.
_FLOOR = (
    "The known-agent count is a floor, not an estimate. Every way this system "
    "is known to lose sight of a token hides machine text, and none of them "
    "hides human text: prose pasted from a chat window is recorded human, "
    "because no hook claims it; an edit made while a hook or the watcher was "
    "down is recorded human or uncertain under the same presumption; a "
    "declined bash sweep leaves an agent's Bash edit to that presumption; and "
    "text already present at the baseline is recorded unresolved for reasons "
    "that have nothing to do with who wrote it. Each of those moves machine "
    "text into the human, uncertain or unresolved columns; no failure moves "
    "human text into the known-agent column. The machine share of this scope "
    "can only be higher than the recorded figure, never lower. Nothing stated "
    "here is an estimate of total machine contribution, and none of the "
    "percentages above may be read as one."
)

# The same file `attr status` reports on (`cli.py`'s status command) and the
# Bash hook appends to (`hook_snapshot.SKIP_LOG`). Read here, never written:
# a decline is a window in which an agent's Bash edit went unclaimed, so §4.6's
# presumption records that edit as the author's own writing -- a capture gap in
# exactly the sense the CAPTURE GAPS section exists to name, and one the
# statement never mentioned.
SKIP_LOG_RELATIVE = Path(".attribution") / "bash-sweep-skips.log"


def _share_value(count: int, total: int) -> float | None:
    """The percentage the text prints, rounded once, here, so `to_json()` can
    carry the identical number. A zero denominator has no share -- `None`,
    never `0.0`, which would read as "none of it" rather than "of nothing"."""
    return round(100.0 * count / total, 1) if total > 0 else None


def _share(count: int, total: int) -> str:
    value = _share_value(count, total)
    return "n/a" if value is None else f"{value:.1f}%"


def _counted(count: int, total: int) -> str:
    return f"{count} ({_share(count, total)})"


@dataclass(frozen=True)
class Composition:
    """Every surviving token in a scope, sorted by what capture established
    about it. Assembled entirely from one `audit()` report -- the authoritative
    Layer 1 verdict -- so nothing here is a second opinion about any token.

    `human` is the field whose absence flattered: without it the machine figure
    has nothing to be read against, and a reader has no way to tell whether a
    five-figure known-agent count is most of the document or a rounding error.

    `other_agent` catches an agent identity that survives in the ledger but is
    not in the configured hooked-agent set, so `known_agent_tokens` does not
    count it. That is machine text with a name on it; it is reported on its own
    line rather than folded into a total whose definition it would change.
    """

    path: str | None  # None -- the whole disclosed scope, not one artifact
    total_tokens: int
    known_agent_tokens: int
    human_tokens: int
    uncertain_tokens: int
    unknown_tokens: int
    other_agent_tokens: int
    agent_totals: dict[str, int]

    @property
    def established_tokens(self) -> int:
        """Tokens capture established an author for, machine or human."""
        return self.known_agent_tokens + self.other_agent_tokens + self.human_tokens

    @property
    def unestablished_tokens(self) -> int:
        """`unknown` (pre-baseline or conflicting history) plus `uncertain` (a
        capture-layer outage). `AuditReport.unverified_tokens` already names
        this pair and says why they belong together."""
        return self.unknown_tokens + self.uncertain_tokens

    @property
    def machine_tokens(self) -> int:
        return self.known_agent_tokens + self.other_agent_tokens

    def to_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "established_share": _share_value(
                self.established_tokens, self.total_tokens
            ),
            "established_tokens": self.established_tokens,
            "human_share": _share_value(self.human_tokens, self.total_tokens),
            "human_tokens": self.human_tokens,
            "known_agent_share": _share_value(
                self.known_agent_tokens, self.total_tokens
            ),
            "known_agent_tokens": self.known_agent_tokens,
            "other_agent_share": _share_value(
                self.other_agent_tokens, self.total_tokens
            ),
            "other_agent_tokens": self.other_agent_tokens,
            "total_tokens": self.total_tokens,
            "uncertain_share": _share_value(self.uncertain_tokens, self.total_tokens),
            "uncertain_tokens": self.uncertain_tokens,
            "unestablished_share": _share_value(
                self.unestablished_tokens, self.total_tokens
            ),
            "unestablished_tokens": self.unestablished_tokens,
            "unknown_share": _share_value(self.unknown_tokens, self.total_tokens),
            "unknown_tokens": self.unknown_tokens,
        }
        if self.path is not None:
            data["path"] = self.path
        if self.agent_totals:
            data["agent_totals"] = dict(self.agent_totals)
        return data

    @property
    def established_label(self) -> str:
        return (
            "known-agent + other agent identities + human"
            if self.other_agent_tokens
            else "known-agent + human"
        )

    @property
    def line(self) -> str:
        """The one-line per-artifact rendering. Every count carries its share
        of this file's own total, not of the project's."""
        total = self.total_tokens
        plural = "s" if total != 1 else ""
        return (
            f"{self.path}: {total} token{plural} -- "
            f"known-agent {_counted(self.known_agent_tokens, total)}, "
            + (
                f"other agent identities {_counted(self.other_agent_tokens, total)}, "
                if self.other_agent_tokens
                else ""
            )
            + f"human {_counted(self.human_tokens, total)}, "
            f"uncertain {_counted(self.uncertain_tokens, total)}, "
            f"unresolved origin {_counted(self.unknown_tokens, total)}; "
            f"established origin {_counted(self.established_tokens, total)}"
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
    # Added last, so the existing positional construction is untouched. None of
    # the four is a new measurement: `composition`/`per_artifact` re-sort one
    # `audit()` report, `capture_start` reads a `CommitInfo` already in
    # `result.commits`, and `declines` reads the file `attr status` reads.
    composition: Composition
    per_artifact: tuple[Composition, ...]
    capture_start: tuple[str, str] | None
    declines: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        return {
            "agent_totals": self.agent_totals,
            "broken_spans": [item.to_dict() for item in self.broken_spans],
            "capture_start": (
                {"commit": self.capture_start[0], "authored_at": self.capture_start[1]}
                if self.capture_start is not None
                else None
            ),
            "caveats": list(self.caveats),
            "composition": self.composition.to_dict(),
            "coverage": self.coverage,
            "declined_bash_sweeps": dict(self.declines),
            "has_story": self.has_story,
            "known_agent_tokens": self.known_agent_tokens,
            "ledger_tip": self.ledger_tip,
            "limits": {
                "ideation_boundary": _IDEATION_BOUNDARY,
                "machine_figure_is_a_floor": _FLOOR,
                "paste_gap": _PASTE_GAP,
            },
            "live_spans": [item.to_dict() for item in self.live_spans],
            "paths": list(self.paths),
            "per_artifact": [item.to_dict() for item in self.per_artifact],
            "sessions": [session.to_dict() for session in self.sessions],
            "unknown_tokens": self.unknown_tokens,
        }

    @property
    def coverage(self) -> dict[str, object]:
        """The two fractions the text asserts, computed once so prose and JSON
        cannot drift: how much of the scope has an established origin at all,
        and -- within that part -- how the writing divides. Both are derived
        from `self.composition`; neither is measured here."""
        composition = self.composition
        established = composition.established_tokens
        return {
            "established_share": _share_value(established, composition.total_tokens),
            "established_tokens": established,
            "human_share_of_established": _share_value(
                composition.human_tokens, established
            ),
            "human_tokens": composition.human_tokens,
            "known_agent_share_of_established": _share_value(
                composition.known_agent_tokens, established
            ),
            "known_agent_tokens": composition.known_agent_tokens,
            "total_tokens": composition.total_tokens,
            "unestablished_share": _share_value(
                composition.unestablished_tokens, composition.total_tokens
            ),
            "unestablished_tokens": composition.unestablished_tokens,
        }

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def _capture_start_line(self) -> str:
        """When observation began. Text already on disk at the baseline is
        recorded unresolved because it predates capture -- a fact about the
        ledger's start date, not about who wrote it -- so the unestablished
        share above cannot be weighed without this date."""
        if self.capture_start is None:
            return (
                "CAPTURE START: not recorded in this analysis -- no baseline "
                "commit appears in the replayed history, so the date on which "
                "observation began cannot be named here. Every figure below "
                "covers a period this statement is unable to state."
            )
        commit, authored_at = self.capture_start
        return (
            f"CAPTURE START: {authored_at} (baseline commit {commit}). Nothing "
            "written before that commit was observed: the prose already on "
            "disk entered the ledger as a single unresolved-origin baseline, "
            "so its unresolved status records when capture began and nothing "
            "about who wrote it."
        )

    @property
    def _composition_lines(self) -> list[str]:
        composition = self.composition
        total = composition.total_tokens
        lines = [
            "TOKEN COMPOSITION (current, token layer, no threshold -- every "
            "surviving token in scope, by what capture established about it):",
            f"  total tokens in scope: {total}",
            f"  known-agent: {_counted(composition.known_agent_tokens, total)}",
        ]
        for agent, count in composition.agent_totals.items():
            lines.append(f"    {agent}: {_counted(count, total)}")
        if composition.other_agent_tokens:
            lines.append(
                "  other agent identities (named in the ledger, not in the "
                "configured hooked-agent set, so not counted above): "
                f"{_counted(composition.other_agent_tokens, total)}"
            )
        lines.append(f"  human: {_counted(composition.human_tokens, total)}")
        lines.append(
            f"  uncertain: {_counted(composition.uncertain_tokens, total)} -- "
            "written during a capture-layer outage, so authorship was never "
            "established and cannot be claimed as the author's own"
        )
        lines.append(
            f"  unresolved origin: {_counted(composition.unknown_tokens, total)} "
            "-- pre-baseline or conflicting capture history, not evidence "
            "either way"
        )
        return lines

    @property
    def _coverage_lines(self) -> list[str]:
        composition = self.composition
        total = composition.total_tokens
        established = composition.established_tokens
        lines = [
            "ORIGIN COVERAGE (how much of the scope capture established an "
            "author for, and how that part divides):",
            f"  established origin ({composition.established_label}): "
            f"{established} of {total} ({_share(established, total)})",
            "  unestablished (unresolved origin + uncertain): "
            f"{composition.unestablished_tokens} of {total} "
            f"({_share(composition.unestablished_tokens, total)})",
        ]
        machine = (
            f"known-agent {_counted(composition.known_agent_tokens, established)}"
        )
        if composition.other_agent_tokens:
            machine += (
                ", other agent identities "
                f"{_counted(composition.other_agent_tokens, established)}"
            )
        lines.append(
            f"  of the {established} tokens with an established origin: "
            f"{machine}, human {_counted(composition.human_tokens, established)}"
        )
        return lines

    @property
    def _decline_line(self) -> str:
        """The decline log, rendered so that "we did not look" and "we looked
        and found nothing" can never be confused for each other. A missing or
        unreadable log yields a statement of that fact, never a zero."""
        declines = self.declines
        if not declines.get("read"):
            return f"  declined bash sweeps: {declines['note']}"
        count = int(declines["count"])
        if not count:
            return (
                "  declined bash sweeps: none recorded in "
                f"{SKIP_LOG_RELATIVE.as_posix()}, which is present and empty."
            )
        in_scope: dict[str, int] = dict(declines.get("in_scope_paths") or {})
        matched = sum(in_scope.values())
        if matched:
            listed = ", ".join(f"{path} ({n})" for path, n in sorted(in_scope.items()))
            verb = "names" if matched == 1 else "name"
            scoped = f"{matched} {verb} a path inside this disclosed scope: {listed}."
        else:
            scoped = "None of them names a path inside this disclosed scope."
        return (
            f"  declined bash sweeps: {count} recorded in "
            f"{SKIP_LOG_RELATIVE.as_posix()}, first {declines['first']}, last "
            f"{declines['last']}. Each is a window in which an agent's Bash "
            "edit was left unclaimed, so the audit presumption records that "
            f"edit as the author's own writing. {scoped} The log truncates "
            "command text, so an entry that names no in-scope path here may "
            "still have touched one."
        )

    @property
    def text(self) -> str:
        scope = ", ".join(self.paths) if self.paths else "(no files)"
        lines = [f"DISCLOSURE: {scope} (ledger tip={self.ledger_tip})", ""]
        # A disclosure that overstates its own completeness is worse than no
        # disclosure (task brief) -- but silence is a claim too, and printing
        # the empty string was the one rendering a reader could only take one
        # way: "this draft contains no undisclosed machine text" (final
        # review, item 3). That is exactly the inference spec §11 exists to
        # block, and `has_story=False` is exactly the paste-gap scenario --
        # prose pasted out of a chat window is captured and recorded HUMAN
        # (§4.6's presumption), so no root is minted and the token layer
        # reads clean. So say what was and was not found, in scope, and then
        # render the same sections the storied case renders: the denominators,
        # the coverage fraction, the capture-start date and the decline log
        # are what stop "nothing was found" reading as "there is nothing."
        if not self.has_story:
            lines.append(
                f"No hooked-agent contribution is recorded for {scope} at "
                f"ledger tip {self.ledger_tip}: no known-agent token "
                "survives in this scope, and no taint root -- live or "
                "broken -- is measured in it. That is a statement about "
                "what capture saw, not a clean bill of health. Read it "
                "against the composition, the coverage and the limits below, "
                "which say what this silence can and cannot rule out."
            )
            lines.append("")
        lines.append(self._capture_start_line)
        lines.append("")
        lines.extend(self._composition_lines)
        lines.append("")
        lines.append("PER ARTIFACT (the same composition, one line per file in scope):")
        if self.per_artifact:
            for item in self.per_artifact:
                lines.append(f"  {item.line}")
        else:
            lines.append("  no files in scope")
        lines.append("")
        lines.extend(self._coverage_lines)
        lines.append("")
        lines.append("WHY THE MACHINE FIGURE IS A FLOOR:")
        lines.append(_FLOOR)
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
        # Two sources, labelled: the ledger's own reduced-confidence commits,
        # and the on-disk decline log. An unlabelled "none" sitting directly
        # under the header, with a decline count on the next line, is the one
        # arrangement a reader can take for "no capture gaps" while the very
        # next sentence names some.
        lines.append("CAPTURE GAPS:")
        if self.caveats:
            lines.append("  ledger caveats (commits whose capture confidence is reduced):")
            for caveat in self.caveats:
                paths = ", ".join(caveat["paths"])
                lines.append(
                    f"    {caveat['capture']} commit {caveat['commit']} "
                    f"({caveat['agent']}) covers {paths}"
                )
        else:
            lines.append(
                "  ledger caveats (commits whose capture confidence is "
                "reduced): none"
            )
        lines.append(self._decline_line)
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


def _composition(report: AuditReport, path: str | None) -> Composition:
    """Re-sort one `audit()` report into the four columns a reader needs.

    Every figure is lifted straight off the report: `known_agent_tokens`,
    `uncertain_tokens` and `unknown_tokens` are its own properties, `human`
    and the per-agent rows are entries in its `totals`, and the denominator is
    the sum of `totals` -- which is the count of tokens `audit()` itself
    iterated. Nothing is recomputed and no token is classified twice.
    """
    totals = report.totals
    total = sum(totals.values())
    known_agent = report.known_agent_tokens
    human = totals.get("human", 0)
    # Whatever is left over is an agent identity present in the ledger but
    # absent from the configured hooked-agent set. Deriving it by subtraction
    # rather than by re-scanning tokens keeps the four columns exhaustive by
    # construction: they always sum to the stated total.
    other = total - known_agent - human - report.uncertain_tokens - report.unknown_tokens
    return Composition(
        path,
        total,
        known_agent,
        human,
        report.uncertain_tokens,
        report.unknown_tokens,
        other,
        {
            agent: totals[agent]
            for agent in report.hooked_agents
            if totals.get(agent)
        },
    )


def _capture_start(result: AnalysisResult) -> tuple[str, str] | None:
    """`(commit, authored_at)` of the ledger baseline, or `None`.

    `ledger_reader` requires the first content event to be the unknown
    baseline and refuses any later one, so the first `capture == "baseline"`
    commit in `result.commits` is the date observation began. Read, never
    derived: a `CommitInfo` already in the replayed result.
    """
    for commit in result.commits:
        if commit.capture == "baseline":
            return (commit.commit, commit.authored_at)
    return None


def _names_path(line: str, path: str) -> bool:
    """Deliberately liberal, matching `hook_snapshot.paths_named_in`: a full
    relative path or a bare file name counts. A false positive costs the
    reader one look at a log line; a false negative leaves a decline over the
    submitted draft unmentioned, which is the error this section exists to
    prevent."""
    return path in line or PurePosixPath(path).name in line


def _read_declines(vault: Path | None, selected: tuple[str, ...]) -> dict[str, object]:
    """Summarise `.attribution/bash-sweep-skips.log` -- the file `attr status`
    reads -- without ever letting a missing log render as a zero.

    Each line is one declined Bash sweep: the hook saw a write-shaped command,
    could not safely claim the dirty files for the agent, and left them to
    §4.6's presumption, which records them as the author's own writing. That is
    a capture gap in the strict sense, and it is the only one whose evidence
    lives outside the ledger.
    """
    if vault is None:
        return {
            "read": False,
            "count": None,
            "first": None,
            "last": None,
            "in_scope_paths": {},
            "note": (
                "not inspected -- this report was assembled without a vault "
                f"path, so the log at {SKIP_LOG_RELATIVE.as_posix()} was never "
                "opened. Read that as unknown, not as zero."
            ),
        }
    target = Path(vault) / SKIP_LOG_RELATIVE
    try:
        raw = target.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {
            "read": False,
            "count": None,
            "first": None,
            "last": None,
            "in_scope_paths": {},
            "note": (
                f"no log is present at {SKIP_LOG_RELATIVE.as_posix()}. That "
                "may mean no sweep was ever declined, or that the log was "
                "never written, or that it was moved or deleted; the three "
                "cannot be told apart from here, so no count is claimed."
            ),
        }
    except OSError as exc:
        return {
            "read": False,
            "count": None,
            "first": None,
            "last": None,
            "in_scope_paths": {},
            "note": (
                f"the log at {SKIP_LOG_RELATIVE.as_posix()} could not be read "
                f"({exc.strerror or exc}), so no count is claimed. Read that "
                "as unknown, not as zero."
            ),
        }
    lines = [line for line in raw.splitlines() if line.strip()]
    in_scope: Counter[str] = Counter()
    for line in lines:
        for path in selected:
            if _names_path(line, path):
                in_scope[path] += 1
    return {
        "read": True,
        "count": len(lines),
        # Each entry is written `<ISO timestamp> <message>` and appended, so
        # the first and last lines bound the period the log covers.
        "first": lines[0].split(" ", 1)[0] if lines else None,
        "last": lines[-1].split(" ", 1)[0] if lines else None,
        "in_scope_paths": dict(sorted(in_scope.items())),
        "note": "",
    }


def disclose(
    result: AnalysisResult,
    paths: Iterable[str] | None = None,
    *,
    hooked_agents: Iterable[str] | None = None,
    thresholds: dict[str, float] | None = None,
    vault: Path | None = None,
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
        _composition(audit_report, None),
        tuple(
            # One `audit()` per file, so each artifact's counts carry its own
            # denominator. `audit()` is the authoritative Layer 1 verdict and
            # is scoped by exactly this argument everywhere else in the
            # codebase; calling it per path re-presents what it already
            # computes rather than partitioning anything by hand here.
            _composition(
                audit(result, (path,), False, hooked_agents=known_sorted), path
            )
            for path in selected
        ),
        _capture_start(result),
        _read_declines(vault, selected),
    )
