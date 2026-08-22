import pytest

from attribution import span_match
from attribution.models import AttributedToken, OriginRef, TokenSequence
from attribution.span_match import SpanIndex
from attribution.tokenizer import tokenize


WORDS = (
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
)


def attributed(
    text: str,
    *,
    agent: str = "claude",
    commit: str = "source-commit",
    path: str = "drafts/source.md",
) -> TokenSequence:
    return tuple(
        AttributedToken(token, OriginRef(agent, commit, path, index))
        for index, token in enumerate(tokenize(text).tokens)
    )


def test_minimum_counts_lexical_tokens_and_preserves_internal_punctuation():
    source = attributed(
        "one,  two three four five six seven eight nine ten eleven twelve"
    )
    index = SpanIndex(min_lexical_tokens=12)
    index.add(source, commit_order=0)

    destination = attributed(
        "ONE,\n two three four five six seven eight nine ten eleven twelve",
        agent="human",
        commit="destination-commit",
        path="drafts/destination.md",
    )
    match = index.matches(destination)

    assert [(item.dest_start, item.dest_end) for item in match] == [(0, 13)]
    assert tuple(
        origin.token_index for origin in match[0].candidates[0].origins
    ) == tuple(range(13))


def test_twelve_lexical_tokens_match_but_eleven_do_not():
    index = SpanIndex(min_lexical_tokens=12)
    index.add(attributed(" ".join(WORDS)), commit_order=0)

    twelve = attributed(
        " ".join(WORDS[1:13]),
        agent="human",
        commit="destination-commit",
        path="drafts/twelve.md",
    )
    eleven = attributed(
        " ".join(WORDS[1:12]),
        agent="human",
        commit="destination-commit",
        path="drafts/eleven.md",
    )

    assert [(item.dest_start, item.dest_end) for item in index.matches(twelve)] == [
        (0, 12)
    ]
    assert index.matches(eleven) == ()


def test_anchor_extends_to_maximal_equal_span():
    index = SpanIndex(min_lexical_tokens=12)
    index.add(attributed(" ".join(WORDS)), commit_order=0)

    destination = attributed(
        " ".join(WORDS),
        agent="human",
        commit="destination-commit",
        path="drafts/destination.md",
    )

    match = index.matches(destination)
    assert [(item.dest_start, item.dest_end) for item in match] == [(0, 14)]
    assert len(match[0].candidates) == 1


@pytest.mark.parametrize(
    ("longer_agent", "shorter_agent"),
    (("human", "claude"), ("claude", "human")),
)
def test_overlapping_qualifying_histories_are_partitioned_without_suppression(
    longer_agent,
    shorter_agent,
):
    index = SpanIndex(min_lexical_tokens=12)
    index.add(
        attributed(
            " ".join(WORDS),
            agent=longer_agent,
            path="drafts/long.md",
        ),
        commit_order=0,
    )
    index.add(
        attributed(
            " ".join(WORDS[1:13]),
            agent=shorter_agent,
            path="drafts/short.md",
        ),
        commit_order=1,
    )
    index.add(
        attributed(
            " ".join(WORDS[2:13]),
            agent="codex",
            path="drafts/too-short.md",
        ),
        commit_order=2,
    )

    destination = attributed(
        " ".join(WORDS),
        agent="human",
        commit="destination-commit",
        path="drafts/destination.md",
    )

    match = index.matches(destination)
    assert [(item.dest_start, item.dest_end) for item in match] == [
        (1, 13),
        (0, 1),
        (13, 14),
    ]
    assert [
        {candidate.origins[0].agent for candidate in item.candidates} for item in match
    ] == [
        {longer_agent, shorter_agent},
        {longer_agent},
        {longer_agent},
    ]
    assert all(
        candidate.origins[0].agent != "codex"
        for item in match
        for candidate in item.candidates
    )


