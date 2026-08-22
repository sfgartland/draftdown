"""The copy channel must read apparatus as transparent, not as a barrier.

`SpanIndex` is the only path that can attribute a *partial* copy -- a fragment
lifted from one place and spliced into new surrounding prose, where no
whole-unit match and no same-path predecessor exists
(`engine._inherit_partial`). Its minimal windows used to be selected on
`token.lexical` alone, blind to `token.bucket`, so any apparatus token sitting
inside a copied passage -- an inline `? comment`, a fenced draftnote, a
footnote marker -- broke the window run in two. Whichever side then fell under
`copy_min_tokens` was stranded and minted to the saving agent, which on a human
save is `human`.

Every failure of this channel therefore under-reports machine authorship: the
one direction that matters, since text reading as the author's own when a model
wrote it is the failure an examiner would care about. The unit layer has had
apparatus transparency since `_hash_unit` began hashing `prose_indices` only;
the span index is the one place that never received it.

Each test below records its measured pre-fix number in its docstring, so a
regression that reinstates the barrier is legible as such rather than as a
mysterious drop.

The last three tests are not about the barrier. Two pin the *narrowing* that
comes with transparency -- counting the minimum over prose alone means a
comment's words no longer help short prose reach it -- which is the one band
where this rule reports less agent authorship than the bucket-blind one, and
is recorded here so that it reads as a decision rather than as a side effect.
The third pins the engine's half of the rule: runs are segmented over prose,
so a comment already settled by an earlier save does not break the paste
around it.
"""

from collections import Counter

from test_engine import (
    analyzed_file,
    initialize,
    run_engine,
    snapshot,
)


# Twenty-two distinct lexical words, so a comment dropped after the twelfth
# splits the run 12 | 10 and one dropped after the eleventh splits it 11 | 11 --
# the two shapes that strand one side and both sides respectively, against a
# `copy_min_tokens` of 12.
PASSAGE_WORDS = (
    "alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel",
    "india", "juliet", "kilo", "lima", "mike", "november", "oscar", "papa",
    "quebec", "romeo", "sierra", "tango", "uniform", "victor",
)
PASSAGE = " ".join(PASSAGE_WORDS)
FIRST_TWELVE = " ".join(PASSAGE_WORDS[:12])
LAST_TEN = " ".join(PASSAGE_WORDS[12:])
FIRST_ELEVEN = " ".join(PASSAGE_WORDS[:11])
LAST_ELEVEN = " ".join(PASSAGE_WORDS[11:])

# Eight words: prose too short to anchor on its own against a `copy_min_tokens`
# of 12, but which reaches 12 once a four-word comment's lexical tokens are
# counted alongside it. The band the minimum's narrowing moves.
EIGHT_WORDS = " ".join(PASSAGE_WORDS[:8])
SHORT_COMMENT = "`? verify this against Allison`"

# Sixteen words that appear in no source at all: the over-attribution probe's
# denominator.
UNCOPIED_WORDS = (
    "almond", "birch", "cedar", "dogwood", "elm", "fir", "ginkgo", "hazel",
    "ironwood", "juniper", "katsura", "larch", "maple", "nutmeg", "olive",
    "poplar",
)
UNCOPIED = " ".join(UNCOPIED_WORDS)

# The two frames share no word, so no anchor window can straddle the boundary
# between frame and passage. Whatever the passage inherits, it inherits through
# the passage itself and not through its surroundings.
SOURCE_FRAME = "Zephyr coastline murmurs: {body}; harbour lantern dims.\n"
DESTINATION_FRAME = "Riverbank willow bends ({body}) twilight ferry departs.\n"


def agents_over(tokens, words=PASSAGE_WORDS):
    """Agent tally over the named words, ignoring frame and apparatus."""
    return Counter(
        attributed.origin.agent
        for attributed in tokens
        if attributed.token.text in words
    )


