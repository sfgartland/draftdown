from dataclasses import FrozenInstanceError

import pytest

from attribution.models import (
    AnalysisResult,
    AnalyzedFile,
    AttributedToken,
    CaptureCaveat,
    CommitInfo,
    OriginRef,
    SourceRef,
    Token,
    Unit,
)
from attribution.tokenizer import PROSE_BUCKETS, prose_indices, tokenize
from draftdown import classify_prose_spans


def test_tokenizer_assigns_disjoint_draftdown_buckets():
    text = """---
title: Apparatus
---
Body *word* with ^[inline note] and [link](https://example.test).

[^n]: proper footnote

```draftnote
draft words
```
```keepnote
keep words
```
`? margin words` and `code` $math$ <!-- hidden -->
"""
    doc = tokenize(text)
    actual = [(token.text, token.bucket) for token in doc.tokens if token.lexical]
    assert actual == [
        ("title", "apparatus"),
        ("Apparatus", "apparatus"),
        ("Body", "body"),
        ("word", "body"),
        ("with", "body"),
        ("inline", "inline_footnote"),
        ("note", "inline_footnote"),
        ("and", "body"),
        ("link", "body"),
        ("https", "apparatus"),
        ("example", "apparatus"),
        ("test", "apparatus"),
        ("proper", "proper_footnote"),
        ("footnote", "proper_footnote"),
        ("draft", "draftnote"),
        ("words", "draftnote"),
        ("keep", "keepnote"),
        ("words", "keepnote"),
        ("margin", "draftnote"),
        ("words", "draftnote"),
        ("and", "body"),
        ("code", "apparatus"),
        ("math", "apparatus"),
        ("hidden", "apparatus"),
    ]
    assert all(text[token.start : token.end] == token.text for token in doc.tokens)

    spans = classify_prose_spans(text)
    assert spans[0].start == 0
    assert spans[-1].end == len(text)
    assert all(left.end == right.start for left, right in zip(spans, spans[1:]))
    assert all(left.bucket != right.bucket for left, right in zip(spans, spans[1:]))
    with pytest.raises(FrozenInstanceError):
        spans[0].bucket = "body"


def test_token_offsets_are_code_points_not_utf8_bytes():
    text = "Möglichkeit bleibt offen."
    doc = tokenize(text)

    assert all(text[token.start : token.end] == token.text for token in doc.tokens)

    token = next(token for token in doc.tokens if token.text == "bleibt")
    byte_start = len(text[: token.start].encode("utf-8"))
    assert byte_start != token.start


def test_sentence_hash_is_reflow_invariant():
    wrapped = tokenize("A sentence wraps\nhere.")
    single_line = tokenize("A sentence wraps here.")
    assert [unit.norm_hash for unit in wrapped.sentences] == [
        unit.norm_hash for unit in single_line.sentences
    ]
    assert wrapped.tokens[-2].start == len("A sentence wraps\n")
    assert single_line.tokens[-2].start == len("A sentence wraps ")
    assert wrapped.tokens[-2].line == 2
    assert single_line.tokens[-2].line == 1


@pytest.mark.parametrize(
    "guard",
    (
        "e.g.",
        "Cf.",
        "p.",
        "ff.",
        "417a20.",
        "i.e.",
        "pp.",
        "ibid.",
        "esp.",
        "vol.",
    ),
)
def test_abbreviations_and_bekker_numbers_do_not_split_sentences(guard):
    doc = tokenize(f"See {guard} Aristotle argues. Next sentence.")
    assert len(doc.sentences) == 2


def test_an_ordinary_sentence_ending_in_no_still_splits():
    """`no.` stays unguarded on purpose.

    The English word ends sentences far more often in these drafts than the
    number abbreviation appears, and both directions cost only unit granularity.
    """
    doc = tokenize("The answer is no. Next sentence.")
    assert len(doc.sentences) == 2


def test_citations_footnotes_and_wikilinks_are_single_tokens():
    doc = tokenize("See @author-2020, [^note], and [[Concept#Heading]].")
    assert [token.text for token in doc.tokens if token.text[0] in "@["] == [
        "@author-2020",
        "[^note]",
        "[[Concept#Heading]]",
    ]


def test_terminal_citation_period_remains_a_sentence_boundary():
    doc = tokenize("See @author-2020. Next.")
    assert [token.text for token in doc.tokens] == [
        "See",
        "@author-2020",
        ".",
        "Next",
        ".",
    ]
    assert len(doc.sentences) == 2


