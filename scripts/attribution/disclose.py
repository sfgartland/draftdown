"""Layer 3: `attr disclose` -- the disclosure statement.

Spec §7b/§11 (`docs/superpowers/specs/2026-08-19-palimpsest-unit-identity-and-
root-granularity-design.md`): a per-file or per-project statement assembling
data that already exists in `AnalysisResult` -- token totals, live hulls,
broken-and-rewritten spans, capture gaps -- plus the two limits on the claim,
stated in the output rather than left implicit. No new analysis is computed
here: every substantive number comes from `reports.audit()` and
`reports.worklist()`, which are already tested and already the authoritative
Layer 1/2 verdicts. This module only re-presents them for a reader who is not
going to run four separate commands and reconstruct the picture themselves.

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
class DisclosureReport:
    paths: tuple[str, ...]
    has_story: bool
    ledger_tip: str
    known_agent_tokens: int
    unknown_tokens: int
    agent_totals: dict[str, int]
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
            "unknown_tokens": self.unknown_tokens,
        }

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def text(self) -> str:
        # A disclosure that overstates its own completeness is worse than no
        # disclosure (task brief) -- but the converse failure is silence
        # reading as a claim too. Where there is nothing to disclose at all,
        # say nothing, rather than manufacture a clean-looking report for a
        # file this system never saw an agent token in.
        if not self.has_story:
            return ""
        scope = ", ".join(self.paths) if self.paths else "(no files)"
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
            "SURVIVING MACHINE WORDING NOT VISIBLE ABOVE (spans where no "
            "token itself reads as agent-authored, but a live root still "
            "measures identity against it -- in addition to, not instead "
            "of, the known-agent tokens counted above):"
        )
        if self.live_spans:
            for item in self.live_spans:
                lines.append(f"  {item.path}:{item.hull_start}-{item.hull_end}")
        else:
            lines.append("  none currently measured")
        lines.append("")
        lines.append(
            "REWRITTEN (every taint root broken -- wording no longer counts "
            "as machine-authored; style check advised, see `attr worklist "
            "--broken`):"
        )
        if self.broken_spans:
            for item in self.broken_spans:
                lines.append(f"  {item.path}:{item.start}-{item.end}")
        else:
            lines.append("  none")
        if self.caveats:
            lines.append("")
            lines.append("CAPTURE GAPS:")
            for caveat in self.caveats:
                paths = ", ".join(caveat["paths"])
                lines.append(
                    f"  {caveat['capture']} commit {caveat['commit']} "
                    f"({caveat['agent']}) covers {paths}"
                )
        lines.append("")
        lines.append("LIMITS OF THIS DISCLOSURE:")
        lines.append(_PASTE_GAP)
        lines.append(_IDEATION_BOUNDARY)
        return "\n".join(lines)


def _infer_agents(result: AnalysisResult, selected: tuple[str, ...]) -> frozenset[str]:
    """Every non-reserved origin agent seen in the selected files' tokens.

    Used only when the caller (a standalone test, typically) does not supply
    `hooked_agents` -- the token layer already distinguishes an agent from
    `human`/`unknown` on its own (mirrors `runs.py`'s `_NON_AGENT_STATES`
    reasoning: this deployment's actual configured agent set can always be
    supplied explicitly; this is a fallback for callers that have none).
    """
    seen = {
        attributed.origin.agent
        for file in result.files
        if file.path in selected
        for attributed in file.tokens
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
    live_spans = tuple(item for item in live_report.items if item.hull_start is not None)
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
        live_spans,
        broken_spans,
        _caveat_dicts(result, selected),
    )