def splice(tmp_vault, destination_body, *, source_body=PASSAGE):
    """One claude source file, then one human file splicing part of it in.

    The destination is a brand-new path, so there is no same-path predecessor
    for `_inherit_local`, and its sentence and paragraph both differ from the
    source's, so `_inherit_units` cannot fire either. `_inherit_partial` is the
    only channel left.
    """
    cfg, ledger, _ = initialize(tmp_vault)
    source_commit = snapshot(
        cfg,
        ledger,
        "drafts/source.md",
        SOURCE_FRAME.format(body=source_body),
        "claude",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/dest.md",
        DESTINATION_FRAME.format(body=destination_body),
        "human",
    )
    result = run_engine(cfg, ledger)
    return source_commit, analyzed_file(result, "drafts/dest.md")


def test_an_inline_comment_inside_a_pasted_passage_does_not_split_the_copy(
    tmp_vault,
):
    """Measured before the fix: claude 12 / human 10 of 22.

    The comment falls after the twelfth word. The leading twelve lexical
    tokens still reach `copy_min_tokens` on their own and match; the trailing
    ten cannot, and were minted to the human who saved the paste. Ten words a
    model wrote read as the author's own, because he annotated them.
    """
    source_commit, dest = splice(
        tmp_vault,
        f"{FIRST_TWELVE} `? check Allison here` {LAST_TEN}",
    )

    assert agents_over(dest.tokens) == Counter({"claude": 22})
    assert all(
        attributed.origin.commit == source_commit
        for attributed in dest.tokens
        if attributed.token.text in PASSAGE_WORDS
    )


def test_the_comment_itself_stays_with_the_editor_who_wrote_it(tmp_vault):
    """Transparency is not inheritance.

    Apparatus is spanned by a match without being part of it, exactly as
    `_inherit_units` assigns only `prose_indices` and leaves the apparatus
    inside an exactly-matched unit to the current editor. The comment's own
    words are this human's; making the prose around them contiguous must not
    hand them to claude.
    """
    _, dest = splice(
        tmp_vault,
        f"{FIRST_TWELVE} `? check Allison here` {LAST_TEN}",
    )
    comment = [
        attributed
        for attributed in dest.tokens
        if attributed.token.bucket == "draftnote"
    ]

    assert [attributed.token.text for attributed in comment] == [
        "check",
        "Allison",
        "here",
    ]
    assert {attributed.origin.agent for attributed in comment} == {"human"}


def test_an_unannotated_paste_is_unchanged(tmp_vault):
    """Control. Measured before the fix: 22 of 22 claude, and it must stay so.

    Without apparatus there is nothing for bucket-awareness to change, so this
    case pins that the fix moves only the cases the barrier broke.
    """
    _, dest = splice(tmp_vault, PASSAGE)

    assert agents_over(dest.tokens) == Counter({"claude": 22})


def test_a_comment_stranding_both_sides_does_not_erase_the_copy(tmp_vault):
    """Measured before the fix: 0 of 22 -- the whole passage read human.

    With the comment after the eleventh word neither side reaches
    `copy_min_tokens`, so no anchor formed anywhere and the entire copied
    passage was minted to the saving human. This is the worst shape of the
    defect: nothing about the passage marks it as inherited at all.
    """
    _, dest = splice(
        tmp_vault,
        f"{FIRST_ELEVEN} `? check Allison here` {LAST_ELEVEN}",
    )

    assert agents_over(dest.tokens) == Counter({"claude": 22})


def test_dropping_a_footnote_marker_does_not_erase_the_copy(tmp_vault):
    """Measured before the fix: 0 of 22.

    A footnote marker is `apparatus` and non-lexical, so it never counted
    toward the twelve-token minimum -- but it sat *inside* the window range and
    so inside the anchor hash. Dropping it on paste changed every window that
    spanned it, and the two surviving runs of eleven were each too short. The
    trigger is whether a marker happens to survive a paste byte-identically: a
    fact about the apparatus, with no bearing on who wrote the prose.
    """
    _, dest = splice(
        tmp_vault,
        PASSAGE,
        source_body=f"{FIRST_ELEVEN}[^kant] {LAST_ELEVEN}",
    )

    assert agents_over(dest.tokens) == Counter({"claude": 22})


