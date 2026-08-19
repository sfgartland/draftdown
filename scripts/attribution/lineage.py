"""Sentence descent: taint roots, root-anchored signals, pruned frontiers.

The token layer answers *who typed these bytes*.  This layer answers the
question the user actually asks — *does this sentence still descend from an
LLM draft after I revised it?* — by carrying, for every sentence of every
surviving file, the agent snapshots it descends from and how far it has drifted
from each of them.

Three rules shape everything here:

* **Root-anchored, never step-chained.**  Every signal compares the current
  sentence to the taint root `a0` directly.  Per-step decay would let twenty
  trivial edits launder an LLM sentence one hair at a time; comparing against
  `a0` makes cumulative drift the only thing that counts.
* **No thresholds.**  This module stores signal *values*.  Deciding what counts
  as "broken" belongs to the report layer, so the user can retune without
  rebuilding the graph.
* **Deterministic output.**  Every collection is sorted before it leaves this
  module; no set or dict iteration order ever reaches the result.

Like `descent`, this module is pure: no filesystem, no git, no config.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass

from attribution.descent import edit_similarity, survival, vocabulary_overlap
from attribution.models import (
    AnalyzedFile,
    AncestorRef,
    AttributedToken,
    DescentSignals,
    SentenceLineage,
    TaintRoot,
    TokenizedDocument,
    TokenSequence,
    Unit,
)


def _signals_key(signals: DescentSignals) -> tuple[float, float, float]:
    return (signals.survival, signals.edit_similarity, signals.vocabulary)


def _root_key(root: TaintRoot) -> tuple[str, str, str, int, tuple[str, ...]]:
    return (root.commit, root.agent, root.path, root.sentence_index, root.norms)


def _ancestor_key(ref: AncestorRef) -> tuple[str, str, str, tuple[str, ...]]:
    return (ref.commit, ref.agent, ref.path, ref.norms)


def prune(
    frontier: tuple[DescentSignals, ...],
    candidates: tuple[DescentSignals, ...],
) -> tuple[DescentSignals, ...]:
    """Fold `candidates` into `frontier`, keeping only the Pareto-minimal set.

    The report layer will ask one question of the stored history: *did this
    lineage ever break?*, where a triple breaks under thresholds
    `(Ts, Te, Tv)` when `survival <= Ts and edit <= Te and vocabulary <= Tv` —
    a conjunction of upper bounds.  If `u` is componentwise `<=` `t` then
    `t` breaking implies `u` breaks too, so `t` can never be the triple that
    decides the answer while `u` is stored.  Dropping the dominated (larger)
    triple is therefore lossless for every threshold set at once, which is what
    keeps stickiness evaluable in the report layer without storing all history.
    """
    kept = list(frontier)
    for candidate in candidates:
        if any(stored.dominates(candidate) for stored in kept):
            continue
        kept = [stored for stored in kept if not candidate.dominates(stored)]
        kept.append(candidate)
    return tuple(sorted(kept, key=_signals_key))


@dataclass(frozen=True)
class _Sentence:
    """One sentence's carried state between two snapshots of a path."""

    start_token: int
    end_token: int
    roots: tuple[TaintRoot, ...]
    frontiers: tuple[tuple[DescentSignals, ...], ...]
    descendants: tuple[frozenset[int], ...]
    ancestry: tuple[AncestorRef, ...]