def test_units_span_apparatus_but_stop_at_prose_bucket_and_blank_line_boundaries():
    """The inline footnote is apparatus: spanned by the unit, not a boundary.

    Only a change of *prose* bucket (body <-> proper_footnote) or a blank
    line still splits a unit -- superseding the old invariant that every
    unit was bucket-homogeneous, which was the fragmentation bug itself.
    """
    doc = tokenize("Body ^[note words] tail.\n\nSecond paragraph.")

    for unit in (*doc.sentences, *doc.paragraphs):
        tokens = doc.tokens[unit.start_token : unit.end_token]
        prose_buckets = {token.bucket for token in tokens if token.bucket in PROSE_BUCKETS}
        assert len(prose_buckets) <= 1

    assert any(
        token.bucket == "inline_footnote"
        for unit in doc.sentences
        for token in doc.tokens[unit.start_token : unit.end_token]
    )
    assert len(doc.sentences) == 2
    assert len([unit for unit in doc.paragraphs if unit.kind == "paragraph"]) == 2


def test_bare_cr_blank_line_starts_a_new_paragraph():
    doc = tokenize("First paragraph.\r\rSecond paragraph.")
    assert len(doc.paragraphs) == 2


def test_code_and_math_nested_in_notes_remain_apparatus():
    doc = tokenize(
        "^[note `code` and $math$]\n```draftnote\ndraft ``nested ` code`` words\n```\n"
    )
    actual = [(token.text, token.bucket) for token in doc.tokens if token.lexical]
    assert actual == [
        ("note", "inline_footnote"),
        ("code", "apparatus"),
        ("and", "inline_footnote"),
        ("math", "apparatus"),
        ("draft", "draftnote"),
        ("nested", "apparatus"),
        ("code", "apparatus"),
        ("words", "draftnote"),
    ]


def test_inline_note_opener_inside_code_does_not_capture_later_body():
    doc = tokenize("`^[not` ordinary note] tail")
    assert [(token.text, token.bucket) for token in doc.tokens if token.lexical] == [
        ("not", "apparatus"),
        ("ordinary", "body"),
        ("note", "body"),
        ("tail", "body"),
    ]


def test_note_syntax_inside_ordinary_fence_remains_apparatus():
    doc = tokenize(
        "```python\n"
        "[^n]: reference words\n"
        "^[inline words]\n"
        "`? draft words`\n"
        "::: draftnote\n"
        "div words\n"
        ":::\n"
        "```\n"
    )
    assert [(token.text, token.bucket) for token in doc.tokens if token.lexical] == [
        ("reference", "apparatus"),
        ("words", "apparatus"),
        ("inline", "apparatus"),
        ("words", "apparatus"),
        ("draft", "apparatus"),
        ("words", "apparatus"),
        ("draftnote", "apparatus"),
        ("div", "apparatus"),
        ("words", "apparatus"),
    ]


@pytest.mark.parametrize(
    "metadata",
    (
        "key: ^[inline metadata words]",
        "[^n]: reference metadata words",
        "key: `? draft metadata words`",
        "key: ::: draftnote div metadata words :::",
        "note: |\n  ```draftnote\n  fenced metadata words\n  ```",
    ),
    ids=(
        "inline-footnote",
        "reference-footnote",
        "inline-draftnote",
        "div-draftnote",
        "fenced-draftnote",
    ),
)
def test_note_syntax_inside_frontmatter_remains_apparatus(metadata):
    text = f"---\n{metadata}\n---\nBody words.\n"
    doc = tokenize(text)
    body_start = text.index("Body words.")

    frontmatter_tokens = [
        token for token in doc.tokens if token.lexical and token.start < body_start
    ]
    assert frontmatter_tokens
    assert {token.bucket for token in frontmatter_tokens} == {"apparatus"}
    assert [
        (token.text, token.bucket)
        for token in doc.tokens
        if token.lexical and token.start >= body_start
    ] == [("Body", "body"), ("words", "body")]


def test_shorter_fence_inside_note_is_lexical_note_content():
    doc = tokenize(
        "````draftnote\n"
        "outer words\n"
        "``` literal shorter fence words\n"
        "tail words\n"
        "````\n"
    )
    assert [(token.text, token.bucket) for token in doc.tokens if token.lexical] == [
        ("outer", "draftnote"),
        ("words", "draftnote"),
        ("literal", "draftnote"),
        ("shorter", "draftnote"),
        ("fence", "draftnote"),
        ("words", "draftnote"),
        ("tail", "draftnote"),
        ("words", "draftnote"),
    ]


