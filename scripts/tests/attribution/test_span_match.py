from attribution.models import AttributedToken, OriginRef, TokenSequence
from attribution import span_match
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


def test_longest_overlapping_match_wins_deterministically():
    index = SpanIndex(min_lexical_tokens=12)
    index.add(attributed(" ".join(WORDS), path="drafts/long.md"), commit_order=0)
    index.add(
        attributed(" ".join(WORDS[1:13]), path="drafts/short.md"),
        commit_order=1,
    )

    destination = attributed(
        " ".join(WORDS),
        agent="human",
        commit="destination-commit",
        path="drafts/destination.md",
    )

    match = index.matches(destination)
    assert [(item.dest_start, item.dest_end) for item in match] == [(0, 14)]
    assert match[0].candidates[0].origins[0].path == "drafts/long.md"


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
