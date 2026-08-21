"""`attr view` — a static, self-contained HTML reading report.

This module computes nothing: every verdict rendered here (origin state,
descent, signal values) is read straight off `AnalysisResult` and off
`breakrule.resolve()`, the same engine output the CLI's text/JSON renderers
in `reports.py` read.  The viewer can therefore never disagree with `attr
audit`/`attr blame`/`attr lineage` — it is a pure presentation of the same
graph.

Two rulings from the task brief shape everything below:

- Highlighting is derived from the TOKEN layer (`token.origin.agent`), never
  from lineage presence or absence.  Lineage records are stored sparsely —
  only sentences with a root or ancestry get one — so deriving highlighting
  from lineage would silently miss an entirely LLM-written sentence that a
  human commit copied into a brand-new file with no local predecessor.
- `TaintRoot`/`AncestorRef` carry only normalized (lowercased, space-joined)
  text, while the current sentence renders from real token text.  Both the
  reading pane and the detail panel keep these clearly and separately
  labelled, so a user never mistakes their own lowercased prose for a typo.

Rendering is a pure function of its arguments: no timestamps, no random ids,
no `set`/`dict` iteration order reaches the output.  Two calls with the same
`AnalysisResult` produce byte-identical HTML.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

import jinja2

from attribution.breakrule import resolve
from attribution.config import RESERVED_AGENT_STATES
from attribution.models import AnalysisResult, AnalyzedFile, SentenceLineage, Unit
from attribution.reports import (
    _RESERVED_STATES,
    _is_open_descent,
    _known_agents,
    _lineage_by_sentence,
    _resolve_descent,
    _sentence_hull,
    _sentence_indices,
    _sentence_text,
)

if TYPE_CHECKING:
    from attribution.config import Config

_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
# Shared with `config`, never a local copy -- see `runs._NON_AGENT_STATES`.
_RESERVED_FOR_HOOKED = RESERVED_AGENT_STATES


def _environment() -> jinja2.Environment:
    # A fresh Environment per call keeps this module import-order agnostic
    # and side-effect free; jinja2's own template cache in FileSystemLoader
    # reads are cheap and this is a CLI command, not a hot path.
    return jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _script_safe_json(data: object) -> str:
    """Serialise for embedding inside a `<script type="application/json">`.

    `<script>` is a "raw text" element in the HTML parsing algorithm: the
    browser does not decode character references inside it, so Jinja's
    normal HTML autoescaping (`<` -> `&lt;`) would corrupt rather than
    protect the payload.  Instead every `<` is replaced by its JSON/Unicode
    escape `\\u003c` before insertion — JSON.parse reconstructs the original
    character, but no substring of the payload (in particular `</script>`)
    can ever be read by the HTML parser as a tag.  This is the one place in
    the template `|safe` is used, and it is not prose.
    """
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return raw.replace("<", "\\u003c")


def _page_filename(path: str) -> str:
    return path.replace("/", "__") + ".html"


def _origin_class(states: Iterable[str]) -> str:
    unique = set(states)
    if len(unique) == 1:
        agent = next(iter(unique))
        if agent == "human":
            return "origin-human"
        if agent == "unknown":
            return "origin-unknown"
        # Every other state -- a configured agent, or a reserved state such as
        # `uncertain` -- gets its own class.  The stylesheet carries a
        # catch-all rule so a class it has no dedicated treatment for can never
        # render as unmarked prose (a false clean in the reading pane).
        return f"origin-{agent}"
    return "origin-mixed"


def _rank_tier(agent_tokens: int, unknown_tokens: int, descended: bool) -> int | None:
    """Mirror `reports.worklist()`'s tiering, for the worklist-mode jump list.

    0 = a known-agent token is present, 1 = only unknown tokens, 2 = clean at
    the token layer but still descended (per the shared
    `reports._is_open_descent` gate), `None` = excluded from the list.
    """
    if agent_tokens:
        return 0
    if unknown_tokens:
        return 1
    if _is_open_descent(agent_tokens, unknown_tokens, descended):
        return 2
    return None


def _commit_rank(result: AnalysisResult):
    order = {commit.commit: index for index, commit in enumerate(result.commits)}

    def _rank(commit: str) -> tuple[int, str]:
        return order.get(commit, len(order)), commit

    return _rank


def _root_signals(frontier: tuple) -> list[dict[str, float]]:
    return [
        {
            "survival": signals.survival,
            "edit_similarity": signals.edit_similarity,
            "vocabulary": signals.vocabulary,
        }
        for signals in frontier
    ]


def _sentence_detail(
    file: AnalyzedFile,
    unit: Unit,
    index: int,
    by_sentence: dict[int, SentenceLineage],
    thresholds: dict[str, float],
    commit_rank,
    hull_start: int | None,
    hull_end: int | None,
) -> dict[str, object]:
    """The per-sentence payload embedded for the detail panel.

    Shaped like `reports.lineage()`'s `LineageReport.to_dict()` (agent
    tokens from the token layer regardless of lineage presence, ancestry
    with no signals, roots with their resolved verdict) plus two additions:
    each root also carries its raw `signals` — the three spec §6.2 values
    (survival / edit similarity / vocabulary) that fed `breakrule.resolve()`
    — since the detail panel, unlike the terse CLI line, has room to show
    them and the brief calls for exactly that; and the sentence-level
    `hull_start`/`hull_end` (Task 12's `reports._sentence_hull`, consumed
    here rather than recomputed) so the embedded JSON carries the same hull
    offsets the reading pane's `<span class="hull">` renders from.
    """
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
    record = by_sentence.get(index)
    ancestry: list[dict[str, object]] = []
    roots: list[dict[str, object]] = []
    if record is not None:
        ancestry = [
            {"agent": ref.agent, "commit": ref.commit, "text": " ".join(ref.norms)}
            for ref in sorted(record.ancestry, key=lambda ref: commit_rank(ref.commit))
        ]
        root_pairs = sorted(
            zip(record.roots, record.frontiers, strict=True),
            key=lambda pair: commit_rank(pair[0].commit),
        )
        for root, frontier in root_pairs:
            descended, max_signal = resolve(
                SentenceLineage(record.path, record.sentence_index, (root,), (frontier,), ()),
                thresholds,
            )
            roots.append(
                {
                    "agent": root.agent,
                    "commit": root.commit,
                    "descended": descended,
                    "max_signal": max_signal,
                    "text": " ".join(root.norms),
                    "signals": _root_signals(frontier),
                }
            )
    descended, max_signal = _resolve_descent(by_sentence, (index,), thresholds)
    return {
        "agent_tokens": agent_tokens,
        "ancestry": ancestry,
        "descended": descended,
        "has_lineage": record is not None,
        "hull_end": hull_end,
        "hull_start": hull_start,
        "line_end": tokens[-1].token.line,
        "line_start": tokens[0].token.line,
        "max_signal": max_signal,
        "path": file.path,
        "roots": roots,
        "sentence": _sentence_text(file, unit),
        "sentence_index": index,
    }


def _hull_segments(
    file: AnalyzedFile, unit: Unit, hull_start: int | None, hull_end: int | None
) -> tuple[dict[str, object], ...]:
    """Split one sentence's rendered text into in-hull / out-of-hull runs.

    Layer 2 (hull) sub-highlighting inside Layer 1 (origin colour): this
    walks the sentence's tokens exactly the way `reports._sentence_text`
    rebuilds rendered text (a single space for a real source gap between two
    tokens, nothing for adjacent tokens), but cuts a new segment whenever a
    token's hull membership changes, so the caller can wrap only the hull's
    characters in `<span class="hull">` while the surrounding text — and the
    existing outer origin-coloured `<span>` — is untouched. Consumes
    `hull_start`/`hull_end` from `reports._sentence_hull` (Task 12's single
    hull definition); nothing here re-derives which tokens survive.

    A source gap that sits exactly on a hull boundary is kept with whichever
    side is NOT the hull, so the highlighted run hugs the surviving words
    rather than swallowing an incidental separating space (`hull_start`/
    `hull_end` bound token character extrema, not this rendering choice).
    """
    tokens = file.tokens[unit.start_token : unit.end_token]
    if not tokens:
        return ()

    def _in_hull(start: int, end: int) -> bool:
        return hull_start is not None and hull_end is not None and start >= hull_start and end <= hull_end

    raw: list[tuple[str, bool]] = []
    parts: list[str] = []
    current_hull: bool | None = None
    previous_end: int | None = None
    for attributed in tokens:
        token = attributed.token
        in_hull = _in_hull(token.start, token.end)
        prefix = " " if previous_end is not None and token.start > previous_end else ""
        if current_hull is None:
            current_hull = in_hull
        elif in_hull != current_hull:
            raw.append(("".join(parts), current_hull))
            parts = []
            current_hull = in_hull
        parts.append(prefix)
        parts.append(token.text)
        previous_end = token.end
    if parts:
        raw.append(("".join(parts), current_hull))

    # Boundary normalisation: a hull segment that opens on a bare separator
    # space hands that one character back to the previous (non-hull) segment.
    segments = [{"text": text, "hull": hull} for text, hull in raw]
    for i, seg in enumerate(segments):
        if seg["hull"] and i > 0 and seg["text"].startswith(" "):
            segments[i - 1]["text"] += " "
            seg["text"] = seg["text"][1:]
    return tuple(seg for seg in segments if seg["text"])


@dataclass(frozen=True)
class _SentenceView:
    index: int
    text: str
    origin_class: str
    descended: bool
    max_signal: float
    rank_tier: int | None
    line_start: int
    line_end: int
    segments: tuple[dict[str, object], ...]
    detail: dict[str, object]


def _sentence_views(
    result: AnalysisResult,
    file: AnalyzedFile,
    thresholds: dict[str, float],
    known: frozenset[str],
) -> tuple[_SentenceView, ...]:
    by_sentence = _lineage_by_sentence(result, file.path)
    commit_rank = _commit_rank(result)
    views: list[_SentenceView] = []
    for index, unit in enumerate(file.sentences):
        tokens = file.tokens[unit.start_token : unit.end_token]
        if not tokens:
            continue
        origin_class = _origin_class(token.origin.agent for token in tokens)
        agent_tokens = sum(token.origin.agent in known for token in tokens)
        unknown_tokens = sum(token.origin.agent == "unknown" for token in tokens)
        raw_descended, max_signal = _resolve_descent(by_sentence, (index,), thresholds)
        descended = _is_open_descent(agent_tokens, unknown_tokens, raw_descended)
        hull_start, hull_end = _sentence_hull(file, by_sentence, index, thresholds)
        detail = _sentence_detail(
            file, unit, index, by_sentence, thresholds, commit_rank, hull_start, hull_end
        )
        views.append(
            _SentenceView(
                index=index,
                text=_sentence_text(file, unit),
                origin_class=origin_class,
                descended=descended,
                max_signal=max_signal if descended else 0.0,
                rank_tier=_rank_tier(agent_tokens, unknown_tokens, raw_descended),
                line_start=tokens[0].token.line,
                line_end=tokens[-1].token.line,
                segments=_hull_segments(file, unit, hull_start, hull_end),
                detail=detail,
            )
        )
    return tuple(views)


def _span_context(view: _SentenceView) -> dict[str, object]:
    classes = view.origin_class + (" descended" if view.descended else "")
    return {
        "index": view.index,
        "text": view.text,
        "classes": classes,
        "data_signal": f"{view.max_signal:.3f}" if view.descended else None,
        "line_start": view.line_start,
        "line_end": view.line_end,
        "segments": view.segments,
    }


def _paragraphs(
    file: AnalyzedFile, views: tuple[_SentenceView, ...]
) -> tuple[tuple[dict[str, object], ...], ...]:
    by_index = {view.index: view for view in views}
    groups: list[tuple[dict[str, object], ...]] = []
    for unit in file.paragraphs:
        indices = _sentence_indices(file, unit.start_token, unit.end_token)
        group = tuple(
            _span_context(by_index[index]) for index in indices if index in by_index
        )
        if group:
            groups.append(group)
    return tuple(groups)


def _legend_entries(known_agents: tuple[str, ...]) -> tuple[dict[str, str], ...]:
    entries = [
        {
            "class": f"origin-{agent}",
            "label": agent,
            "note": f"tokens whose surviving origin is {agent}",
        }
        for agent in known_agents
    ]
    entries.append(
        {
            "class": "origin-unknown",
            "label": "unknown",
            "note": "pre-baseline or conflicting-history — origin is inconclusive",
        }
    )
    entries.append(
        {
            "class": "origin-uncertain",
            "label": "uncertain",
            "note": (
                "written while the capture layer was down -- authorship was "
                "never established and cannot be claimed as the author's own"
            ),
        }
    )
    entries.append(
        {
            "class": "origin-human",
            "label": "human",
            "note": "every surviving token in the sentence is the author's own",
        }
    )
    entries.append(
        {
            "class": "origin-mixed",
            "label": "mixed",
            "note": "the sentence's tokens carry more than one origin state",
        }
    )
    entries.append(
        {
            "class": "hull",
            "label": "hull",
            "note": (
                "the current span of surviving machine wording located "
                "within the sentence -- Layer 2 (descent, threshold-"
                "governed), nested inside but never merged with the Layer 1 "
                "origin colouring above"
            ),
        }
    )
    return tuple(entries)


def render(
    result: AnalysisResult,
    path: str,
    thresholds: dict[str, float],
    hooked_agents: Iterable[str],
) -> str:
    """Render one file's reading page: the draft as prose, origin-tinted."""
    file = next((item for item in result.files if item.path == path), None)
    if file is None:
        raise ValueError(f"{path} is not in the current derived analysis")
    ordered_known = _known_agents(hooked_agents)
    known = frozenset(ordered_known)
    views = _sentence_views(result, file, thresholds, known)
    paragraphs = _paragraphs(file, views)
    worklist_entries = tuple(
        _span_context(view)
        for view in sorted(
            (view for view in views if view.rank_tier is not None),
            key=lambda view: (view.rank_tier, view.index),
        )
    )
    dataset = {
        "path": file.path,
        "sentences": {str(view.index): view.detail for view in views},
    }
    context = {
        "is_index": False,
        "path": file.path,
        "ledger_tip": result.ledger_tip,
        "known_agents": ordered_known,
        "legend": _legend_entries(ordered_known),
        "paragraphs": paragraphs,
        "worklist_entries": worklist_entries,
        "dataset_json": _script_safe_json(dataset),
        "summary": {
            "sentence_count": len(views),
            "flagged_count": sum(
                1 for view in views if view.origin_class != "origin-human"
            ),
            "descended_count": sum(1 for view in views if view.descended),
        },
    }
    return _environment().get_template("view.html.j2").render(**context)