def test_analysis_result_serialization_is_canonical():
    token = Token("Word", "word", 0, 4, 1, "body", True)
    unit = Unit("sentence", 0, 1, "hash")
    result = AnalysisResult(
        ledger_tip="tip",
        files=(
            AnalyzedFile(
                path="paper.md",
                commit="c1",
                tokens=(
                    AttributedToken(
                        token,
                        OriginRef(
                            "human",
                            "c1",
                            "paper.md",
                            0,
                            (SourceRef("claude", "c0", "source.md", 2),),
                        ),
                    ),
                ),
                sentences=(unit,),
                paragraphs=(Unit("paragraph", 0, 1, "hash"),),
                content_sha256="hash",
            ),
        ),
        commits=(CommitInfo("c1", "2026-08-17T12:00:00Z", "human", "watcher"),),
        caveats=(CaptureCaveat("c1", "watcher", "human", ("paper.md",)),),
    )
    assert result.to_dict() == {
        "ledger_tip": "tip",
        "files": (
            {
                "path": "paper.md",
                "commit": "c1",
                "content_sha256": "hash",
                "tokens": (
                    {
                        "token": {
                            "text": "Word",
                            "norm": "word",
                            "start": 0,
                            "end": 4,
                            "line": 1,
                            "bucket": "body",
                            "lexical": True,
                        },
                        "origin": {
                            "agent": "human",
                            "commit": "c1",
                            "path": "paper.md",
                            "token_index": 0,
                            "candidates": (
                                {
                                    "agent": "claude",
                                    "commit": "c0",
                                    "path": "source.md",
                                    "token_index": 2,
                                },
                            ),
                        },
                    },
                ),
                "sentences": (
                    {
                        "kind": "sentence",
                        "start_token": 0,
                        "end_token": 1,
                        "norm_hash": "hash",
                    },
                ),
                "paragraphs": (
                    {
                        "kind": "paragraph",
                        "start_token": 0,
                        "end_token": 1,
                        "norm_hash": "hash",
                    },
                ),
            },
        ),
        "commits": (
            {
                "commit": "c1",
                "authored_at": "2026-08-17T12:00:00Z",
                "agent": "human",
                "capture": "watcher",
            },
        ),
        "caveats": (
            {
                "commit": "c1",
                "capture": "watcher",
                "agent": "human",
                "paths": ("paper.md",),
            },
        ),
        "lineages": (),
    }
    assert result.to_json() == (
        '{"caveats":[{"agent":"human","capture":"watcher","commit":"c1",'
        '"paths":["paper.md"]}],"commits":[{"agent":"human",'
        '"authored_at":"2026-08-17T12:00:00Z","capture":"watcher",'
        '"commit":"c1"}],"files":[{"commit":"c1","content_sha256":"hash",'
        '"paragraphs":'
        '[{"end_token":1,"kind":"paragraph","norm_hash":"hash",'
        '"start_token":0}],"path":"paper.md","sentences":[{"end_token":1,'
        '"kind":"sentence","norm_hash":"hash","start_token":0}],"tokens":'
        '[{"origin":{"agent":"human","candidates":[{"agent":"claude",'
        '"commit":"c0","path":"source.md","token_index":2}],"commit":"c1",'
        '"path":"paper.md","token_index":0},"token":{"bucket":"body",'
        '"end":4,"lexical":true,"line":1,"norm":"word","start":0,'
        '"text":"Word"}}]}],"ledger_tip":"tip","lineages":[]}'
    )


def test_an_inline_comment_does_not_split_a_sentence():
    text = "The organism is prior to its parts `? check this` and so precedes them.\n"
    doc = tokenize(text)
    assert len(doc.sentences) == 1


def test_editing_an_inline_comment_leaves_the_sentence_hash_unchanged():
    before = tokenize("The organism is prior to its parts `? check this`.\n")
    after = tokenize("The organism is prior to its parts `? rewritten entirely`.\n")
    assert before.sentences[0].norm_hash == after.sentences[0].norm_hash


def test_an_ellipsis_does_not_end_a_sentence():
    doc = tokenize('He writes "the whole [...] precedes the part" here.\n')
    assert len(doc.sentences) == 1
    assert all(u.end_token - u.start_token > 1 for u in doc.sentences)


def _prose_free_units(doc):
    """Units that carry no prose (`PROSE_BUCKETS`) content at all.

    A phantom of this shape hashes to the constant `blake2b(b"")` regardless
    of what apparatus it spans, so it must never be minted.
    """
    return [
        unit
        for unit in (*doc.sentences, *doc.paragraphs)
        if not prose_indices(doc.tokens, unit.start_token, unit.end_token)
    ]


