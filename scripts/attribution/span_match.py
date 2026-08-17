"""Conservative matching of copied token spans against prior revisions."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from attribution.models import OriginRef, TokenSequence


@dataclass(frozen=True)
class SpanCandidate:
    """One prior occurrence aligned to a destination span."""

    commit_order: int
    source_start: int
    origins: tuple[OriginRef, ...]


@dataclass(frozen=True)
class SpanMatch:
    """A destination partition and every qualifying candidate covering it."""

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


def _minimal_windows(
    sequence: TokenSequence, lexical_tokens: int
) -> tuple[tuple[int, int], ...]:
    positions = tuple(
        index for index, attributed in enumerate(sequence) if attributed.token.lexical
    )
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


class SpanIndex:
    """Index minimal lexical anchors and find maximal prior-history matches."""

    def __init__(self, min_lexical_tokens: int):
        if min_lexical_tokens < 1:
            raise ValueError("min_lexical_tokens must be positive")
        self.min_lexical_tokens = min_lexical_tokens
        self._anchors: dict[bytes, list[_Anchor]] = {}
        self._next_source_id = 0

    def add(self, source: TokenSequence, commit_order: int) -> None:
        """Add a committed sequence to the searchable history."""
        indexed = _IndexedSource(
            self._next_source_id,
            tuple(attributed.token.norm for attributed in source),
            tuple(attributed.origin for attributed in source),
            commit_order,
        )
        self._next_source_id += 1
        for start, end in _minimal_windows(source, self.min_lexical_tokens):
            digest = _anchor_hash(indexed.norms[start:end])
            self._anchors.setdefault(digest, []).append(_Anchor(indexed, start, end))

    def matches(self, destination: TokenSequence) -> tuple[SpanMatch, ...]:
        """Return deterministic non-overlapping maximal destination matches."""
        destination_norms = tuple(attributed.token.norm for attributed in destination)
        grouped: dict[tuple[int, int], set[SpanCandidate]] = {}
        # Anchors inside one maximal equal run are redundant, but two *separate*
        # runs of one source can share an alignment delta.  Deduping on the delta
        # alone would drop the second run, so record the extended runs already
        # verified at each delta and skip only anchors those runs contain.
        verified_runs: dict[tuple[int, int], list[tuple[int, int]]] = {}

        for dest_start, dest_end in _minimal_windows(
            destination, self.min_lexical_tokens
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
            SpanMatch(start, end, tuple(sorted(candidates, key=_candidate_key)))
            for (start, end), candidates in grouped.items()
        )
        starts: dict[int, set[int]] = {}
        ends: dict[int, set[int]] = {}
        for index, proposal in enumerate(proposals):
            starts.setdefault(proposal.dest_start, set()).add(index)
            ends.setdefault(proposal.dest_end, set()).add(index)
        boundaries = sorted(starts.keys() | ends.keys())
        active: set[int] = set()
        partitioned: list[SpanMatch] = []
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
                    SpanMatch(start, end, tuple(sorted(candidates, key=_candidate_key)))
                )

        return tuple(
            sorted(
                partitioned,
                key=lambda match: (
                    -(match.dest_end - match.dest_start),
                    match.dest_start,
                    match.dest_end,
                    tuple(_candidate_key(candidate) for candidate in match.candidates),
                ),
            )
        )
