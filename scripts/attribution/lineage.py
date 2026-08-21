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

from attribution.descent import (
    content_norms,
    edit_similarity,
    survival,
    vocabulary_overlap,
)
from attribution.models import (
    AnalyzedFile,
    AncestorRef,
    DescentSignals,
    SentenceLineage,
    TaintRoot,
    TokenizedDocument,
    TokenSequence,
    Unit,
)
from attribution.tokenizer import prose_indices


def _signals_key(signals: DescentSignals) -> tuple[float, float, float]:
    return (signals.survival, signals.edit_similarity, signals.vocabulary)


def _root_key(root: TaintRoot) -> tuple[str, str, str, int, tuple[str, ...]]:
    return (root.commit, root.agent, root.path, root.sentence_index, root.norms)


def _ancestor_key(ref: AncestorRef) -> tuple[str, str, str, tuple[str, ...]]:
    return (ref.commit, ref.agent, ref.path, ref.norms)


def hull_indices(
    attributed_tokens: TokenSequence,
    descendants: frozenset[int],
    start: int,
    end: int,
) -> tuple[int, ...]:
    """The contiguous lexical-token hull spanning a root's surviving descendants.

    Spec §4.1, binding: let `lo`/`hi` be the lowest/highest current token
    indices among the root's surviving descendants; the hull is every
    **lexical** token in `[lo, hi]`, in current order, bounded by the
    containing sentence `[start, end)`. An empty descendant set yields an
    empty hull -- which is how a broken lineage reads `(0, 0, 0)`.

    This is the ONE place the hull is computed. `_signals` measures against
    it here; `reports.py` (Task 12) derives its display offsets from these
    same indices, so the two can never silently diverge the way
    `viewer.py`'s reimplementation of `reports._descended_work_item`'s
    condition once did.

    Comparing the bare descendant subsequence against the root instead of
    this hull would make `edit_similarity` mathematically equal to
    `survival` -- the parent chain links only norm-identical tokens, so the
    descendants are always an order-preserving subsequence of the root with
    identical norms, and TER over a deletions-only alignment reduces to
    `|desc| / |root|` exactly. The hull restores independence: a human
    insertion between two surviving agent tokens lowers `edit_similarity`
    while `survival` stays put.
    """
    if not descendants:
        return ()
    lo = max(min(descendants), start)
    hi = min(max(descendants) + 1, end)
    return tuple(
        index for index in range(lo, hi) if attributed_tokens[index].token.lexical
    )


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


@dataclass(frozen=True)
class CarriedLineage:
    """One sentence's descent identity as it travels through the copy channel.

    Built by `OriginEngine._publish` from `LineageTracker.state_for` and
    attached to the exact-index candidate for that sentence (spec Part 3).
    `observe` adopts it wholesale -- including any break already recorded in
    `frontiers` -- when a unit has no local same-path parent but matched this
    candidate exactly.

    `descendant_offsets` are positions within the *source* unit's own
    prose-index list, not absolute token indices of either file: the
    candidate can still be matched long after the source file's own token
    numbering has moved on (or the source path no longer exists), so only a
    position relative to the unit's own prose tokens is portable. `observe`
    remaps each offset through the destination unit's own prose-index list.
    """

    roots: tuple[TaintRoot, ...]
    frontiers: tuple[tuple[DescentSignals, ...], ...]
    descendant_offsets: tuple[frozenset[int], ...]
    ancestry: tuple[AncestorRef, ...]