class LineageTracker:
    """Accumulate sentence descent across a replay, one snapshot at a time.

    The tracker holds, per path, the sentence list of that path's *previous*
    snapshot together with each sentence's roots, frontiers and ancestry, and
    rebuilds that state on every `observe`.  `result()` reports the final
    state, so deleted paths contribute nothing and renamed paths report under
    the name they now carry.
    """

    def __init__(self, known_agents: frozenset[str]):
        self.known_agents = known_agents
        self._state: dict[str, tuple[_Sentence, ...]] = {}
        self._pending_renames: list[tuple[str, str]] = []

    def rename(self, previous_path: str, path: str) -> None:
        """Carry a path's sentence state to the name it now has.

        Queued rather than applied, so a batch of renames resolves against the
        pre-rename state exactly as `OriginEngine._apply_renames` does — that
        is what keeps a same-event swap (`a -> b`, `b -> a`) from collapsing.
        The queue is flushed by the next `observe`, `forget` or `result`.
        """
        self._pending_renames.append((previous_path, path))

    def forget(self, path: str) -> None:
        """Drop a deleted path; its sentences are no longer anywhere."""
        self._flush_renames()
        self._state.pop(path, None)

    def observe(
        self,
        path: str,
        commit: str,
        agent: str,
        document: TokenizedDocument | AnalyzedFile,
        attributed_tokens: TokenSequence,
        parent_tokens: tuple[int | None, ...],
        previous_path: str | None,
    ) -> None:
        """Fold one analyzed snapshot of `path` into the carried state.

        `document` is read only for its sentence units, so either a raw
        `TokenizedDocument` or the `AnalyzedFile` the engine already holds will
        do; origins come from `attributed_tokens`.  `parent_tokens` is the
        engine's same-path predecessor index per token: `None` for a token
        authored here or inherited from another path.
        """
        self._flush_renames()
        previous = self._state.get(path)
        if previous is None and previous_path is not None:
            # Correct even when the caller did not announce the rename first.
            previous = self._state.get(previous_path)
        previous_starts = tuple(sentence.start_token for sentence in previous or ())

        rebuilt: list[_Sentence] = []
        for index, unit in enumerate(document.sentences):
            tokens = attributed_tokens[unit.start_token : unit.end_token]
            lexical = tuple(token for token in tokens if token.token.lexical)
            parents = self._parents(unit, parent_tokens, previous, previous_starts)
            roots, frontiers, descendants, ancestry = self._inherit(previous, parents)
            if self._retaints(agent, commit, lexical):
                # Re-tainting starts a new root through the token layer: the
                # agent's post-edit state becomes `a0` and the drift measured
                # against the superseded roots no longer describes this text.
                ancestry = self._supersede(ancestry, roots)
                roots = (
                    TaintRoot(
                        commit,
                        agent,
                        path,
                        index,
                        tuple(token.token.norm for token in lexical),
                    ),
                )
                frontiers = ((),)
                # A freshly minted root's descendants are its own lexical
                # tokens -- the same tokens that make up its `norms`.
                descendants = (
                    frozenset(
                        unit.start_token + offset
                        for offset, token in enumerate(tokens)
                        if token.token.lexical
                    ),
                )
            else:
                frontiers = tuple(
                    prune(frontier, (self._signals(lexical, root),))
                    for root, frontier in zip(roots, frontiers, strict=True)
                )
                descendants = tuple(
                    self._advance(
                        previous_descendants,
                        parent_tokens,
                        unit.start_token,
                        unit.end_token,
                    )
                    for previous_descendants in descendants
                )
            rebuilt.append(
                _Sentence(
                    unit.start_token,
                    unit.end_token,
                    roots,
                    frontiers,
                    descendants,
                    ancestry,
                )
            )
        self._state[path] = tuple(rebuilt)

    def result(self) -> tuple[SentenceLineage, ...]:
        """Every surviving sentence that carries descent, in a stable order.

        A sentence with neither roots nor ancestry is untouched by any agent,
        so it is omitted: absence is the clean case, and emitting a record per
        sentence of the vault would bloat the cache for no added answer.
        """
        self._flush_renames()
        lineages = [
            SentenceLineage(
                path,
                index,
                sentence.roots,
                sentence.frontiers,
                sentence.ancestry,
                tuple(tuple(sorted(indices)) for indices in sentence.descendants),
            )
            for path, sentences in self._state.items()
            for index, sentence in enumerate(sentences)
            if sentence.roots or sentence.ancestry
        ]
        return tuple(
            sorted(lineages, key=lambda item: (item.path, item.sentence_index))
        )

    def _retaints(
        self, agent: str, commit: str, tokens: tuple[AttributedToken, ...]
    ) -> bool:
        """True when a known agent authored part of this sentence right here.

        `tokens` must already be filtered to lexical tokens: punctuation and
        markup carry no authorship, so counting them would mint a fresh root
        over an edit that touched no prose, and a sentence with no lexical
        tokens at all would mint an empty-norm root by arithmetic accident.
        """
        if agent not in self.known_agents:
            return False
        return any(token.origin.commit == commit for token in tokens)

    @staticmethod
    def _parents(
        unit: Unit,
        parent_tokens: tuple[int | None, ...],
        previous: tuple[_Sentence, ...] | None,
        previous_starts: tuple[int, ...],
    ) -> tuple[int, ...]:
        """The distinct previous sentences covering this sentence's parents.

        A sentence with no parents is new here; a split yields one parent for
        several sentences and a merge yields several parents for one.
        """
        if not previous:
            return ()
        found: set[int] = set()
        for index in range(unit.start_token, min(unit.end_token, len(parent_tokens))):
            parent = parent_tokens[index]
            if parent is None:
                continue
            # Sentence ranges are ordered and disjoint, so the owning sentence
            # is the last one starting at or before the parent token.
            position = bisect_right(previous_starts, parent) - 1
            if 0 <= position and parent < previous[position].end_token:
                found.add(position)
        return tuple(sorted(found))

    @staticmethod
    def _inherit(
        previous: tuple[_Sentence, ...] | None,
        parents: tuple[int, ...],
    ) -> tuple[
        tuple[TaintRoot, ...],
        tuple[tuple[DescentSignals, ...], ...],
        tuple[frozenset[int], ...],
        tuple[AncestorRef, ...],
    ]:
        """Union the parents' roots, frontiers, descendants and ancestry.

        Two parents that share a root contribute one root whose frontier is the
        Pareto-minimal set of both, and whose descendant set is the union of
        both branches — a merge must not lose either branch's evidence of
        drift, nor either branch's surviving tokens. The returned descendant
        sets are still in the *previous* snapshot's token-index space; the
        caller advances them through this snapshot's `parent_tokens`.
        """
        if not previous or not parents:
            return (), (), (), ()
        merged: dict[TaintRoot, tuple[DescentSignals, ...]] = {}
        merged_descendants: dict[TaintRoot, frozenset[int]] = {}
        ancestry: set[AncestorRef] = set()
        for parent in parents:
            state = previous[parent]
            for root, frontier, descendants in zip(
                state.roots, state.frontiers, state.descendants, strict=True
            ):
                merged[root] = prune(merged.get(root, ()), frontier)
                merged_descendants[root] = (
                    merged_descendants.get(root, frozenset()) | descendants
                )
            ancestry.update(state.ancestry)
        roots = tuple(sorted(merged, key=_root_key))
        return (
            roots,
            tuple(merged[root] for root in roots),
            tuple(merged_descendants[root] for root in roots),
            tuple(sorted(ancestry, key=_ancestor_key)),
        )

    @staticmethod
    def _advance(
        previous_descendants: frozenset[int],
        parent_tokens: tuple[int | None, ...],
        start: int,
        end: int,
    ) -> frozenset[int]:
        """Carry a descendant set forward one snapshot through the parent chain."""
        return frozenset(
            index
            for index in range(start, min(end, len(parent_tokens)))
            if parent_tokens[index] in previous_descendants
        )

    @staticmethod
    def _supersede(
        ancestry: tuple[AncestorRef, ...], roots: tuple[TaintRoot, ...]
    ) -> tuple[AncestorRef, ...]:
        """Keep superseded roots as ancestry when a re-taint replaces them."""
        refs = set(ancestry)
        refs.update(
            AncestorRef(root.commit, root.agent, root.path, root.norms)
            for root in roots
        )
        return tuple(sorted(refs, key=_ancestor_key))

    @staticmethod
    def _signals(
        lexical: tuple[AttributedToken, ...], root: TaintRoot
    ) -> DescentSignals:
        """Measure the current sentence against `root`, never against the step.

        Only lexical tokens count.  Punctuation and apparatus carry no
        authorship, and letting them in would make a period swapped for an
        exclamation mark read as revision of the prose.
        """
        norms = tuple(token.token.norm for token in lexical)
        surviving = sum(
            1
            for token in lexical
            if token.origin.commit == root.commit and token.origin.agent == root.agent
        )
        return DescentSignals(
            survival(surviving, len(lexical)),
            edit_similarity(norms, root.norms),
            vocabulary_overlap(norms, root.norms),
        )

    def _flush_renames(self) -> None:
        """Apply queued renames against the pre-rename state, as a batch."""
        if not self._pending_renames:
            return
        renames = tuple(self._pending_renames)
        self._pending_renames.clear()
        before = dict(self._state)
        for previous_path, path in renames:
            self._state.pop(previous_path, None)
            self._state.pop(path, None)
        for previous_path, path in renames:
            carried = before.get(previous_path)
            if carried is not None:
                self._state[path] = carried
