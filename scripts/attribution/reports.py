"""Read-only renderers for the deterministic token-origin graph."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Container, Iterable, Literal

from attribution.breakrule import is_broken, resolve
from attribution.config import RESERVED_AGENT_STATES
from attribution.lineage import hull_indices
from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AttributedToken,
    OriginRef,
    SentenceLineage,
    Unit,
)
from attribution.tokenizer import PROSE_BUCKETS

# The ONE prose vocabulary (plan Global Constraint: do not introduce a second
# bucket vocabulary). This was an independently written
# `frozenset(("body", "proper_footnote"))` until the final review (item 6);
# an alias costs nothing and removes the drift risk between what `audit
# --submitted-only` counts and what `tokenizer.prose_indices` treats as
# submitted prose.
_SUBMITTED_BUCKETS = PROSE_BUCKETS
# The ONE agent-state vocabulary too: `uncertain` joined `human`/`unknown` as a
# reserved state, so a hardcoded pair here would silently promote a capture
# outage to a known agent.
_RESERVED_STATES = RESERVED_AGENT_STATES

# Fix round 3 (final review, item 3): on the real draft, 15 of 20
# `descended=False` verdicts were artefacts of the descent overlay itself
# (see `lineage._retaints`, fix round 3 item 6) -- "not descended" invites
# reading as "cleaned", which is exactly the wrong inference. `attr audit`,
# not `attr lineage`, is what a submission stands or falls on.
_DESCENT_ADVISORY_FOOTER = (
    "NOTE: descent is advisory, not a verdict -- `attr audit` is the "
    "authoritative check on surviving tokens."
)

# D6: the `descended` tier is not just empirically empty on this vault's
# corpus, it is nearly unreachable *by construction* -- say so where the
# worklist is read, rather than presenting a dead tier as a working feature
# (spec §6/D6). `_is_open_descent` requires zero agent tokens and zero
# unknown tokens; verbatim-retyped machine prose exact-rematches in
# `_inherit_units` and gets its agent origin back, which lands it in the
# `tainted`/`mixed` tier instead. Reaching `descended` needs an alignment
# accident -- an edit that destroys token-level identity while the root's
# signals still hold -- not routine retyping. Build nothing on this tier
# firing reliably.
_WORKLIST_TIER_LEGEND = (
    "TIERS: tainted/mixed (a known-agent token is present) rank above "
    "unknown (no known-agent token, but an unresolved-origin token) rank "
    "above descended (token-clean, yet a live taint root still measures "
    "identity above threshold). The descended tier requires a sentence with "
    "no agent token and no unknown token, which is nearly unreachable by "
    "construction on a corpus that reads mostly unknown: verbatim-retyped "
    "machine prose exact-rematches and lands in the tainted tier instead, "
    "so reaching descended needs an alignment accident, not routine "
    "retyping."
)

# A break is a falsifiable claim -- "this span no longer carries machine
# wording" -- and freshly broken spans are exactly where style residue would
# hide (spec Part 4, "`--broken` view and style handoff"). This line is a
# POINTER to the author's own separately-run `style_arbiter.py`, never a
# verdict computed or imported here: strictly one-directional, so a style
# judgement can never enter attribution output and read as provenance
# clearance.
_BROKEN_STYLE_ADVISORY = "rewritten -- style check advised (see style_arbiter.py)"


def _compact_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _selected_paths(
    result: AnalysisResult, paths: Iterable[str] | None
) -> tuple[str, ...]:
    available = {file.path for file in result.files}
    requested = available if paths is None else set(paths)
    return tuple(sorted(available & requested))


# A maximal run of this length or shorter is reported as a fragment. Isolated
# one- and two-token agent runs are usually artefacts of `_inherit_local`, which
# inherits any `SequenceMatcher` equal-run: replace a paragraph wholesale and the
# stray "the"/"of" still align against the new prose. They are NOT reclassified,
# because dropping them would move agent tokens into `human` -- the false-clean
# direction, and the one error this tool must never make. They are only labelled,
# so a failing audit can be read for whether it is substantive.
_FRAGMENT_MAX_RUN = 2


def _agent_fragment_tokens(
    tokens: Iterable[AttributedToken], known: Container[str]
) -> int:
    """Count agent tokens sitting in isolated runs of `_FRAGMENT_MAX_RUN` or less."""
    fragments = 0
    run = 0
    previous_key = None
    for position, attributed in enumerate(tokens):
        origin = attributed.origin
        key = (
            (origin.agent, origin.commit, origin.path, origin.token_index - position)
            if origin.agent in known
            else None
        )
        if key is not None and key == previous_key:
            run += 1
        else:
            if previous_key is not None and run <= _FRAGMENT_MAX_RUN:
                fragments += run
            run = 1 if key is not None else 0
        previous_key = key
    if previous_key is not None and run <= _FRAGMENT_MAX_RUN:
        fragments += run
    return fragments


def _known_agents(hooked_agents: Iterable[str]) -> tuple[str, ...]:
    """Return configured agent keys without inspecting surviving token states."""
    return tuple(sorted(set(hooked_agents) - _RESERVED_STATES))


def _included(attributed: AttributedToken, submitted_only: bool) -> bool:
    return not submitted_only or attributed.token.bucket in _SUBMITTED_BUCKETS


def _origin_ref_dict(origin: OriginRef) -> tuple[dict[str, object], ...]:
    refs = origin.candidates or (
        # Attribution is reported from the token's source reference, never a
        # ledger commit author.  Candidates already encode divergent sources.
        origin,
    )
    unique = {(ref.agent, ref.commit, ref.path, ref.token_index) for ref in refs}
    return tuple(
        {
            "agent": agent,
            "commit": commit,
            "path": path,
            "token_index": token_index,
        }
        for agent, commit, path, token_index in sorted(unique)
    )


def _caveat_dicts(
    result: AnalysisResult, paths: tuple[str, ...]
) -> tuple[dict[str, object], ...]:
    selected = set(paths)
    return tuple(
        {
            "agent": caveat.agent,
            "capture": caveat.capture,
            "commit": caveat.commit,
            "paths": list(caveat.paths),
        }
        for caveat in result.caveats
        if selected.intersection(caveat.paths)
    )


def _lineage_by_sentence(
    result: AnalysisResult, path: str
) -> dict[int, SentenceLineage]:
    """Index one path's sentence lineages by position in `file.sentences`.

    `LineageTracker.observe` enumerates a path's sentences 0-based on every
    snapshot, and the final observation of a surviving path is exactly the
    `AnalyzedFile` held in `result.files` — so `sentence_index` lines up with
    `enumerate(file.sentences)` with no further translation needed.
    """
    return {
        lineage.sentence_index: lineage
        for lineage in result.lineages
        if lineage.path == path
    }


def _sentence_indices(
    file: AnalyzedFile, start_token: int, end_token: int
) -> tuple[int, ...]:
    """Every sentence position fully contained in a token range.

    A sentence unit's own range yields just itself; a paragraph's range yields
    every sentence it contains, in order.
    """
    return tuple(
        index
        for index, sentence in enumerate(file.sentences)
        if sentence.start_token >= start_token and sentence.end_token <= end_token
    )


def _resolve_descent(
    by_sentence: dict[int, SentenceLineage],
    indices: tuple[int, ...],
    thresholds: dict[str, float],
) -> tuple[bool, float]:
    """Combine `breakrule.resolve()` across several sentences.

    A span spanning several sentences reports descended if any of them still
    is, at the strongest signal among those that do — never derived from
    lineage *absence*, only from what the lineages that exist say.

    The returned signal keeps full precision: this value is stored as-is in
    JSONL/JSON output, and three-decimal formatting is applied only where a
    report renders it as text or TSV.
    """
    descended = False
    best = 0.0
    for index in indices:
        lineage = by_sentence.get(index)
        if lineage is None:
            continue
        item_descended, signal = resolve(lineage, thresholds)
        if item_descended:
            descended = True
            best = max(best, signal)
    return descended, best if descended else 0.0


def _root_descendants(record: SentenceLineage) -> tuple[tuple[int, ...], ...]:
    """`record.descendants`, one tuple per root -- defensively padded.

    `descendants` carries a default of `()` (spec: kept last, for backward
    compatibility with hand-built `SentenceLineage`s that predate Phase 3's
    descendant tracking, mirroring `AnalysisResult.lineages`). Reading it
    positionally against `roots` would raise on any such record; treating an
    unpopulated or mismatched tuple as "no descendants recorded for any root"
    is the same reading `_signals` gives an empty set -- an empty hull, never
    a crash.
    """
    if len(record.descendants) == len(record.roots):
        return record.descendants
    return tuple(() for _ in record.roots)


def _hull_span(
    file: AnalyzedFile, sentence: Unit, descendants: tuple[int, ...]
) -> tuple[int | None, int | None]:
    """One root's hull as character offsets, via `lineage.hull_indices`.

    The ONE place hull character offsets are derived -- indices come from
    `hull_indices` (the one place a hull is computed) and are turned into
    offsets via `Token.start`/`Token.end`, never by re-deriving a min/max
    over the descendants ourselves. `(None, None)` for an empty descendant
    set: a freshly minted root has measured nothing, and `(0, 0)` would read
    as a real span at the start of the file.
    """
    indices = hull_indices(
        file.tokens, frozenset(descendants), sentence.start_token, sentence.end_token
    )
    if not indices:
        return None, None
    return file.tokens[indices[0]].token.start, file.tokens[indices[-1]].token.end


def _sentence_hull(
    file: AnalyzedFile,
    by_sentence: dict[int, SentenceLineage],
    sentence_index: int,
    thresholds: dict[str, float],
) -> tuple[int | None, int | None]:
    """The span of currently surviving machine wording for one sentence.

    Unions the hull indices of every root whose identity still holds under
    `thresholds` -- mirroring `_resolve_descent`'s "any live root" reading of
    a sentence's `descent`/`max_signal` fields, so a `WorkItem`'s hull never
    disagrees with its own descent verdict about which roots count. A broken
    root contributes nothing: its identity claim no longer holds, so its
    survivors are not "still carries machine wording" for this report.
    """
    record = by_sentence.get(sentence_index)
    if record is None:
        return None, None
    sentence = file.sentences[sentence_index]
    merged: set[int] = set()
    for _root, frontier, descendants in zip(
        record.roots, record.frontiers, _root_descendants(record), strict=True
    ):
        if is_broken(frontier, thresholds):
            continue
        merged.update(
            hull_indices(
                file.tokens,
                frozenset(descendants),
                sentence.start_token,
                sentence.end_token,
            )
        )
    if not merged:
        return None, None
    ordered = sorted(merged)
    return file.tokens[ordered[0]].token.start, file.tokens[ordered[-1]].token.end


def _format_signal(descended: bool, signal: float) -> str:
    """Render a resolved descent signal for TSV/text output.

    `breakrule.resolve()` reports `(True, 0.0)` for a root whose frontier is
    empty -- a sentence freshly authored by an agent, nothing measured
    against it yet.  That is the MOST descended a sentence can be, but a bare
    `0.000` reads as *barely* descended, the opposite inference.  Signals are
    non-negative by construction (spec §6.2, each in `[0, 1]`), so `descended
    and signal == 0.0` can only arise this way -- combining several sentences
    (`_resolve_descent`) preserves the same reading, since it is exactly the
    case where no contributing sentence had anything real to report either.

    Render-layer only: the stored value and every JSON/JSONL renderer keep
    the raw `0.0` untouched, so nothing here can lose precision that a
    downstream consumer might need.
    """
    if descended and signal == 0.0:
        return "n/a"
    return f"{signal:.3f}"


def _format_hull(hull_start: int | None, hull_end: int | None) -> str:
    """Render a hull span for text output.

    `None` means the descendant set behind it is empty -- a freshly minted
    root has measured nothing yet, or every live root's identity has broken.
    Rendered as `(none)`, never `0-0`, which would read as a real span
    anchored at the start of the file.
    """
    if hull_start is None or hull_end is None:
        return "(none)"
    return f"{hull_start}-{hull_end}"


@dataclass(frozen=True)
class AuditReport:
    paths: tuple[str, ...]
    submitted_only: bool
    hooked_agents: tuple[str, ...]
    totals: dict[str, int]
    by_bucket: dict[str, int]
    caveats: tuple[dict[str, object], ...]
    baseline_unknown_tokens: int
    conflict_unknown_tokens: int
    ledger_tip: str
    drift_paths: tuple[str, ...] = ()
    submitted_totals: dict[str, int] | None = None
    submitted_unknown_tokens: int = 0
    uncertain_tokens: int = 0
    submitted_uncertain_tokens: int = 0
    agent_fragment_tokens: int = 0

    @property
    def known_agent_tokens(self) -> int:
        return sum(self.totals.get(agent, 0) for agent in self.hooked_agents)

    @property
    def submitted_known_agent_tokens(self) -> int:
        totals = self.submitted_totals or {}
        return sum(totals.get(agent, 0) for agent in self.hooked_agents)

    @property
    def unknown_tokens(self) -> int:
        return self.baseline_unknown_tokens + self.conflict_unknown_tokens

    @property
    def unverified_tokens(self) -> int:
        """Tokens whose origin was never established, by either route.

        `unknown` is pre-baseline or conflicting history -- a limit of what was
        ever knowable. `uncertain` is a capture-layer outage: the system was
        supposed to be watching and was not. Both mean the same thing for an
        integrity claim, and neither may be reported as the author's writing.
        """
        return self.unknown_tokens + self.uncertain_tokens

    @property
    def warning(self) -> str:
        return (
            f"{self.unknown_tokens} unknown tokens; origin is inconclusive "
            f"({self.baseline_unknown_tokens} pre-baseline, "
            f"{self.conflict_unknown_tokens} conflicting-history)"
        )

    @property
    def uncertain_warning(self) -> str:
        return (
            f"{self.uncertain_tokens} uncertain tokens; captured during a "
            "capture-layer outage, so authorship was never established and "
            "cannot be claimed as the author's own writing"
        )

    @property
    def drift(self) -> str:
        return (
            "uncaptured working-tree changes in "
            f"{', '.join(self.drift_paths)}; the ledger does not describe the "
            "files on disk, so origin cannot be determined — capture with "
            "`attr snap` and re-audit."
        )

    @property
    def exit_code(self) -> int:
        # Drift outranks a violation: the analysed content is not the content on
        # disk, so neither a clean nor a failing verdict is supportable.
        if self.drift_paths:
            return 2
        return 1 if self.known_agent_tokens else 0

    def to_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "baseline_unknown_tokens": self.baseline_unknown_tokens,
            "by_bucket": self.by_bucket,
            "caveats": list(self.caveats),
            "conflict_unknown_tokens": self.conflict_unknown_tokens,
            "drift_paths": list(self.drift_paths),
            "exit_code": self.exit_code,
            "guarantee_scope": {
                "covered_paths": list(self.paths),
                "hooked_agents": list(self.hooked_agents),
                "history": "post-baseline only",
                "ledger_tip": self.ledger_tip,
            },
            "known_agent_tokens": self.known_agent_tokens,
            "ledger_tip": self.ledger_tip,
            "submitted_known_agent_tokens": self.submitted_known_agent_tokens,
            "submitted_only": self.submitted_only,
            "submitted_unknown_tokens": self.submitted_unknown_tokens,
            "submitted_uncertain_tokens": self.submitted_uncertain_tokens,
            "uncertain_tokens": self.uncertain_tokens,
            "agent_fragment_tokens": self.agent_fragment_tokens,
            "unverified_tokens": self.unverified_tokens,
            "totals": self.totals,
            "unknown_tokens": self.unknown_tokens,
        }
        if self.drift_paths:
            data["drift"] = self.drift
        if self.unknown_tokens:
            data["warning"] = self.warning
        return data

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def text(self) -> str:
        lines: list[str] = []
        if self.drift_paths:
            lines.append(f"DRIFT: {self.drift}")
        if self.unknown_tokens:
            lines.append(f"WARNING: {self.warning}")
        if self.uncertain_tokens:
            lines.append(f"WARNING: {self.uncertain_warning}")
        lines.append(
            f"GUARANTEE SCOPE: ledger tip={self.ledger_tip}; covered paths="
            f"{', '.join(self.paths) or '(none)'}; hooked agents="
            f"{', '.join(self.hooked_agents) or '(none)'}; post-baseline history only."
        )
        for caveat in self.caveats:
            paths = ", ".join(caveat["paths"])
            if caveat["capture"] == "catchup":
                lines.append(
                    f"CAVEAT: catchup commit {caveat['commit']} covers {paths}; "
                    "capture confidence is reduced."
                )
            elif caveat["agent"] == "codex" and caveat["capture"] == "watcher":
                lines.append(
                    f"CAVEAT: marker-mode Codex watcher commit {caveat['commit']} covers "
                    f"{paths}; concurrent human saves could be misattributed."
                )
        # The verdict line is what gets read; omitting uncertain here would leave
        # the count visible only in a warning above it.
        uncertain = (
            f", {self.uncertain_tokens} uncertain tokens"
            if self.uncertain_tokens
            else ""
        )
        lines.append(
            "AUDIT: "
            f"{self.known_agent_tokens} known-agent tokens, "
            f"{self.unknown_tokens} unknown tokens{uncertain}."
        )
        if not self.submitted_only:
            # Spec §5.1: the default audit shows both totals, so a failure says
            # whether the offending tokens reach the submitted paper.
            submitted_uncertain = (
                f", {self.submitted_uncertain_tokens} uncertain tokens"
                if self.submitted_uncertain_tokens
                else ""
            )
            lines.append(
                "SUBMITTED (body + proper footnotes): "
                f"{self.submitted_known_agent_tokens} known-agent tokens, "
                f"{self.submitted_unknown_tokens} unknown tokens"
                f"{submitted_uncertain}."
            )
        if self.agent_fragment_tokens:
            lines.append(
                f"NOTE: {self.agent_fragment_tokens} of {self.known_agent_tokens} "
                f"known-agent tokens sit in isolated runs of "
                f"{_FRAGMENT_MAX_RUN} tokens or fewer, which are usually diff "
                "artefacts rather than surviving agent prose. They are counted "
                "in the totals above, not discounted."
            )
        for agent in self.hooked_agents:
            if self.totals.get(agent, 0):
                lines.append(f"{agent}: {self.totals[agent]}")
        return "\n".join(lines)


def audit(
    result: AnalysisResult,
    paths: Iterable[str] | None = None,
    submitted_only: bool = False,
    *,
    hooked_agents: Iterable[str],
    drift_paths: Iterable[str] = (),
) -> AuditReport:
    """Summarise surviving token states for the selected current files."""
    selected = _selected_paths(result, paths)
    known = _known_agents(hooked_agents)
    counts: Counter[str] = Counter()
    buckets: Counter[str] = Counter()
    submitted_counts: Counter[str] = Counter()
    baseline_unknown_tokens = 0
    conflict_unknown_tokens = 0
    submitted_unknown_tokens = 0
    uncertain_tokens = 0
    submitted_uncertain_tokens = 0
    agent_fragment_tokens = 0
    for file in result.files:
        if file.path not in selected:
            continue
        agent_fragment_tokens += _agent_fragment_tokens(
            [t for t in file.tokens if _included(t, submitted_only)], known
        )
        for attributed in file.tokens:
            if not _included(attributed, submitted_only):
                continue
            submitted = attributed.token.bucket in _SUBMITTED_BUCKETS
            counts[attributed.origin.agent] += 1
            buckets[attributed.token.bucket] += 1
            if submitted:
                submitted_counts[attributed.origin.agent] += 1
            if attributed.origin.agent == "uncertain":
                uncertain_tokens += 1
                if submitted:
                    submitted_uncertain_tokens += 1
            if attributed.origin.agent == "unknown":
                if attributed.origin.candidates:
                    conflict_unknown_tokens += 1
                else:
                    baseline_unknown_tokens += 1
                if submitted:
                    submitted_unknown_tokens += 1
    return AuditReport(
        selected,
        submitted_only,
        known,
        dict(sorted(counts.items())),
        dict(sorted(buckets.items())),
        _caveat_dicts(result, selected),
        baseline_unknown_tokens,
        conflict_unknown_tokens,
        result.ledger_tip,
        tuple(sorted(drift_paths)),
        dict(sorted(submitted_counts.items())),
        submitted_unknown_tokens,
        uncertain_tokens,
        submitted_uncertain_tokens,
        agent_fragment_tokens,
    )


@dataclass(frozen=True)
class WorkItem:
    path: str
    start: int
    end: int
    line_start: int
    line_end: int
    bucket: str
    token_count: int
    agent_tokens: int
    unknown_tokens: int
    status: str
    origin_refs: tuple[dict[str, object], ...]
    descent: bool
    max_signal: float
    hull_start: int | None
    hull_end: int | None

    def to_dict(self) -> dict[str, object]:
        return {
            "agent_tokens": self.agent_tokens,
            "bucket": self.bucket,
            "descent": self.descent,
            "end": self.end,
            "hull_end": self.hull_end,
            "hull_start": self.hull_start,
            "line_end": self.line_end,
            "line_start": self.line_start,
            "max_signal": self.max_signal,
            "origin_refs": list(self.origin_refs),
            "path": self.path,
            "start": self.start,
            "status": self.status,
            "token_count": self.token_count,
            "unknown_tokens": self.unknown_tokens,
        }


@dataclass(frozen=True)
class WorklistReport:
    items: tuple[WorkItem, ...]
    submitted_only: bool
    # `--broken`: a different view entirely (spec Part 4), so `.text` swaps
    # the normal-mode tier legend for the style-check advisory rather than
    # printing both -- the two views answer different questions and must not
    # bleed into each other's footer.
    broken: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "broken": self.broken,
            "items": [item.to_dict() for item in self.items],
            "submitted_only": self.submitted_only,
        }

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def text(self) -> str:
        lines = [
            f"{item.path}:{item.line_start}-{item.line_end}\t{item.status}\t"
            f"{item.agent_tokens}\t{item.unknown_tokens}\t{item.bucket}\t"
            f"{item.descent}\t{_format_signal(item.descent, item.max_signal)}"
            for item in self.items
        ]
        lines.append(_BROKEN_STYLE_ADVISORY if self.broken else _WORKLIST_TIER_LEGEND)
        return "\n".join(lines)


def _work_item(
    file: AnalyzedFile,
    span: tuple[AttributedToken, ...],
    known: frozenset[str],
    by_sentence: dict[int, SentenceLineage],
    sentence_index: int,
    thresholds: dict[str, float],
) -> WorkItem:
    agent_tokens = sum(token.origin.agent in known for token in span)
    unknown_tokens = sum(token.origin.agent == "unknown" for token in span)
    status = (
        "mixed"
        if agent_tokens and unknown_tokens
        else "tainted"
        if agent_tokens
        else "unknown"
    )
    descended, max_signal = _resolve_descent(by_sentence, (sentence_index,), thresholds)
    hull_start, hull_end = _sentence_hull(file, by_sentence, sentence_index, thresholds)
    refs = tuple(
        sorted(
            {
                (ref["agent"], ref["commit"], ref["path"], ref["token_index"])
                for token in span
                for ref in _origin_ref_dict(token.origin)
            }
        )
    )
    return WorkItem(
        file.path,
        span[0].token.start,
        span[-1].token.end,
        span[0].token.line,
        span[-1].token.line,
        span[0].token.bucket,
        len(span),
        agent_tokens,
        unknown_tokens,
        status,
        tuple(
            {
                "agent": agent,
                "commit": commit,
                "path": path,
                "token_index": token_index,
            }
            for agent, commit, path, token_index in refs
        ),
        descended,
        max_signal,
        hull_start,
        hull_end,
    )


def _is_open_descent(agent_tokens: int, unknown_tokens: int, descended: bool) -> bool:
    """True exactly when a token-clean span still carries a live taint root.

    This is the shared gate between the worklist's third tier
    (`_descended_work_item`, below) and the HTML viewer's descent overlay
    (`attribution.viewer`): a span already showing a known-agent or unknown
    token reads as tainted from the token layer alone, so the "descended"
    treatment — tier or overlay — exists only for the one case token colour
    cannot show, prose retyped clean that still measurably descends from an
    earlier agent draft.  A single named function here, imported by both call
    sites, is what keeps them from silently drifting apart if this rule is
    ever retuned.
    """
    return descended and not agent_tokens and not unknown_tokens


def _descended_work_item(
    file: AnalyzedFile,
    span: tuple[AttributedToken, ...],
    known: frozenset[str],
    sentence_index: int,
    by_sentence: dict[int, SentenceLineage],
    thresholds: dict[str, float],
) -> WorkItem | None:
    """A sentence clean at the token layer that still descends from an LLM root.

    Never built from lineage absence — only from a lineage that is present and
    still holds identity under `thresholds`.  Returns `None` when the sentence
    either carries no lineage or has already broken every root's identity.

    `agent_tokens`/`unknown_tokens` are computed from `span`, not hardcoded:
    the caller only reaches this path when the token layer already saw no
    flagged token in the sentence, but that is an invariant of the caller
    (sentences are single-bucket), not a guarantee this function can assume.
    If either count is ever non-zero here, the `descended` tier must not
    silently swallow a flagged token, so this returns `None` instead.
    """
    agent_tokens = sum(token.origin.agent in known for token in span)
    unknown_tokens = sum(token.origin.agent == "unknown" for token in span)
    if agent_tokens or unknown_tokens:
        return None
    descended, max_signal = _resolve_descent(by_sentence, (sentence_index,), thresholds)
    if not _is_open_descent(agent_tokens, unknown_tokens, descended):
        return None
    hull_start, hull_end = _sentence_hull(file, by_sentence, sentence_index, thresholds)
    return WorkItem(
        file.path,
        span[0].token.start,
        span[-1].token.end,
        span[0].token.line,
        span[-1].token.line,
        span[0].token.bucket,
        len(span),
        agent_tokens,
        unknown_tokens,
        "descended",
        (),
        descended,
        max_signal,
        hull_start,
        hull_end,
    )


def _all_roots_broken(record: SentenceLineage, thresholds: dict[str, float]) -> bool:
    """True when every taint root this sentence ever carried has broken.

    `breakrule.is_broken` is sticky per root; this asks it of *every* root in
    `record.frontiers` and requires at least one to exist -- a record with no
    roots at all (ancestry only, or a hand-built stub) was never tainted
    here, so it reports nothing under `--broken` rather than reading an empty
    `all()` as vacuously true. Broken roots are still readable off
    `record.roots`/`record.frontiers` because `breakrule.resolve` SKIPS a
    broken root but `lineage.result()` keeps it (spec Part 4) -- this is
    exactly the survival that makes `--broken` possible.
    """
    return bool(record.roots) and all(
        is_broken(frontier, thresholds) for frontier in record.frontiers
    )


def _broken_work_item(
    file: AnalyzedFile,
    span: tuple[AttributedToken, ...],
    known: frozenset[str],
    by_sentence: dict[int, SentenceLineage],
    sentence_index: int,
    thresholds: dict[str, float],
) -> WorkItem:
    """One sentence every one of whose taint roots has broken.

    `descent`/`hull_start`/`hull_end` are still read from the shared
    `_resolve_descent`/`_sentence_hull` helpers, not hardcoded -- both
    resolve to "nothing live" here as a consequence of every root being
    broken (`_sentence_hull` unions only non-broken roots), so this reuses
    the same single definitions `_work_item` does rather than asserting the
    answer independently and risking drift.
    """
    agent_tokens = sum(token.origin.agent in known for token in span)
    unknown_tokens = sum(token.origin.agent == "unknown" for token in span)
    descended, max_signal = _resolve_descent(by_sentence, (sentence_index,), thresholds)
    hull_start, hull_end = _sentence_hull(file, by_sentence, sentence_index, thresholds)
    return WorkItem(
        file.path,
        span[0].token.start,
        span[-1].token.end,
        span[0].token.line,
        span[-1].token.line,
        span[0].token.bucket,
        len(span),
        agent_tokens,
        unknown_tokens,
        "broken",
        (),
        descended,
        max_signal,
        hull_start,
        hull_end,
    )


def _broken_worklist(
    result: AnalysisResult,
    selected: tuple[str, ...],
    known: frozenset[str],
    submitted_only: bool,
    thresholds: dict[str, float],
) -> WorklistReport:
    """`worklist --broken`: sentences whose every taint root has broken.

    A break is a falsifiable claim -- "this span no longer carries machine
    wording" -- and freshly broken spans are exactly where style residue
    would hide (spec Part 4). This is a pure report addition over lineage
    records already present; it selects independently of the token-layer
    tiering the rest of `worklist()` does.

    A broken sentence is USUALLY token-clean, but that is not a guarantee
    this function relies on or provides: `_all_roots_broken` asks only
    whether every MINTED root (`record.roots`) has broken, and says nothing
    about an origin group too small to have minted one at all --
    `root_min_tokens` (spec Part 2) withholds minting from a content-word
    group below its floor, so a small later agent insertion can survive at
    the token layer (INV-1) inside a sentence whose only minted root has
    already broken. When that happens the returned `WorkItem` still reports
    it correctly: `_broken_work_item` computes `agent_tokens`/
    `unknown_tokens` off the real token layer, not off the assumption that
    they are zero here. (Pinned by
    `test_broken_worklist_can_include_a_sentence_with_surviving_agent_tokens`
    in `test_descent_integration.py`.)
    """
    items: list[WorkItem] = []
    for file in sorted(result.files, key=lambda item: item.path):
        if file.path not in selected:
            continue
        by_sentence = _lineage_by_sentence(result, file.path)
        for sentence_index, sentence in enumerate(file.sentences):
            record = by_sentence.get(sentence_index)
            if record is None or not _all_roots_broken(record, thresholds):
                continue
            span = tuple(
                token
                for token in file.tokens[sentence.start_token : sentence.end_token]
                if _included(token, submitted_only)
            )
            if not span:
                continue
            items.append(
                _broken_work_item(file, span, known, by_sentence, sentence_index, thresholds)
            )
    items.sort(key=lambda item: (item.path, item.start, item.end))
    return WorklistReport(tuple(items), submitted_only, broken=True)


def worklist(
    result: AnalysisResult,
    paths: Iterable[str] | None = None,
    submitted_only: bool = False,
    *,
    hooked_agents: Iterable[str],
    thresholds: dict[str, float],
    broken: bool = False,
) -> WorklistReport:
    """Group adjacent flagged tokens within current sentence boundaries.

    A sentence with no flagged tokens at all can still surface here: the token
    layer alone would call a fully retyped-but-not-yet-original sentence
    clean, so any such sentence whose lineage still holds identity is reported
    too, as a third `descended` category.

    `broken=True` switches to an entirely different, simpler view (spec Part
    4): sentences whose every taint root has broken, for a style-check
    handoff -- see `_broken_worklist`.
    """
    selected = _selected_paths(result, paths)
    known = frozenset(_known_agents(hooked_agents))
    if broken:
        return _broken_worklist(result, selected, known, submitted_only, thresholds)
    items: list[WorkItem] = []
    for file in sorted(result.files, key=lambda item: item.path):
        if file.path not in selected:
            continue
        by_sentence = _lineage_by_sentence(result, file.path)
        for sentence_index, sentence in enumerate(file.sentences):
            sentence_tokens = file.tokens[sentence.start_token : sentence.end_token]
            group: list[AttributedToken] = []
            sentence_has_flagged = False
            for attributed in sentence_tokens:
                # Uncertain text needs rewriting for the same reason unknown
                # text does: it cannot be claimed as the author's own.
                flagged = (
                    attributed.origin.agent in known
                    or attributed.origin.agent in ("unknown", "uncertain")
                )
                contiguous = (
                    not group or group[-1].token.bucket == attributed.token.bucket
                )
                if flagged and _included(attributed, submitted_only) and contiguous:
                    group.append(attributed)
                    sentence_has_flagged = True
                    continue
                if group:
                    items.append(
                        _work_item(
                            file,
                            tuple(group),
                            known,
                            by_sentence,
                            sentence_index,
                            thresholds,
                        )
                    )
                    group = []
                if flagged and _included(attributed, submitted_only):
                    group.append(attributed)
                    sentence_has_flagged = True
            if group:
                items.append(
                    _work_item(
                        file,
                        tuple(group),
                        known,
                        by_sentence,
                        sentence_index,
                        thresholds,
                    )
                )
            elif (
                not sentence_has_flagged
                and sentence_tokens
                and _included(sentence_tokens[0], submitted_only)
            ):
                item = _descended_work_item(
                    file, sentence_tokens, known, sentence_index, by_sentence, thresholds
                )
                if item is not None:
                    items.append(item)
    items.sort(
        key=lambda item: (
            0 if item.agent_tokens else 1 if item.unknown_tokens else 2,
            item.path,
            item.start,
            item.end,
        )
    )
    return WorklistReport(tuple(items), submitted_only)


@dataclass(frozen=True)
class BlameReport:
    lines: tuple[dict[str, object], ...]

    def to_dict(self) -> dict[str, object]:
        return {"lines": list(self.lines)}

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def text(self) -> str:
        return "\n".join(
            f"{line['path']}:{line['line_start']}-{line['line_end']}\t"
            f"{','.join(line['states'])}"
            for line in self.lines
        )


def blame(result: AnalysisResult, path: str) -> BlameReport:
    """Return one deterministic origin-state line per sentence."""
    file = next((item for item in result.files if item.path == path), None)
    if file is None:
        return BlameReport(())
    lines: list[dict[str, object]] = []
    for sentence in file.sentences:
        tokens = file.tokens[sentence.start_token : sentence.end_token]
        if not tokens:
            continue
        states = tuple(dict.fromkeys(token.origin.agent for token in tokens))
        lines.append(
            {
                "line_end": tokens[-1].token.line,
                "line_start": tokens[0].token.line,
                "path": file.path,
                "states": list(states),
            }
        )
    return BlameReport(tuple(lines))


def _sentence_text(file: AnalyzedFile, unit: Unit) -> str:
    """Rebuild a sentence's rendered text from its tokens.

    The tokenizer captures every non-whitespace character as some token, so a
    gap between two consecutive tokens' offsets is always whitespace in the
    source; a single space stands in for it here.  Adjacent tokens (no gap,
    e.g. a word followed immediately by its period) get no separator.  This is
    exact for prose spacing and is only ever used for locator matching and
    display, never for re-deriving attribution.
    """
    parts: list[str] = []
    previous_end: int | None = None
    for attributed in file.tokens[unit.start_token : unit.end_token]:
        token = attributed.token
        if previous_end is not None and token.start > previous_end:
            parts.append(" ")
        parts.append(token.text)
        previous_end = token.end
    return "".join(parts)


def _preview(text: str, limit: int = 60) -> str:
    """A short, single-line rendering of a sentence for an ambiguous listing."""
    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 1].rstrip() + "…"


def _locate_sentence(file: AnalyzedFile, locator: str) -> int:
    """Resolve a locator to one sentence index. Three forms:

    - `#N` (final review, item 1): a direct 0-based sentence index -- the
      same index `--json`'s `sentence_index` field reports, and the form the
      listing below hands back. The leading `#` is what keeps this from ever
      colliding with a line number.
    - all-digits, no `#`: a 1-based line number, matched against every
      sentence whose token line range contains it. In this vault's
      one-paragraph-per-line Markdown a line commonly opens more than one
      sentence -- that is the common case, not an edge case -- so more than
      one match is listed (index + short preview) rather than treated as an
      error; the caller (`lineage()`/`attr lineage`) surfaces that listing
      directly instead of a verdict.
    - anything else: a substring match against the sentence's rendered text.
      An all-digit string can NEVER reach this branch -- it is always read as
      a line number (or, with a leading `#`, a sentence index) -- so a
      sentence whose rendered text is itself all-digit cannot be located by
      substring; use a line number or `#N` instead.
    """
    if locator.startswith("#") and locator[1:].isdigit():
        index = int(locator[1:])
        if 0 <= index < len(file.sentences):
            return index
        raise ValueError(
            f"sentence index {locator} is out of range "
            f"(file has {len(file.sentences)} sentences)"
        )
    if locator.isdigit():
        line = int(locator)
        matches = [
            index
            for index, unit in enumerate(file.sentences)
            if (tokens := file.tokens[unit.start_token : unit.end_token])
            and tokens[0].token.line <= line <= tokens[-1].token.line
        ]
        if len(matches) > 1:
            listing = "\n".join(
                f"  #{index}  {_preview(_sentence_text(file, file.sentences[index]))}"
                for index in matches
            )
            raise ValueError(
                f"line {line} opens {len(matches)} sentences; not a verdict, "
                f"pick one with #<index>:\n{listing}"
            )
    else:
        matches = [
            index
            for index, unit in enumerate(file.sentences)
            if locator in _sentence_text(file, unit)
        ]
    if not matches:
        raise ValueError("no sentence matches locator")
    if len(matches) > 1:
        raise ValueError("locator is ambiguous")
    return matches[0]


@dataclass(frozen=True)
class LineageAncestor:
    """A superseded taint root, demoted to ancestry by a later re-taint.

    Carries no signals — `DescentSignals` are only ever measured against a
    *current* root, never against a superseded one.
    """

    commit: str
    agent: str
    text: str

    def to_dict(self) -> dict[str, object]:
        return {"agent": self.agent, "commit": self.commit, "text": self.text}


@dataclass(frozen=True)
class LineageRoot:
    """A current taint root together with its resolved signal under `thresholds`."""

    commit: str
    agent: str
    text: str
    descended: bool
    max_signal: float
    hull_start: int | None
    hull_end: int | None

    def to_dict(self) -> dict[str, object]:
        return {
            "agent": self.agent,
            "commit": self.commit,
            "descended": self.descended,
            "hull_end": self.hull_end,
            "hull_start": self.hull_start,
            "max_signal": self.max_signal,
            "text": self.text,
        }


@dataclass(frozen=True)
class LineageReport:
    path: str
    sentence_index: int
    line_start: int
    line_end: int
    sentence: str
    agent_tokens: dict[str, int]
    has_lineage: bool
    ancestry: tuple[LineageAncestor, ...]
    roots: tuple[LineageRoot, ...]
    descended: bool
    max_signal: float

    def to_dict(self) -> dict[str, object]:
        return {
            "agent_tokens": self.agent_tokens,
            "ancestry": [entry.to_dict() for entry in self.ancestry],
            "descended": self.descended,
            "has_lineage": self.has_lineage,
            "line_end": self.line_end,
            "line_start": self.line_start,
            "max_signal": self.max_signal,
            "path": self.path,
            "roots": [entry.to_dict() for entry in self.roots],
            "sentence": self.sentence,
            "sentence_index": self.sentence_index,
        }

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def text(self) -> str:
        lines = [
            f"{self.path}:{self.line_start}-{self.line_end}\t{self.sentence}",
            "AGENT TOKENS: "
            + (
                ", ".join(
                    f"{agent}={count}" for agent, count in self.agent_tokens.items()
                )
                or "(none)"
            ),
        ]
        if not self.has_lineage:
            # Absence of a lineage record is not evidence of anything -- it is
            # reported as exactly that, never as "clean" or "human".
            lines.append("DESCENT: no descent record")
        else:
            for ancestor in self.ancestry:
                lines.append(
                    f"ANCESTOR: {ancestor.commit} {ancestor.agent} "
                    f'normalized:"{ancestor.text}"'
                )
            for root in self.roots:
                lines.append(
                    f"ROOT: {root.commit} {root.agent} normalized:\"{root.text}\" "
                    f"descended={root.descended} "
                    f"max_signal={_format_signal(root.descended, root.max_signal)} "
                    f"hull={_format_hull(root.hull_start, root.hull_end)}"
                )
            lines.append(
                f"DESCENT: {self.descended} "
                f"{_format_signal(self.descended, self.max_signal)}"
            )
        lines.append(_DESCENT_ADVISORY_FOOTER)
        return "\n".join(lines)


def lineage(
    result: AnalysisResult,
    path: str,
    locator: str,
    thresholds: dict[str, float],
) -> LineageReport:
    """One sentence's revision ancestry: superseded roots, current roots and
    their resolved signals, and the aggregate descent verdict.

    Ancestry (binding ruling #1): this chain is the taint roots -- current
    plus superseded -- not every intermediate human revision.  A later agent
    re-taint demotes the previous root to a signal-less `AncestorRef`, and
    that demotion is exactly what is rendered here; no human intermediate
    version is implied that the model does not actually carry.

    Agent presence (binding ruling #2): `agent_tokens` always comes from the
    token layer of the matched sentence, never from lineage presence or
    absence -- a sentence with surviving agent tokens but no lineage record
    still reports those tokens here, and the missing record is reported as
    exactly that. Under spec Part 2/3 a copy of already-indexed agent prose
    now mints or carries a root in the ordinary case (D3 is fixed), so what
    remains to produce a real "no record" here is narrower: a group too
    small to clear `root_min_tokens` (three surviving function words are not
    a detectable pattern, so nothing is minted for them), or agent tokens
    whose origin resolves to an agent this deployment does not track as
    known. Neither is lineage *absence* standing in for "clean".
    """
    file = next((item for item in result.files if item.path == path), None)
    if file is None:
        raise ValueError("no sentence matches locator")
    sentence_index = _locate_sentence(file, locator)
    unit = file.sentences[sentence_index]
    tokens = file.tokens[unit.start_token : unit.end_token]

    agent_tokens = dict(
        sorted(
            Counter(
                token.origin.agent
                for token in tokens
                if token.origin.agent not in _RESERVED_STATES
            ).items()
        )
    )

    by_sentence = _lineage_by_sentence(result, path)
    record = by_sentence.get(sentence_index)
    commit_order = {commit.commit: index for index, commit in enumerate(result.commits)}

    def _rank(commit: str) -> tuple[int, str]:
        return commit_order.get(commit, len(commit_order)), commit

    ancestry: tuple[LineageAncestor, ...] = ()
    roots: tuple[LineageRoot, ...] = ()
    if record is not None:
        ancestry = tuple(
            LineageAncestor(ref.commit, ref.agent, " ".join(ref.norms))
            for ref in sorted(record.ancestry, key=lambda ref: _rank(ref.commit))
        )
        root_triples = sorted(
            zip(record.roots, record.frontiers, _root_descendants(record), strict=True),
            key=lambda triple: _rank(triple[0].commit),
        )
        roots = tuple(
            LineageRoot(
                root.commit,
                root.agent,
                " ".join(root.norms),
                *resolve(
                    SentenceLineage(record.path, record.sentence_index, (root,), (frontier,), ()),
                    thresholds,
                ),
                *_hull_span(file, unit, descendants),
            )
            for root, frontier, descendants in root_triples
        )

    descended, max_signal = _resolve_descent(by_sentence, (sentence_index,), thresholds)
    return LineageReport(
        file.path,
        sentence_index,
        tokens[0].token.line,
        tokens[-1].token.line,
        _sentence_text(file, unit),
        agent_tokens,
        record is not None,
        ancestry,
        roots,
        descended,
        max_signal,
    )


@dataclass(frozen=True)
class StatsReport:
    counts: dict[str, int]
    shares: dict[str, float]
    since: str | None

    def to_dict(self) -> dict[str, object]:
        return {"counts": self.counts, "shares": self.shares, "since": self.since}

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def text(self) -> str:
        return "\n".join(
            f"{agent}\t{count}\t{self.shares[agent]:.3f}"
            for agent, count in self.counts.items()
        )


def _since_index(result: AnalysisResult, since: str) -> int | None:
    exact = [
        index for index, commit in enumerate(result.commits) if commit.commit == since
    ]
    if len(exact) == 1:
        return exact[0]
    prefixes = [
        index
        for index, commit in enumerate(result.commits)
        if commit.commit.startswith(since)
    ]
    if len(prefixes) == 1:
        return prefixes[0]
    return None


def _iso_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


def stats(result: AnalysisResult, since: str | None = None) -> StatsReport:
    """Current surviving-token totals, optionally filtered by origin revision."""
    start = _since_index(result, since) if since is not None else None
    positions = {commit.commit: index for index, commit in enumerate(result.commits)}
    boundary: datetime | None = None
    if since is not None and start is None:
        try:
            boundary = _iso_datetime(since)
        except ValueError as exc:
            raise ValueError(f"unknown --since value: {since}") from exc
    authored_at = {
        commit.commit: _iso_datetime(commit.authored_at) for commit in result.commits
    }
    counts: Counter[str] = Counter()
    for file in result.files:
        for attributed in file.tokens:
            included = (
                since is None
                or start is not None
                and positions.get(attributed.origin.commit, -1) >= start
                or boundary is not None
                and authored_at.get(
                    attributed.origin.commit,
                    datetime.min.replace(tzinfo=timezone.utc),
                )
                >= boundary
            )
            if included:
                counts[attributed.origin.agent] += 1
    ordered = dict(sorted(counts.items()))
    total = sum(ordered.values())
    return StatsReport(
        ordered,
        {agent: count / total if total else 0.0 for agent, count in ordered.items()},
        since,
    )


def _unit_rows(
    result: AnalysisResult,
    path: str,
    by: Literal["sentence", "paragraph"],
    only_flagged: bool,
    hooked_agents: Iterable[str],
    thresholds: dict[str, float],
) -> tuple[dict[str, object], ...]:
    file = next((item for item in result.files if item.path == path), None)
    if file is None:
        return ()
    known = frozenset(_known_agents(hooked_agents))
    by_sentence = _lineage_by_sentence(result, path)
    units = file.sentences if by == "sentence" else file.paragraphs
    rows: list[dict[str, object]] = []
    for index, unit in enumerate(units, start=1):
        # A paragraph's (or, for an inline apparatus run, a sentence's) span
        # can reach into transparent apparatus -- e.g. `_merge_prose_free_ranges`
        # folds a standalone fenced draftnote into the adjacent prose
        # paragraph's span. Gate through `_included()` the way `audit()` and
        # `worklist()` do so a draftnote's own tokens never count as this
        # unit's taint; unlike those two, this report has no `submitted_only`
        # toggle to thread through, so the prose-bucket filter always applies.
        tokens = tuple(
            attributed
            for attributed in file.tokens[unit.start_token : unit.end_token]
            if _included(attributed, True)
        )
        if not tokens:
            continue
        agent_tokens = sum(token.origin.agent in known for token in tokens)
        unknown_tokens = sum(token.origin.agent == "unknown" for token in tokens)
        uncertain_tokens = sum(
            token.origin.agent == "uncertain" for token in tokens
        )
        descended, max_signal = _resolve_descent(
            by_sentence,
            _sentence_indices(file, unit.start_token, unit.end_token),
            thresholds,
        )
        if (
            only_flagged
            and not agent_tokens
            and not unknown_tokens
            and not uncertain_tokens
            and not descended
        ):
            continue
        # A unit of purely uncertain text has no agent tokens and no unknown
        # tokens, so before this it fell through to `human` -- reporting an
        # outage window as the author's own writing, which is the exact false
        # claim R2 exists to prevent.
        status = (
            "mixed"
            if agent_tokens and (unknown_tokens or uncertain_tokens)
            else "tainted"
            if agent_tokens
            else "unknown"
            if unknown_tokens
            else "uncertain"
            if uncertain_tokens
            # The token layer decides first: `descended` is the overlay's
            # verdict and only ever fills the gap the token layer leaves
            # (INV-2), so it sits last, immediately before `human`.
            else "descended"
            if descended
            else "human"
        )
        refs = tuple(
            sorted(
                {
                    (ref["agent"], ref["commit"], ref["path"], ref["token_index"])
                    for token in tokens
                    for ref in _origin_ref_dict(token.origin)
                }
            )
        )
        rows.append(
            {
                "agent_tokens": agent_tokens,
                "uncertain_tokens": uncertain_tokens,
                "descent": descended,
                "line_end": tokens[-1].token.line,
                "line_start": tokens[0].token.line,
                "max_signal": max_signal,
                "origin_refs": [
                    {
                        "agent": agent,
                        "commit": commit,
                        "path": ref_path,
                        "token_index": token_index,
                    }
                    for agent, commit, ref_path, token_index in refs
                ],
                "status": status,
                "tokens": len(tokens),
                "unit": index,
                "unknown_tokens": unknown_tokens,
            }
        )
    return tuple(rows)


def agent_report(
    result: AnalysisResult,
    path: str,
    *,
    by: Literal["sentence", "paragraph"] = "paragraph",
    only_flagged: bool = False,
    output: Literal["tsv", "jsonl"] = "tsv",
    hooked_agents: Iterable[str],
    thresholds: dict[str, float],
) -> str:
    """Emit terse per-unit provenance data without recomputing attribution."""
    rows = _unit_rows(result, path, by, only_flagged, hooked_agents, thresholds)
    if output == "jsonl":
        return "\n".join(_compact_json(row) for row in rows)
    columns = (
        "unit",
        "lines",
        "tokens",
        "agent_tokens",
        "unknown_tokens",
        "uncertain_tokens",
        "descent",
        "max_signal",
        "status",
    )
    lines = ["\t".join(columns)]
    for row in rows:
        lines.append(
            "\t".join(
                (
                    str(row["unit"]),
                    f"{row['line_start']}-{row['line_end']}",
                    str(row["tokens"]),
                    str(row["agent_tokens"]),
                    str(row["unknown_tokens"]),
                    str(row["uncertain_tokens"]),
                    str(row["descent"]),
                    _format_signal(row["descent"], row["max_signal"]),
                    str(row["status"]),
                )
            )
        )
    return "\n".join(lines)