def test_renaming_a_footnote_marker_does_not_erase_the_copy(tmp_vault):
    """Measured before the fix: 0 of 22.

    The same defect under the commoner edit: the marker survives the paste but
    is renumbered, which is exactly what happens when copied prose lands in a
    file with its own footnote sequence.
    """
    _, dest = splice(
        tmp_vault,
        f"{FIRST_ELEVEN}[^k1] {LAST_ELEVEN}",
        source_body=f"{FIRST_ELEVEN}[^kant] {LAST_ELEVEN}",
    )

    assert agents_over(dest.tokens) == Counter({"claude": 22})


def test_a_same_file_paste_with_a_comment_keeps_its_whole_provenance(tmp_vault):
    """Measured before the fix: claude 12 / human 10 of 22, ten lost.

    The same-file case. The first paragraph is untouched, so `_inherit_units`
    consumes it and leaves `_inherit_local` nothing to diff the new paragraph
    against; the duplicate passage falls to the span index, which holds this
    file's own prior revision. The comment split it exactly as a cross-file
    paste would.
    """
    cfg, ledger, _ = initialize(tmp_vault)
    original = SOURCE_FRAME.format(body=PASSAGE)
    claude_commit = snapshot(cfg, ledger, "drafts/paper.md", original, "claude")
    pasted = DESTINATION_FRAME.format(
        body=f"{FIRST_TWELVE} `? check Allison here` {LAST_TEN}"
    )
    snapshot(cfg, ledger, "drafts/paper.md", f"{original}\n{pasted}", "human")

    file = analyzed_file(run_engine(cfg, ledger), "drafts/paper.md")
    second = file.paragraphs[1]
    copied = file.tokens[second.start_token : second.end_token]

    assert agents_over(copied) == Counter({"claude": 22})
    assert all(
        attributed.origin.commit == claude_commit
        for attributed in copied
        if attributed.token.text in PASSAGE_WORDS
    )


def test_apparatus_transparency_pulls_over_nothing_that_was_never_copied(
    tmp_vault,
):
    """The over-attribution guard. Measured before the fix: 0 of 16 wrong.

    Twelve claude words are pasted, a comment is dropped after them, and
    sixteen words the human wrote himself follow. Closing the prose gap must
    let the match reach the comment's far side only where the prose there
    actually matches the source; the maximal-extension walk must still stop at
    the first differing prose norm. The blindness could only ever
    under-attribute, so a fix that over-attributes would be a new defect rather
    than a repair.
    """
    _, dest = splice(
        tmp_vault,
        f"{FIRST_TWELVE} `? check Allison here` {UNCOPIED}",
        source_body=FIRST_TWELVE,
    )

    assert agents_over(dest.tokens, PASSAGE_WORDS[:12]) == Counter({"claude": 12})
    assert agents_over(dest.tokens, UNCOPIED_WORDS) == Counter({"human": 16})


def test_a_fenced_draftnote_between_paragraphs_is_transparent_too(tmp_vault):
    """A fenced note is bulkier apparatus, and splits paragraphs as well.

    The span index is not unit-bounded, so the prose either side of a fence was
    already one searchable region -- except that the fence's own tokens broke
    every window crossing it. Eleven words each side stranded the whole
    passage; measured before the fix: 0 of 22.
    """
    fenced = "\n\n```draftnote\nrework this transition later\n```\n\n"
    _, dest = splice(
        tmp_vault,
        f"{FIRST_ELEVEN}{fenced}{LAST_ELEVEN}",
    )

    assert agents_over(dest.tokens) == Counter({"claude": 22})


