"""Conservative matching of copied token spans against prior revisions.

The index searches *submitted prose* and nothing else. A token's `bucket`
decides whether it is prose an examiner reads or the author's own working
scaffolding -- inline `? comments`, fenced draftnotes, keepnotes, inline
footnotes, footnote markers, fence delimiters. Windows are selected over prose
positions, so apparatus is transparent to a match rather than a barrier in it:
prose either side of a comment is contiguous in window space, and a window
spans the gap in prose terms.

This is the treatment `tokenizer._hash_unit` already gives a unit, which hashes
`prose_indices` only so that editing a comment cannot perturb the identity of
the sentence around it. Before this, the copy channel alone retained the older,
bucket-blind rule: a comment or a renumbered footnote marker inside a copied
passage broke the window run in two, and whichever side fell under
`min_lexical_tokens` was stranded and minted to whoever saved the paste. That
failure only ever ran one way -- toward reading machine prose as the author's
own -- which is why the rule changed. Spec: "Apparatus and the copy channel".

Selecting windows over prose also narrows `min_lexical_tokens` itself, from a
count over every lexical token to a count over lexical *prose* tokens: a
comment's words no longer help a short passage reach the minimum. Prose under
the minimum that used to anchor on borrowed apparatus mass therefore no longer
anchors, which is the one band where this rule reports less agent authorship
than the old one. It is deliberate -- that anchor held only while the comment
survived the copy byte-identically, and blind counting could reach twelve on a
single word of prose beside an eleven-word comment, which is less prose
evidence than the minimum exists to require. Pinned by
`test_the_minimum_counts_prose_words_and_not_a_comment_s_lexical_mass`.

Transparency is not inheritance. Apparatus is spanned by a match without
belonging to it, exactly as `engine._inherit_units` assigns only
`prose_indices` and leaves the apparatus inside an exactly-matched unit to the
current editor.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from attribution.models import OriginRef, TokenSequence
from attribution.tokenizer import prose_indices


@dataclass(frozen=True)
class SpanCandidate:
    """One prior occurrence aligned to a destination span.

    `source_start` is an offset into the source's *prose* sequence, not into
    its raw tokens: the index works in prose coordinates throughout, and the
    two differ wherever the source carried apparatus. It orders candidates
    deterministically and is not a token index. The real token indices survive
    untouched on each origin in `origins`, which align one-for-one with the
    match's `dest_indices`.
    """

    commit_order: int
    source_start: int
    origins: tuple[OriginRef, ...]


@dataclass(frozen=True)
class SpanMatch:
    """A destination partition and every qualifying candidate covering it.

    `dest_indices` names the destination token positions the match actually
    covers -- submitted prose only, aligned one-for-one with each candidate's
    `origins`. `dest_start`/`dest_end` bound the region those positions occupy;
    any apparatus inside that region is spanned without being covered, and
    never appears in `dest_indices`.
    """

    dest_start: int
    dest_end: int
    dest_indices: tuple[int, ...]
    candidates: tuple[SpanCandidate, ...]


@dataclass(frozen=True)
class _Proposal:
    """An unpartitioned match in prose coordinates, before translation back."""

    dest_start: int
    dest_end: int
    candidates: tuple[SpanCandidate, ...]


@dataclass(frozen=True)
class _IndexedSource:
    source_id: int
    norms: tuple[str, ...]
    origins: tuple[OriginRef, ...]
    commit_order: int


@dataclass(frozen=True)
class _Anchor:
    source: _IndexedSource
    start: int
    end: int


def _anchor_hash(norms: tuple[str, ...]) -> bytes:
    normalized = "\x1f".join(norms)
    return hashlib.blake2b(normalized.encode("utf-8"), digest_size=16).digest()


def _prose_projection(
    sequence: TokenSequence,
) -> tuple[tuple[int, ...], tuple[str, ...], tuple[bool, ...]]:
    """Project a sequence onto its submitted prose.

    Returns the token positions of the prose tokens, their norms, and their
    lexical flags -- the three parallel arrays every later step works in.
    `prose_indices` is the one definition of which buckets count; there is no
    second bucket vocabulary here.
    """
    tokens = tuple(attributed.token for attributed in sequence)
    positions = prose_indices(tokens, 0, len(tokens))
    return (
        positions,
        tuple(tokens[position].norm for position in positions),
        tuple(tokens[position].lexical for position in positions),
    )


def _minimal_windows(
    lexical: tuple[bool, ...], lexical_tokens: int
) -> tuple[tuple[int, int], ...]:
    """Every minimal window over a prose sequence, in prose coordinates.

    A window runs from one lexical prose token to the `lexical_tokens`-th one
    after it inclusive, so internal punctuation is carried along and counts
    toward the hash without counting toward the minimum.
    """
    positions = tuple(index for index, flag in enumerate(lexical) if flag)
    if len(positions) < lexical_tokens:
        return ()
    return tuple(
        (positions[offset], positions[offset + lexical_tokens - 1] + 1)
        for offset in range(len(positions) - lexical_tokens + 1)
    )


def _origin_key(origin: OriginRef) -> tuple:
    return (
        origin.path,
        origin.commit,
        origin.token_index,
        origin.agent,
        tuple(
            (ref.agent, ref.commit, ref.path, ref.token_index)
            for ref in origin.candidates
        ),
    )


def _candidate_key(candidate: SpanCandidate) -> tuple:
    return (
        candidate.commit_order,
        candidate.origins[0].path if candidate.origins else "",
        candidate.source_start,
        tuple(_origin_key(origin) for origin in candidate.origins),
    )


def _in_token_coordinates(
    match: _Proposal, dest_positions: tuple[int, ...]
) -> SpanMatch:
    """Translate a prose-coordinate match back to destination token positions.

    `dest_positions[i]` is the token index of the i-th prose token, so the
    covered positions are exactly the images of the prose range. They stay
    aligned with the candidates' origins because both sides were projected the
    same way. `dest_start`/`dest_end` bound the region those positions occupy,
    which is wider than the match wherever apparatus sits inside it.

    A proposal is never empty, and the assertion says so rather than leaving
    the contract to `indices[0]`. Every proposal descends from a minimal
    window, which spans at least `min_lexical_tokens >= 1` lexical prose
    positions; the partition step then cuts those spans at strictly increasing
    boundaries and keeps only the slices that carry candidates. There is no
    path on which an empty range reaches here, and the caller has none to
    offer.
    """
    assert match.dest_end > match.dest_start, "a proposal covers at least one token"
    indices = tuple(
        dest_positions[position]
        for position in range(match.dest_start, match.dest_end)
    )
    return SpanMatch(indices[0], indices[-1] + 1, indices, match.candidates)


class SpanIndex:
    """Index minimal prose anchors and find maximal prior-history matches."""

    def __init__(self, min_lexical_tokens: int):
        if min_lexical_tokens < 1:
            raise ValueError("min_lexical_tokens must be positive")
        self.min_lexical_tokens = min_lexical_tokens
        self._anchors: dict[bytes, list[_Anchor]] = {}
        self._next_source_id = 0

    def add(self, source: TokenSequence, commit_order: int) -> None:
        """Add a committed sequence's submitted prose to the searchable history."""
        positions, norms, lexical = _prose_projection(source)
        indexed = _IndexedSource(
            self._next_source_id,
            norms,
            tuple(source[position].origin for position in positions),
            commit_order,
        )
        self._next_source_id += 1
        for start, end in _minimal_windows(lexical, self.min_lexical_tokens):
            digest = _anchor_hash(indexed.norms[start:end])
            self._anchors.setdefault(digest, []).append(_Anchor(indexed, start, end))

    def matches(self, destination: TokenSequence) -> tuple[SpanMatch, ...]:
        """Return deterministic non-overlapping maximal destination matches."""
        dest_positions, destination_norms, dest_lexical = _prose_projection(destination)
        grouped: dict[tuple[int, int], set[SpanCandidate]] = {}
        # Anchors inside one maximal equal run are redundant, but two *separate*
        # runs of one source can share an alignment delta.  Deduping on the delta
        # alone would drop the second run, so record the extended runs already
        # verified at each delta and skip only anchors those runs contain.
        verified_runs: dict[tuple[int, int], list[tuple[int, int]]] = {}

        for dest_start, dest_end in _minimal_windows(
            dest_lexical, self.min_lexical_tokens
        ):
            anchor_norms = destination_norms[dest_start:dest_end]
            for anchor in self._anchors.get(_anchor_hash(anchor_norms), ()):
                source = anchor.source
                if source.norms[anchor.start : anchor.end] != anchor_norms:
                    continue
                runs = verified_runs.setdefault(
                    (source.source_id, anchor.start - dest_start), []
                )
                if any(start <= dest_start and dest_end <= end for start, end in runs):
                    continue

                source_start = anchor.start
                maximal_dest_start = dest_start
                while (
                    source_start > 0
                    and maximal_dest_start > 0
                    and source.norms[source_start - 1]
                    == destination_norms[maximal_dest_start - 1]
                ):
                    source_start -= 1
                    maximal_dest_start -= 1

                source_end = anchor.end
                maximal_dest_end = dest_end
                while (
                    source_end < len(source.norms)
                    and maximal_dest_end < len(destination_norms)
                    and source.norms[source_end] == destination_norms[maximal_dest_end]
                ):
                    source_end += 1
                    maximal_dest_end += 1

                runs.append((maximal_dest_start, maximal_dest_end))
                candidate = SpanCandidate(
                    source.commit_order,
                    source_start,
                    source.origins[source_start:source_end],
                )
                grouped.setdefault((maximal_dest_start, maximal_dest_end), set()).add(
                    candidate
                )

        proposals = tuple(
            _Proposal(start, end, tuple(sorted(candidates, key=_candidate_key)))
            for (start, end), candidates in grouped.items()
        )
        starts: dict[int, set[int]] = {}
        ends: dict[int, set[int]] = {}
        for index, proposal in enumerate(proposals):
            starts.setdefault(proposal.dest_start, set()).add(index)
            ends.setdefault(proposal.dest_end, set()).add(index)
        boundaries = sorted(starts.keys() | ends.keys())
        active: set[int] = set()
        partitioned: list[_Proposal] = []
        for start, end in zip(boundaries, boundaries[1:], strict=False):
            active.difference_update(ends.get(start, ()))
            active.update(starts.get(start, ()))
            candidates: set[SpanCandidate] = set()
            for proposal_index in active:
                proposal = proposals[proposal_index]
                relative_start = start - proposal.dest_start
                relative_end = end - proposal.dest_start
                for candidate in proposal.candidates:
                    candidates.add(
                        SpanCandidate(
                            candidate.commit_order,
                            candidate.source_start + relative_start,
                            candidate.origins[relative_start:relative_end],
                        )
                    )
            if candidates:
                partitioned.append(
                    _Proposal(start, end, tuple(sorted(candidates, key=_candidate_key)))
                )

        # Order in prose coordinates -- longest *prose* match first -- and only
        # then translate back to real token positions. This is a determinism
        # choice, not a correctness one: the partitions are disjoint,
        # `engine._inherit_partial` applies every match, and its per-token
        # reduction is order-independent, so nothing downstream can observe
        # the ordering. Prose length is simply the sensible key -- ranking by
        # token span would rank a match by how much apparatus it happened to
        # cross, which is not a fact about the copied prose.
        ordered = sorted(
            partitioned,
            key=lambda match: (
                -(match.dest_end - match.dest_start),
                match.dest_start,
                match.dest_end,
                tuple(_candidate_key(candidate) for candidate in match.candidates),
            ),
        )
        return tuple(_in_token_coordinates(match, dest_positions) for match in ordered)