def test_body_and_footnote_prose_stay_separate_units():
    text = "Body prose here.\n[^a]: Footnote prose here.\n"
    doc = tokenize(text)
    buckets = {doc.tokens[u.start_token].bucket for u in doc.sentences}
    assert "body" in buckets and "proper_footnote" in buckets
    assert len(doc.sentences) == 2
    assert _prose_free_units(doc) == []


def test_a_footnote_marker_does_not_mint_its_own_zero_prose_sentence():
    """The `[^a]:` marker, sandwiched between the closing period of the body
    sentence and the footnote's own prose, has no prose of its own. Under
    this system's vocabulary it is not a sentence, so it must not become a
    third, phantom one -- it belongs to no sentence unit at all."""
    doc = tokenize("Body prose here.\n[^a]: Footnote prose here.\n")
    assert len(doc.sentences) == 2
    assert _prose_free_units(doc) == []


def test_a_trailing_comment_does_not_mint_its_own_zero_prose_sentence():
    doc = tokenize(
        "Body ends here. `? trailing comment`\n\nNext paragraph starts and ends.\n"
    )
    assert len(doc.sentences) == 2
    assert len(doc.paragraphs) == 2
    assert _prose_free_units(doc) == []


def test_a_trailing_comment_is_not_absorbed_into_the_preceding_sentence():
    """Round-2 finding: folding a trailing apparatus-only leftover *backward*
    into the sentence it trails would make every downstream consumer that
    iterates that sentence's token range count the apparatus's tokens as the
    sentence's own -- a clean human sentence next to an LLM-authored comment
    would then read as "mixed". The comment must belong to no sentence unit,
    not to this one."""
    doc = tokenize("Body ends here. `? trailing comment`\n\nNext paragraph.\n")
    first = doc.sentences[0]
    spanned = doc.tokens[first.start_token : first.end_token]
    assert [token.text for token in spanned] == ["Body", "ends", "here", "."]
    assert {token.bucket for token in spanned} == {"body"}


def test_editing_a_trailing_comment_leaves_the_sentence_hash_unchanged():
    before = tokenize("Body ends here. `? check this`\n\nNext paragraph.\n")
    after = tokenize("Body ends here. `? rewritten entirely`\n\nNext paragraph.\n")
    assert before.sentences[0].norm_hash == after.sentences[0].norm_hash


def test_a_standalone_draftnote_does_not_mint_its_own_zero_prose_paragraph():
    doc = tokenize(
        "First paragraph text.\n\n```draftnote\nscratch notes\n```\n\n"
        "Second paragraph text.\n"
    )
    assert len(doc.paragraphs) == 2
    assert _prose_free_units(doc) == []


def test_a_standalone_draftnote_is_not_absorbed_into_the_preceding_sentence():
    """The exact round-2 repro: a standalone fenced draftnote between two
    blank-line-separated prose paragraphs must not widen the preceding
    sentence's span to cover it, even though the paragraph-level merge (a
    separate, still-correct mechanism) folds it into the *paragraph*."""
    text = (
        "First paragraph text.\n\n```draftnote\nscratch notes\n```\n\n"
        "Second paragraph text.\n"
    )
    doc = tokenize(text)
    assert len(doc.sentences) == 2

    first = doc.sentences[0]
    spanned = doc.tokens[first.start_token : first.end_token]
    assert [token.text for token in spanned] == ["First", "paragraph", "text", "."]
    assert {token.bucket for token in spanned} == {"body"}
    assert {token.line for token in spanned} == {1}

    assert len(doc.paragraphs) == 2
    assert _prose_free_units(doc) == []


def test_a_dot_run_ends_the_sentence_when_followed_by_whitespace_and_a_capital():
    doc = tokenize("He trailed off.... And then continued speaking.\n")
    assert len(doc.sentences) == 2


def test_a_dot_run_with_no_following_whitespace_does_not_end_the_sentence():
    """Ambiguous by design, decided here: no whitespace at all right after
    the run reads as the author continuing straight through the ellipsis,
    not as two sentences run together with no separator."""
    doc = tokenize("He trailed off...New sentence begins here.\n")
    assert len(doc.sentences) == 1


def test_an_ellipsis_inside_a_quotation_still_lets_the_real_period_close_the_sentence():
    doc = tokenize('He finished. "...quoted material..." she said.\n')
    assert len(doc.sentences) == 2