def render_index(
    result: AnalysisResult,
    thresholds: dict[str, float],
    hooked_agents: Iterable[str],
    paths: Iterable[str] | None = None,
) -> str:
    """Render the site entry point: every scoped file, linked, with counts."""
    known = frozenset(_known_agents(hooked_agents))
    available = {file.path for file in result.files}
    selected = tuple(sorted(available if paths is None else set(paths) & available))
    rows: list[dict[str, object]] = []
    for file in sorted(result.files, key=lambda item: item.path):
        if file.path not in selected:
            continue
        by_sentence = _lineage_by_sentence(result, file.path)
        surviving_tokens = sum(1 for token in file.tokens if token.origin.agent in known)
        open_descent = 0
        for index, unit in enumerate(file.sentences):
            tokens = file.tokens[unit.start_token : unit.end_token]
            if not tokens:
                continue
            agent_tokens = sum(token.origin.agent in known for token in tokens)
            unknown_tokens = sum(token.origin.agent == "unknown" for token in tokens)
            descended, _ = _resolve_descent(by_sentence, (index,), thresholds)
            if _is_open_descent(agent_tokens, unknown_tokens, descended):
                open_descent += 1
        rows.append(
            {
                "path": file.path,
                "href": _page_filename(file.path),
                "surviving_tokens": surviving_tokens,
                "open_descent": open_descent,
            }
        )
    context = {
        "is_index": True,
        "ledger_tip": result.ledger_tip,
        "known_agents": _known_agents(hooked_agents),
        "legend": _legend_entries(_known_agents(hooked_agents)),
        "rows": tuple(rows),
    }
    return _environment().get_template("view.html.j2").render(**context)


def write(
    result: AnalysisResult,
    cfg: "Config",
    paths: tuple[str, ...],
    out_dir: Path,
) -> Path:
    """Render pages under `out_dir` and return the CLI's entry path.

    `paths` follows `_paths_for_command`'s convention: an empty tuple means
    every file currently in `result`, a one-element tuple names a single
    file.  A single requested file's own page is the entry point; the whole
    scope's entry point is the index, since there is no one file to land on.
    """
    hooked_agents = tuple(
        sorted(agent for agent in cfg.agents if agent not in _RESERVED_FOR_HOOKED)
    )
    thresholds = cfg.thresholds
    selected = paths or tuple(sorted(file.path for file in result.files))
    out_dir.mkdir(parents=True, exist_ok=True)
    for path in selected:
        html = render(result, path, thresholds, hooked_agents)
        (out_dir / _page_filename(path)).write_text(html, encoding="utf-8")
    index_html = render_index(result, thresholds, hooked_agents, selected)
    (out_dir / "index.html").write_text(index_html, encoding="utf-8")
    if len(paths) == 1:
        return out_dir / _page_filename(paths[0])
    return out_dir / "index.html"