def test_equally_spaced_duplicate_runs_in_one_source_are_not_collapsed():
    """Two distinct runs sharing an alignment delta are separate histories.

    A source that repeats the same wording with divergent provenance must offer
    *both* occurrences as candidates, or the destination silently inherits the
    first agent instead of resolving the conflict to ``unknown``.
    """
    run = " ".join(WORDS[:12])
    source_tokens = tokenize(f"{run} gap gap gap {run}").tokens
    source = tuple(
        AttributedToken(
            token,
            OriginRef(
                "human" if index < 15 else "claude",
                "source-commit",
                "drafts/source.md",
                index,
            ),
        )
        for index, token in enumerate(source_tokens)
    )
    index = SpanIndex(min_lexical_tokens=12)
    index.add(source, commit_order=0)

    destination = attributed(
        f"{run} pause pause pause {run}",
        agent="human",
        commit="destination-commit",
        path="drafts/destination.md",
    )
    match = index.matches(destination)

    assert [(item.dest_start, item.dest_end) for item in match] == [(0, 12), (15, 27)]
    assert [
        {candidate.origins[0].agent for candidate in item.candidates} for item in match
    ] == [{"claude", "human"}, {"claude", "human"}]


def test_hash_hits_are_verified_against_the_normalized_token_sequence(monkeypatch):
    monkeypatch.setattr(span_match, "_anchor_hash", lambda _norms: b"collision")
    index = SpanIndex(min_lexical_tokens=12)
    index.add(attributed(" ".join(WORDS[:12])), commit_order=0)
    different = attributed(
        "one two three four five six seven eight nine ten eleven different",
        agent="human",
        commit="destination-commit",
        path="drafts/destination.md",
    )

    assert index.matches(different) == ()


def test_windows_are_built_over_prose_positions_and_span_apparatus():
    """Apparatus is transparent to the index, not a break in it.

    The source carries a footnote marker in the middle of a twelve-word run.
    That marker is `apparatus` and non-lexical, so it never counted toward the
    minimum -- but it used to sit inside the anchor's token range, so every
    window crossing it hashed differently from the same prose without it, and
    the two six-word halves were each far too short to anchor on their own.
    Selecting window positions over submitted-prose positions makes the prose
    either side of it contiguous in window space, so one window covers the
    whole run.

    `dest_indices` names the destination positions the match actually covers,
    aligned one-for-one with the candidate's origins; `dest_start`/`dest_end`
    merely bound the region they occupy.
    """
    index = SpanIndex(min_lexical_tokens=12)
    index.add(
        attributed(f"{' '.join(WORDS[:6])}[^kant] {' '.join(WORDS[6:12])}"),
        commit_order=0,
    )

    destination = attributed(
        " ".join(WORDS[:12]),
        agent="human",
        commit="destination-commit",
        path="drafts/destination.md",
    )
    match = index.matches(destination)

    assert len(match) == 1
    assert match[0].dest_indices == tuple(range(12))
    assert (match[0].dest_start, match[0].dest_end) == (0, 12)
    assert [origin.agent for origin in match[0].candidates[0].origins] == [
        "claude"
    ] * 12
    # The marker sits at source index 6, so the second half's origins keep
    # their real token indices: the projection drops apparatus, it does not
    # renumber prose.
    assert tuple(
        origin.token_index for origin in match[0].candidates[0].origins
    ) == (0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12)


def test_a_destination_comment_does_not_break_a_matching_run():
    """The destination side of the same rule.

    The comment's own tokens are `draftnote` and `apparatus`; they are skipped
    when the window positions are chosen, so the prose either side of them is
    one run. The comment is spanned by the match without being covered by it --
    `dest_indices` never names its positions.

    This is also where `dest_start`/`dest_end` are pinned. They are the only
    fields that must be *translated* back out of prose coordinates, and this
    is the only fixture where the two coordinate systems differ: twelve
    covered prose positions occupy a seventeen-token region, because the
    comment's five tokens sit inside it. Left untranslated they would read
    `(0, 12)`, which names a region ending in the middle of the comment.
    """
    index = SpanIndex(min_lexical_tokens=12)
    index.add(attributed(" ".join(WORDS[:12])), commit_order=0)

    destination = attributed(
        f"{' '.join(WORDS[:6])} `? check this` {' '.join(WORDS[6:12])}",
        agent="human",
        commit="destination-commit",
        path="drafts/destination.md",
    )
    match = index.matches(destination)
    comment = {
        index
        for index, item in enumerate(destination)
        if item.token.bucket not in ("body", "proper_footnote")
    }

    assert len(match) == 1
    assert len(match[0].dest_indices) == 12
    assert (match[0].dest_start, match[0].dest_end) == (0, len(destination))
    assert (match[0].dest_start, match[0].dest_end) == (0, 17)
    assert not comment & set(match[0].dest_indices)
    assert [
        destination[position].token.text for position in match[0].dest_indices
    ] == list(WORDS[:12])
