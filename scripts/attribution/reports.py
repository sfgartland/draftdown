"""Read-only renderers for the deterministic token-origin graph."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Container, Iterable, Literal

from attribution.config import RESERVED_AGENT_STATES
from attribution.models import AnalysisResult, AnalyzedFile, AttributedToken, OriginRef

_SUBMITTED_BUCKETS = frozenset(("body", "proper_footnote"))
_RESERVED_STATES = RESERVED_AGENT_STATES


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
    descent: None = None
    max_signal: None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "agent_tokens": self.agent_tokens,
            "bucket": self.bucket,
            "descent": self.descent,
            "end": self.end,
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

    def to_dict(self) -> dict[str, object]:
        return {
            "items": [item.to_dict() for item in self.items],
            "submitted_only": self.submitted_only,
        }

    def to_json(self) -> str:
        return _compact_json(self.to_dict())

    @property
    def text(self) -> str:
        return "\n".join(
            f"{item.path}:{item.line_start}-{item.line_end}\t{item.status}\t"
            f"{item.agent_tokens}\t{item.unknown_tokens}\t{item.bucket}"
            for item in self.items
        )


def _work_item(
    file: AnalyzedFile, span: tuple[AttributedToken, ...], known: frozenset[str]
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
    )


def worklist(
    result: AnalysisResult,
    paths: Iterable[str] | None = None,
    submitted_only: bool = False,
    *,
    hooked_agents: Iterable[str],
) -> WorklistReport:
    """Group adjacent flagged tokens within current sentence boundaries."""
    selected = _selected_paths(result, paths)
    known = frozenset(_known_agents(hooked_agents))
    items: list[WorkItem] = []
    for file in sorted(result.files, key=lambda item: item.path):
        if file.path not in selected:
            continue
        for sentence in file.sentences:
            group: list[AttributedToken] = []
            for attributed in file.tokens[sentence.start_token : sentence.end_token]:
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
                    continue
                if group:
                    items.append(_work_item(file, tuple(group), known))
                    group = []
                if flagged and _included(attributed, submitted_only):
                    group.append(attributed)
            if group:
                items.append(_work_item(file, tuple(group), known))
    items.sort(
        key=lambda item: (
            0 if item.agent_tokens else 1,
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
) -> tuple[dict[str, object], ...]:
    file = next((item for item in result.files if item.path == path), None)
    if file is None:
        return ()
    known = frozenset(_known_agents(hooked_agents))
    units = file.sentences if by == "sentence" else file.paragraphs
    rows: list[dict[str, object]] = []
    for index, unit in enumerate(units, start=1):
        tokens = file.tokens[unit.start_token : unit.end_token]
        if not tokens:
            continue
        agent_tokens = sum(token.origin.agent in known for token in tokens)
        unknown_tokens = sum(token.origin.agent == "unknown" for token in tokens)
        uncertain_tokens = sum(
            token.origin.agent == "uncertain" for token in tokens
        )
        if only_flagged and not agent_tokens and not unknown_tokens \
                and not uncertain_tokens:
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
                "descent": None,
                "line_end": tokens[-1].token.line,
                "line_start": tokens[0].token.line,
                "max_signal": None,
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
) -> str:
    """Emit terse per-unit provenance data without recomputing attribution."""
    rows = _unit_rows(result, path, by, only_flagged, hooked_agents)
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
                    "",
                    "",
                    str(row["status"]),
                )
            )
        )
    return "\n".join(lines)