def test_the_minimum_counts_prose_words_and_not_a_comment_s_lexical_mass(
    tmp_vault,
):
    """The narrowing that comes with transparency, pinned deliberately.

    Selecting windows over prose positions also redefines `copy_min_tokens`
    from twelve lexical tokens to twelve lexical *prose* tokens: the lexical
    flags the minimum counts are now read off the prose projection, so a
    comment's words no longer help a passage reach the threshold. Here eight
    body words carry an attached four-word comment. Blind counting reached
    twelve and anchored; prose-only counting reaches eight and does not.

    Measured before the fix: claude 8 of 8. After: human 8 of 8. This is the
    one band in which the change reports *less* machine authorship, and it is
    accepted rather than worked around. The old anchor was real only while the
    comment survived the copy byte-identically -- shift a word inside it, or
    renumber it, and the same eight words read human again. Attribution that
    turns on whether an annotation was carried along is the arbitrariness the
    rest of this change exists to remove; keeping it for the under-twelve
    prose-word band would mean holding the barrier rule and the transparency
    rule at once -- apparatus transparent when window positions are chosen and
    load-bearing when window size is measured. Twelve words of prose is what
    the minimum was always meant to name. Spec: "Apparatus and the copy
    channel".
    """
    _, dest = splice(
        tmp_vault,
        f"{EIGHT_WORDS} {SHORT_COMMENT}",
        source_body=f"{EIGHT_WORDS} {SHORT_COMMENT}",
    )

    assert agents_over(dest.tokens, PASSAGE_WORDS[:8]) == Counter({"human": 8})


def test_twelve_prose_words_still_anchor_beside_the_same_comment(tmp_vault):
    """The other side of the band, so the narrowing reads as a boundary.

    Identical shape, four words longer: the prose alone now reaches the
    minimum, so the comment beside it is neither help nor hindrance. What the
    narrowing removed is the comment's contribution to the count, not the
    ability of annotated prose to anchor.
    """
    _, dest = splice(
        tmp_vault,
        f"{FIRST_TWELVE} {SHORT_COMMENT}",
        source_body=f"{FIRST_TWELVE} {SHORT_COMMENT}",
    )

    assert agents_over(dest.tokens, PASSAGE_WORDS[:12]) == Counter({"claude": 12})


def test_a_comment_already_in_the_file_does_not_split_the_paste_around_it(
    tmp_vault,
):
    """The engine-side half: apparatus is skipped whether or not it is new.

    `_inherit_partial` builds its runs from `prose_indices`, so what breaks a
    run is a non-provisional *prose* token and nothing else. The distinction
    matters because a comment inside a paste is often not new: here the human
    writes the annotation first, in a file of its own, and only then pastes the
    agent's passage around it. On that save `_inherit_local` matches the
    comment against the previous revision of the same path, so it is settled
    before the span index is consulted -- non-provisional apparatus sitting in
    the middle of provisional prose.

    Runs of provisional *tokens* would break at that comment, leaving eleven
    words each side, both under `copy_min_tokens`, and the whole
    twenty-two-word agent passage minted to the human who saved the paste --
    a total false clean. Runs of provisional *prose* skip the comment, and the
    passage stays one searchable run.

    Reverting `prose_indices` to `range(len(document.tokens))` in
    `_inherit_partial` yields `Counter({'human': 22})` here and leaves every
    other test in the suite green; as written it yields
    `Counter({'claude': 22})`. That one line is the whole of this test.
    """
    cfg, ledger, _ = initialize(tmp_vault)
    source_commit = snapshot(
        cfg,
        ledger,
        "drafts/source.md",
        SOURCE_FRAME.format(body=PASSAGE),
        "claude",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/dest.md",
        DESTINATION_FRAME.format(body="`? check Allison here`"),
        "human",
    )
    snapshot(
        cfg,
        ledger,
        "drafts/dest.md",
        DESTINATION_FRAME.format(
            body=f"{FIRST_ELEVEN} `? check Allison here` {LAST_ELEVEN}"
        ),
        "human",
    )

    dest = analyzed_file(run_engine(cfg, ledger), "drafts/dest.md")
    comment = [
        attributed
        for attributed in dest.tokens
        if attributed.token.bucket == "draftnote"
    ]

    # The comment really was settled by `_inherit_local`, not left provisional:
    # it still carries the human's own earlier save, so the run it sits in was
    # a run of provisional prose interrupted by non-provisional apparatus.
    assert [attributed.token.text for attributed in comment] == [
        "check",
        "Allison",
        "here",
    ]
    assert {attributed.origin.agent for attributed in comment} == {"human"}

    assert agents_over(dest.tokens) == Counter({"claude": 22})
    assert all(
        attributed.origin.commit == source_commit
        for attributed in dest.tokens
        if attributed.token.text in PASSAGE_WORDS
    )
