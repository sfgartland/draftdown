"""Deterministic replay of exact global and same-file token origins."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import cast

from attribution.config import RESERVED_AGENT_STATES, Config
from attribution.ledger import Ledger
from attribution.ledger_reader import LedgerFormatError, LedgerReader, RevisionEvent
from attribution.lineage import CarriedLineage, LineageTracker
from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AttributedToken,
    CaptureCaveat,
    CommitInfo,
    OriginRef,
    SourceRef,
    TokenizedDocument,
    Unit,
)
from attribution.span_match import SpanIndex
from attribution.store import GraphStore, build_cache_key
from attribution.tokenizer import prose_indices, tokenize


@dataclass(frozen=True)
class _ExactCandidate:
    norms: tuple[str, ...]
    origins: tuple[OriginRef, ...]
    # The source sentence's own descent state (spec Part 3), or `None` for a
    # paragraph-kind candidate and for a sentence with no roots or ancestry
    # to carry -- see `_publish`.
    lineage: CarriedLineage | None = None


_ExactIndex = dict[tuple[str, str], list[_ExactCandidate]]


class OriginEngine:
    """Replay the shadow ledger into current token-origin state."""

    def __init__(self, cfg: Config, ledger: Ledger, store: GraphStore):
        self.cfg = cfg
        self.ledger = ledger
        self.store = store

    def analyze(self, force: bool = False) -> AnalysisResult:
        """Return the exact cached result, or deterministically replay the ledger."""
        key = build_cache_key(self.cfg, self.ledger)
        events = LedgerReader(self.ledger).events(tip=key.ledger_tip)
        if not self._has_unknown_baseline(events):
            raise LedgerFormatError("ledger has no unknown baseline")
        if not force:
            cached = self.store.load(key)
            if cached is not None and self._cache_matches_events(cached, events):
                return cached

        result = self._replay(events, key.ledger_tip)
        self.store.replace(key, result)
        return result

    @staticmethod
    def _has_unknown_baseline(events: tuple[RevisionEvent | CommitInfo, ...]) -> bool:
        return any(
            event.agent == "unknown" and event.capture == "baseline" for event in events
        )

    @classmethod
    def _cache_matches_events(
        cls,
        cached: AnalysisResult,
        events: tuple[RevisionEvent, ...],
    ) -> bool:
        expected_commits = tuple(
            CommitInfo(event.commit, event.authored_at, event.agent, event.capture)
            for event in events
        )
        if not events or cached.ledger_tip != events[-1].commit:
            return False
        if cached.commits != expected_commits:
            return False

        expected_files = cls._current_contents(events)
        cached_files = {file.path: file for file in cached.files}
        if len(cached_files) != len(cached.files):
            return False
        if cached_files.keys() != expected_files.keys():
            return False
        for path, (commit, content) in expected_files.items():
            file = cached_files[path]
            if file.commit != commit:
                return False
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            if file.content_sha256 != digest:
                return False
        return True

    @staticmethod
    def _current_contents(
        events: tuple[RevisionEvent, ...],
    ) -> dict[str, tuple[str, str]]:
        """Track content once per *surviving* path, not once per historical snapshot.

        Cache validation only compares the current files, so tokenizing every
        superseded revision was pure waste on the hit path -- and even the
        surviving-file content no longer needs tokenizing, since a content
        hash comparison against the cached graph's stored digest is sufficient.
        """
        current: dict[str, tuple[str, str]] = {}
        for event in events:
            for snapshot in event.files:
                if snapshot.previous_path is not None:
                    current.pop(snapshot.previous_path, None)
                    current.pop(snapshot.path, None)
            for snapshot in event.files:
                if snapshot.content is None:
                    current.pop(snapshot.path, None)
                else:
                    current[snapshot.path] = (event.commit, snapshot.content)
        return current

    def _replay(
        self, events: tuple[RevisionEvent, ...], ledger_tip: str
    ) -> AnalysisResult:
        exact_index: _ExactIndex = {}
        span_index = SpanIndex(self.cfg.matching["copy_min_tokens"])
        current: dict[str, AnalyzedFile] = {}
        commits = tuple(
            CommitInfo(event.commit, event.authored_at, event.agent, event.capture)
            for event in events
        )
        commit_order = {event.commit: index for index, event in enumerate(events)}
        caveats: list[CaptureCaveat] = []
        tracker = LineageTracker(
            frozenset(self.cfg.agents) - RESERVED_AGENT_STATES,
            self.cfg.matching["root_min_tokens"],
        )

        for event in events:
            self._update_caveat_paths(caveats, event)
            if event.capture == "catchup" or (
                event.agent == "codex" and event.capture == "watcher"
            ):
                caveats.append(
                    CaptureCaveat(
                        event.commit,
                        event.capture,
                        event.agent,
                        tuple(
                            sorted(
                                snapshot.path
                                for snapshot in event.files
                                if snapshot.content is not None
                            )
                        ),
                    )
                )

            self._apply_renames(current, event)
            for snapshot in event.files:
                if snapshot.previous_path is not None:
                    tracker.rename(snapshot.previous_path, snapshot.path)
            completed: list[
                tuple[AnalyzedFile, tuple[int | None, ...], str | None,
                      dict[int, CarriedLineage]]
            ] = []
            for snapshot in sorted(event.files, key=lambda item: item.path):
                if snapshot.content is None:
                    current.pop(snapshot.path, None)
                    tracker.forget(snapshot.path)
                    continue
                previous = current.get(snapshot.path)
                # `parent_tokens` is this snapshot's same-path predecessor index
                # per token — replay-local state the descent overlay reads here.
                # `carried` is the copy-channel lineage (spec Part 3) captured
                # per sentence index while resolving this snapshot's origins.
                file, parent_tokens, carried = self._analyze_file(
                    event,
                    snapshot.path,
                    snapshot.content,
                    previous,
                    exact_index,
                    span_index,
                    commit_order,
                )
                current[snapshot.path] = file
                completed.append(
                    (file, parent_tokens, snapshot.previous_path, carried)
                )

            # Publish only after every path in this event has used the same
            # strictly-earlier view of the global index. `observe` runs
            # before `_publish` for each file so a file's lineage exists
            # before its units are published (spec Part 3) -- `observe`
            # touches no index, so this is safe, and it lets `_publish` read
            # this same file's own just-observed state via
            # `tracker.state_for`. This does not let one file in this event
            # see another file's same-event lineage: `carried` above was
            # already fixed for every file before this loop began, since it
            # comes from the exact-index lookups `_analyze_file` performed
            # in the loop above, strictly before any publishing this event
            # does at all (pinned by
            # `test_a_same_event_copy_inherits_the_sources_lineage`).
            for file, parent_tokens, previous_path, carried in completed:
                tracker.observe(
                    file.path,
                    event.commit,
                    event.agent,
                    file,
                    file.tokens,
                    parent_tokens,
                    previous_path,
                    carried,
                )
                self._publish(file, exact_index, tracker)
                span_index.add(file.tokens, commit_order[event.commit])

        return AnalysisResult(
            ledger_tip,
            tuple(sorted(current.values(), key=lambda item: item.path)),
            commits,
            tuple(caveats),
            tracker.result(),
        )

    @staticmethod
    def _update_caveat_paths(
        caveats: list[CaptureCaveat], event: RevisionEvent
    ) -> None:
        """Keep caveat paths attached only to active in-scope file lineage."""
        renames = tuple(
            (snapshot.previous_path, snapshot.path)
            for snapshot in event.files
            if snapshot.previous_path is not None
        )
        deleted = frozenset(
            snapshot.path for snapshot in event.files if snapshot.content is None
        )
        if not renames and not deleted:
            return
        rename_map = dict(renames)

        def active_path(path: str) -> str:
            """Resolve a same-event rename chain without collapsing a cycle."""
            original = path
            seen: set[str] = set()
            while path in rename_map:
                if path in seen:
                    return original
                seen.add(path)
                path = rename_map[path]
            return path

        for index, caveat in enumerate(caveats):
            paths = {active_path(path) for path in caveat.paths}
            paths.difference_update(deleted)
            caveats[index] = CaptureCaveat(
                caveat.commit,
                caveat.capture,
                caveat.agent,
                tuple(sorted(paths)),
            )

    @staticmethod
    def _apply_renames(current: dict[str, AnalyzedFile], event: RevisionEvent) -> None:
        renames = tuple(
            snapshot for snapshot in event.files if snapshot.previous_path is not None
        )
        if not renames:
            return
        before = current.copy()
        for snapshot in renames:
            current.pop(snapshot.previous_path, None)
            current.pop(snapshot.path, None)
        for snapshot in renames:
            previous = before.get(snapshot.previous_path)
            if previous is not None:
                current[snapshot.path] = previous

    def _analyze_file(
        self,
        event: RevisionEvent,
        path: str,
        content: str,
        previous: AnalyzedFile | None,
        exact_index: _ExactIndex,
        span_index: SpanIndex,
        commit_order: dict[str, int],
    ) -> tuple[AnalyzedFile, tuple[int | None, ...], dict[int, CarriedLineage]]:
        """Return the attributed file, its per-token parents, and carried lineage.

        The second element is the token's index in the *previous snapshot of
        this same path*, or `None` when the token is new here or was inherited
        from another path — a cross-file copy is provenance inheritance, not
        local descent. This is unchanged by carriage (spec Part 3): it still
        answers "same-path descent", nothing else.

        The third element, keyed by sentence index (into `document.sentences`),
        is the source sentence's own descent state for every sentence that
        exactly matched exactly one lineage-bearing global candidate --
        independent of whether that sentence also has a same-path parent.
        `LineageTracker.observe` decides whether to use it.
        """
        document = tokenize(content)
        assigned: list[OriginRef | None] = [None] * len(document.tokens)
        parents: list[int | None] = [None] * len(document.tokens)
        previous_consumed: set[int] = set()
        carried_lineage: dict[int, CarriedLineage] = {}

        if event.capture == "baseline":
            # Known limitation: a *non-first* baseline capture (a rebuilt
            # baseline over a path that already has a snapshot here) leaves
            # every parent `None` even though `previous` exists, discarding a
            # real descent edge. Left as is deliberately -- changing it would
            # move origin semantics, which this map must not do.
            assigned = [
                OriginRef("unknown", event.commit, path, index)
                for index in range(len(document.tokens))
            ]
        else:
            self._inherit_units(
                document,
                document.paragraphs,
                assigned,
                parents,
                exact_index,
                event,
                path,
                commit_order,
                previous,
                previous_consumed,
                carried_lineage,
            )
            self._inherit_units(
                document,
                document.sentences,
                assigned,
                parents,
                exact_index,
                event,
                path,
                commit_order,
                previous,
                previous_consumed,
                carried_lineage,
            )
            self._inherit_local(
                document, previous, assigned, parents, previous_consumed
            )
            provisional = tuple(origin is None for origin in assigned)
            for index, origin in enumerate(assigned):
                if origin is None:
                    assigned[index] = OriginRef(event.agent, event.commit, path, index)
            self._inherit_partial(
                document,
                assigned,
                provisional,
                span_index,
                event,
                path,
                commit_order,
            )

        return (
            AnalyzedFile(
                path,
                event.commit,
                tuple(
                    AttributedToken(token, assigned[index])
                    for index, token in enumerate(document.tokens)
                ),
                document.sentences,
                document.paragraphs,
                content_sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            ),
            tuple(parents),
            carried_lineage,
        )

    def _inherit_units(
        self,
        document: TokenizedDocument,
        units: tuple[Unit, ...],
        assigned: list[OriginRef | None],
        parents: list[int | None],
        exact_index: _ExactIndex,
        event: RevisionEvent,
        path: str,
        commit_order: dict[str, int],
        previous: AnalyzedFile | None,
        previous_consumed: set[int],
        carried_lineage: dict[int, CarriedLineage] | None = None,
    ) -> None:
        for unit_position, unit in enumerate(units):
            indices = prose_indices(
                document.tokens, unit.start_token, unit.end_token
            )
            if any(assigned[index] is not None for index in indices):
                continue
            norms = tuple(document.tokens[index].norm for index in indices)
            candidates = tuple(
                candidate
                for candidate in exact_index.get((unit.kind, unit.norm_hash), ())
                if candidate.norms == norms
            )
            if not candidates:
                continue
            # Carriage (spec Part 3): record the single unambiguous exact
            # candidate's own lineage for `observe` to consider adopting --
            # purely additive, and independent of the origin assignment
            # below (an ambiguous match, more than one candidate, never
            # carries; that case already falls through to the "unknown"
            # branch below on its own terms).
            if carried_lineage is not None:
                if unit.kind == "sentence":
                    if len(candidates) == 1 and candidates[0].lineage is not None:
                        carried_lineage[unit_position] = candidates[0].lineage
                else:
                    # A match resolved at paragraph granularity never
                    # queries the sentence-kind bucket, so a paragraph that
                    # IS exactly one sentence (the common case: a short,
                    # single-sentence paragraph) would otherwise never
                    # carry even though its own sentence-level candidate
                    # does. Probe that bucket directly for the coinciding
                    # sentence, under the same single-candidate rule.
                    self._carry_from_coinciding_sentence(
                        document, unit, norms, exact_index, carried_lineage
                    )
            selected = self._consume_previous_unit(
                document,
                unit,
                unit_position,
                previous,
                previous_consumed,
            )
            if selected is not None:
                # The consumed unit is norm-identical to this one over prose,
                # so its prose tokens line up position by position with ours
                # -- apparatus is transparent and carries no alignment of
                # its own.
                previous_indices = prose_indices(
                    cast(AnalyzedFile, previous).plain_tokens(),
                    selected.start_token,
                    selected.end_token,
                )
                for index, previous_index in zip(
                    indices, previous_indices, strict=True
                ):
                    parents[index] = previous_index
            for offset, index in enumerate(indices):
                origins = tuple(candidate.origins[offset] for candidate in candidates)
                if len({origin.agent for origin in origins}) == 1:
                    assigned[index] = min(
                        origins,
                        key=lambda origin: self._origin_sort_key(origin, commit_order),
                    )
                else:
                    assigned[index] = OriginRef(
                        "unknown",
                        event.commit,
                        path,
                        index,
                        self._candidate_refs(origins),
                    )

    @staticmethod
    def _carry_from_coinciding_sentence(
        document: TokenizedDocument,
        unit: Unit,
        norms: tuple[str, ...],
        exact_index: _ExactIndex,
        carried_lineage: dict[int, CarriedLineage],
    ) -> None:
        """Carriage for a paragraph that is exactly one sentence.

        `unit` (paragraph-kind) and the coinciding sentence share the same
        token range, hence the same prose norms -- so `norms`, already
        computed by the caller for `unit`, is valid for the sentence-kind
        lookup too. At most one sentence can coincide (sentences partition
        a paragraph's prose without overlap), so the first match found is
        the only one possible.
        """
        for sentence_index, sentence_unit in enumerate(document.sentences):
            if (sentence_unit.start_token, sentence_unit.end_token) != (
                unit.start_token,
                unit.end_token,
            ):
                continue
            candidates = tuple(
                candidate
                for candidate in exact_index.get(("sentence", unit.norm_hash), ())
                if candidate.norms == norms
            )
            if len(candidates) == 1 and candidates[0].lineage is not None:
                carried_lineage[sentence_index] = candidates[0].lineage
            return

    @staticmethod
    def _consume_previous_unit(
        document: TokenizedDocument,
        unit: Unit,
        unit_position: int,
        previous: AnalyzedFile | None,
        consumed: set[int],
    ) -> Unit | None:
        """Claim the same-path prior unit this one descends from, if any."""
        if previous is None:
            return None
        previous_units = (
            previous.paragraphs if unit.kind == "paragraph" else previous.sentences
        )
        previous_plain = previous.plain_tokens()
        current_norms = tuple(
            document.tokens[index].norm
            for index in prose_indices(
                document.tokens, unit.start_token, unit.end_token
            )
        )
        candidates: list[tuple[int, Unit]] = []
        for previous_position, previous_unit in enumerate(previous_units):
            # Hash first: it is a single comparison, whereas the `consumed` scan
            # is O(unit length) and was being paid for every previous unit,
            # including the overwhelming majority that cannot match anyway.
            if previous_unit.norm_hash != unit.norm_hash:
                continue
            previous_indices = range(previous_unit.start_token, previous_unit.end_token)
            if any(index in consumed for index in previous_indices):
                continue
            previous_norms = tuple(
                previous_plain[index].norm
                for index in prose_indices(
                    previous_plain, previous_unit.start_token, previous_unit.end_token
                )
            )
            if previous_norms == current_norms:
                candidates.append((previous_position, previous_unit))
        if not candidates:
            return None
        _, selected = min(
            candidates,
            key=lambda item: (
                item[0] != unit_position,
                abs(item[0] - unit_position),
                item[0],
                item[1].start_token,
            ),
        )
        consumed.update(range(selected.start_token, selected.end_token))
        return selected

    @staticmethod
    def _origin_sort_key(
        origin: OriginRef, commit_order: dict[str, int]
    ) -> tuple[int, str, int, str, str]:
        return (
            commit_order.get(origin.commit, len(commit_order)),
            origin.path,
            origin.token_index,
            origin.agent,
            origin.commit,
        )

    @staticmethod
    def _candidate_refs(origins: tuple[OriginRef, ...]) -> tuple[SourceRef, ...]:
        refs: set[SourceRef] = set()
        for origin in origins:
            if origin.candidates:
                refs.update(origin.candidates)
            else:
                refs.add(
                    SourceRef(
                        origin.agent,
                        origin.commit,
                        origin.path,
                        origin.token_index,
                    )
                )
        return tuple(
            sorted(
                refs,
                key=lambda ref: (
                    ref.agent,
                    ref.commit,
                    ref.path,
                    ref.token_index,
                ),
            )
        )

    @staticmethod
    def _inherit_local(
        document: TokenizedDocument,
        previous: AnalyzedFile | None,
        assigned: list[OriginRef | None],
        parents: list[int | None],
        previous_consumed: set[int],
    ) -> None:
        if previous is None:
            return
        previous_indices = [
            index
            for index in range(len(previous.tokens))
            if index not in previous_consumed
        ]
        current_indices = [
            index for index, origin in enumerate(assigned) if origin is None
        ]
        matcher = SequenceMatcher(
            a=[previous.tokens[index].token.norm for index in previous_indices],
            b=[document.tokens[index].norm for index in current_indices],
            autojunk=False,
        )
        for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
            if tag != "equal":
                continue
            for old_index, current_offset in zip(
                range(old_start, old_end), range(new_start, new_end), strict=True
            ):
                current_index = current_indices[current_offset]
                previous_index = previous_indices[old_index]
                assigned[current_index] = previous.tokens[previous_index].origin
                parents[current_index] = previous_index

    def _inherit_partial(
        self,
        document: TokenizedDocument,
        assigned: list[OriginRef | None],
        provisional: tuple[bool, ...],
        span_index: SpanIndex,
        event: RevisionEvent,
        path: str,
        commit_order: dict[str, int],
    ) -> None:
        """Attribute what is left over by matching it against prior revisions.

        The runs handed to the index are runs of provisional *prose*.
        Apparatus is skipped, neither breaking a run nor joining one: a comment
        or a footnote marker sitting inside a copied passage leaves that
        passage a single searchable run, whether or not the comment's own
        tokens happen to be provisional themselves. This is the projection
        `_inherit_units` and `_hash_unit` already work in -- one bucket
        vocabulary, one treatment of apparatus -- and it is what stops a
        one-word annotation from splitting a copy into two fragments too short
        to anchor, which minted machine prose to whoever saved the file.

        Skipping apparatus also means the index never assigns it an origin, in
        exact parallel with `_inherit_units`, which assigns only
        `prose_indices` and leaves the apparatus inside an exactly-matched unit
        to the current editor.
        """
        prose = prose_indices(document.tokens, 0, len(document.tokens))
        cursor = 0
        while cursor < len(prose):
            if not provisional[prose[cursor]]:
                cursor += 1
                continue
            stop = cursor + 1
            while stop < len(prose) and provisional[prose[stop]]:
                stop += 1
            run = prose[cursor:stop]

            destination = tuple(
                AttributedToken(
                    document.tokens[index], cast(OriginRef, assigned[index])
                )
                for index in run
            )
            for match in span_index.matches(destination):
                # `dest_indices` are positions in `destination`, which is
                # already prose-only, so they index straight back through
                # `run` to real token indices.
                for offset, destination_offset in enumerate(match.dest_indices):
                    index = run[destination_offset]
                    origins = tuple(
                        candidate.origins[offset] for candidate in match.candidates
                    )
                    if len({origin.agent for origin in origins}) == 1:
                        assigned[index] = min(
                            origins,
                            key=lambda origin: self._origin_sort_key(
                                origin, commit_order
                            ),
                        )
                    else:
                        assigned[index] = OriginRef(
                            "unknown",
                            event.commit,
                            path,
                            index,
                            self._candidate_refs(origins),
                        )
            cursor = stop

    @staticmethod
    def _publish(
        file: AnalyzedFile, exact_index: _ExactIndex, tracker: LineageTracker
    ) -> None:
        plain = file.plain_tokens()
        origins = tuple(token.origin for token in file.tokens)
        for units, is_sentences in (
            (file.paragraphs, False),
            (file.sentences, True),
        ):
            for position, unit in enumerate(units):
                # Same prose_indices call `_inherit_units` uses to build its
                # query -- one definition of a unit's norms, not two that
                # must be kept in sync by hand. Apparatus is transparent to
                # unit identity (Task 3), so it must be transparent here too:
                # a candidate's norms/origins cover only the tokens its hash
                # covers, or the equality check on the query side can never
                # hold for any unit that carries apparatus.
                indices = prose_indices(plain, unit.start_token, unit.end_token)
                # Carriage (spec Part 3): attach this sentence's own descent
                # state, read via `tracker.state_for` (already up to date --
                # `observe` for this same file has already run, per the
                # reorder in `_replay`) so a later exact match anywhere else
                # can carry it. Paragraph-kind candidates and sentences with
                # no roots/ancestry carry nothing (`lineage=None`), leaving
                # this identical to the pre-Task-10 candidate.
                lineage = None
                if is_sentences:
                    state = tracker.state_for(file.path, position)
                    if state is not None and (state.roots or state.ancestry):
                        position_of = {
                            absolute: offset
                            for offset, absolute in enumerate(indices)
                        }
                        lineage = CarriedLineage(
                            state.roots,
                            state.frontiers,
                            tuple(
                                frozenset(
                                    position_of[absolute]
                                    for absolute in descendants
                                    if absolute in position_of
                                )
                                for descendants in state.descendants
                            ),
                            state.ancestry,
                        )
                candidate = _ExactCandidate(
                    tuple(plain[index].norm for index in indices),
                    tuple(origins[index] for index in indices),
                    lineage,
                )
                # A paragraph that survives untouched was previously appended once
                # per save, so a stable unit accumulated one identical candidate
                # per snapshot and every later lookup re-filtered them all. That
                # duplication -- not file size -- is what made replay quadratic in
                # snapshot count. The reductions downstream are order-independent,
                # so dropping exact duplicates cannot change the result.  Sentence
                # candidates now also carry their descent state, so two otherwise
                # identical candidates whose lineage differs stay distinct -- the
                # dedup can only ever collapse a genuinely identical publication.
                bucket = exact_index.setdefault((unit.kind, unit.norm_hash), [])
                if candidate not in bucket:
                    bucket.append(candidate)