class LineageTracker:
    """Accumulate sentence descent across a replay, one snapshot at a time.

    The tracker holds, per path, the sentence list of that path's *previous*
    snapshot together with each sentence's roots, frontiers and ancestry, and
    rebuilds that state on every `observe`.  `result()` reports the final
    state, so deleted paths contribute nothing and renamed paths report under
    the name they now carry.
    """

    def __init__(self, known_agents: frozenset[str], root_min_tokens: int = 4):
        self.known_agents = known_agents
        self.root_min_tokens = root_min_tokens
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

    def state_for(self, path: str, sentence_index: int) -> _Sentence | None:
        """The carried state for one sentence, or `None` if untracked.

        Read by `OriginEngine._publish` to attach a published candidate's
        source lineage, so the engine never reaches into `_state` directly
        (spec Part 3). Renames are flushed first, same as `observe`.
        """
        self._flush_renames()
        sentences = self._state.get(path)
        if sentences is None or not (0 <= sentence_index < len(sentences)):
            return None
        return sentences[sentence_index]

    def observe(
        self,
        path: str,
        commit: str,
        agent: str,
        document: TokenizedDocument | AnalyzedFile,
        attributed_tokens: TokenSequence,
        parent_tokens: tuple[int | None, ...],
        previous_path: str | None,
        carried: dict[int, CarriedLineage] | None = None,
    ) -> None:
        """Fold one analyzed snapshot of `path` into the carried state.

        `document` is read only for its sentence units, so either a raw
        `TokenizedDocument` or the `AnalyzedFile` the engine already holds will
        do; origins come from `attributed_tokens`.  `parent_tokens` is the
        engine's same-path predecessor index per token: `None` for a token
        authored here or inherited from another path.

        `carried`, keyed by sentence index, is the copy-channel identity
        (spec Part 3) the engine captured while resolving this same
        snapshot's token origins: a sentence with no local same-path parent
        that exactly matched one lineage-bearing global candidate. It is
        adopted wholesale in place of minting fresh -- see the loop body.
        """
        self._flush_renames()
        previous = self._state.get(path)
        if previous is None and previous_path is not None:
            # Correct even when the caller did not announce the rename first.
            previous = self._state.get(previous_path)
        previous_starts = tuple(sentence.start_token for sentence in previous or ())

        # The bare `Token` view of this snapshot, hoisted out of the sentence
        # loop: `prose_indices` needs one per unit -- for the mint partition
        # and for carriage decoding alike -- and rebuilding this tuple per
        # sentence would be quadratic in the file's token count.
        plain = tuple(item.token for item in attributed_tokens)

        rebuilt: list[_Sentence] = []
        for index, unit in enumerate(document.sentences):
            parents = self._parents(unit, parent_tokens, previous, previous_starts)
            candidate = carried.get(index) if carried else None

            if not parents and candidate is not None:
                # Carriage (spec Part 3): no local same-path continuity, but
                # this sentence exactly matched one lineage-bearing global
                # candidate -- adopt its roots, frontiers, descendants and
                # ancestry wholesale rather than minting fresh, so a break
                # already recorded on the source survives the copy. No new
                # measurement is taken here: the destination's current norms
                # equal the candidate's own by construction of the exact
                # match, so any fresh point would be dominated by (at best
                # tie, never beat) what the candidate already carries -- see
                # the module docstring's `dominates`/`prune` contract.
                roots = candidate.roots
                frontiers = candidate.frontiers
                ancestry = candidate.ancestry
                destination = prose_indices(
                    plain, unit.start_token, unit.end_token
                )
                descendants = tuple(
                    frozenset(
                        destination[offset]
                        for offset in offsets
                        if offset < len(destination)
                    )
                    for offsets in candidate.descendant_offsets
                )
            else:
                roots, frontiers, descendants, ancestry = self._inherit(
                    previous, parents
                )

                # Advance each inherited root's descendant set into this
                # snapshot's index space before measuring -- `_signals` needs
                # current-space indices to compute the hull.
                descendants = tuple(
                    self._advance(
                        previous_descendants,
                        parent_tokens,
                        unit.start_token,
                        unit.end_token,
                    )
                    for previous_descendants in descendants
                )
                frontiers = tuple(
                    prune(
                        frontier,
                        (
                            self._signals(
                                attributed_tokens,
                                desc,
                                root,
                                unit.start_token,
                                unit.end_token,
                            ),
                        ),
                    )
                    for root, frontier, desc in zip(
                        roots, frontiers, descendants, strict=True
                    )
                )

            # Mint one root per origin group not already covered by an
            # inherited root (spec §4). INV-1: this partitions purely on
            # each token's own origin, never on this snapshot's observing
            # `agent`/`commit` -- a copied group is anchored where it was
            # actually authored, not where it happens to be read.
            #
            # The partition runs over `prose_indices`, not the raw unit span
            # (final review, item 4). Apparatus -- inline `? ...` draftnotes,
            # fences, inline footnotes -- is transparent by the same rule that
            # keeps it out of `_hash_unit`'s identity and out of `_publish`'s
            # carried descendant offsets, so an agent leaving a comment on a
            # human sentence must not mint a root whose norms are the
            # comment's words. Minting over prose only is what makes mint,
            # unit identity and carriage agree on what prose is. INV-1 is
            # untouched: the comment's tokens still read as agent-authored at
            # the token layer, which is where agent presence is decided.
            groups: dict[tuple[str, str], list[int]] = {}
            for token_index in prose_indices(plain, unit.start_token, unit.end_token):
                token = attributed_tokens[token_index]
                if token.origin.agent not in self.known_agents:
                    continue
                if not token.token.lexical:
                    continue
                groups.setdefault(
                    (token.origin.agent, token.origin.commit), []
                ).append(token_index)

            covered = {(root.agent, root.commit) for root in roots}
            for (group_agent, group_commit), token_indices in sorted(groups.items()):
                if (group_agent, group_commit) in covered:
                    continue
                norms = tuple(
                    attributed_tokens[token_index].token.norm
                    for token_index in token_indices
                )
                if len(content_norms(norms)) < self.root_min_tokens:
                    continue
                roots = roots + (
                    TaintRoot(group_commit, group_agent, path, index, norms),
                )
                frontiers = frontiers + ((),)
                descendants = descendants + (frozenset(token_indices),)

            # Freshly minted roots were appended in origin-group order, not
            # `_root_key` order -- re-sort the three parallel tuples together
            # so every collection this module hands out is sorted, per the
            # module's own determinism rule.
            if roots:
                roots, frontiers, descendants = zip(
                    *sorted(
                        zip(roots, frontiers, descendants, strict=True),
                        key=lambda triple: _root_key(triple[0]),
                    )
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
    def _signals(
        attributed_tokens: TokenSequence,
        descendants: frozenset[int],
        root: TaintRoot,
        start: int,
        end: int,
    ) -> DescentSignals:
        """Measure the root's surviving descendants and their hull against a0.

        Three definitions, binding (spec §4.1):

        * `survival`'s denominator is `len(content_norms(root.norms))` --
          content-scoped, not the current sentence length and not the raw
          descendant count. Deleting root tokens must drive survival down; a
          shrinking denominator would hide exactly that. The numerator counts
          only the surviving descendants' content tokens too: function words
          are what a rewrite cannot avoid reusing, so counting them inflates
          survival exactly where the standard needs it to fall.
        * `edit_similarity` and `vocabulary_overlap` compare `root.norms`
          against the *hull* of the descendants' current positions
          (`hull_indices`), not the bare descendant subsequence. The parent
          chain links only norm-identical tokens, so the bare subsequence is
          always an order-preserving subsequence of the root with identical
          norms -- comparing that against the root would make
          `edit_similarity` mathematically equal to `survival`, collapsing
          the three-signal break rule into one. The hull pulls in the
          surviving descendants' current lexical neighbours (human
          insertions included), restoring an independent dimension.
        * `root.norms` itself stores every lexical token of the group, content
          and function words alike -- TER needs the function words to judge
          structure. Only the survival *count* is content-scoped.

        An empty descendant set gives an empty hull, hence `(0, 0, 0)` -- the
        break.
        """
        root_content = content_norms(root.norms)
        surviving_content = content_norms(
            tuple(
                attributed_tokens[index].token.norm for index in sorted(descendants)
            )
        )
        hull = tuple(
            attributed_tokens[index].token.norm
            for index in hull_indices(attributed_tokens, descendants, start, end)
        )
        return DescentSignals(
            survival(len(surviving_content), len(root_content)),
            edit_similarity(hull, root.norms),
            vocabulary_overlap(hull, root.norms),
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
