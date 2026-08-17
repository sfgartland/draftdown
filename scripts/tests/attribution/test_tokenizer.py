from attribution.tokenizer import tokenize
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
    assert all(text[token.start:token.end] == token.text for token in doc.tokens)

    spans = classify_prose_spans(text)
    assert spans[0].start == 0
    assert spans[-1].end == len(text)
    assert all(left.end == right.start for left, right in zip(spans, spans[1:]))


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


def test_abbreviations_and_bekker_numbers_do_not_split_sentences():
    doc = tokenize(
        "Cf. the text, e.g. an example on p. 4 ff. before 417a20. "
        "The conclusion follows."
    )
    assert len(doc.sentences) == 2


def test_citations_footnotes_and_wikilinks_are_single_tokens():
    doc = tokenize("See @author-2020, [^note], and [[Concept#Heading]].")
    assert [token.text for token in doc.tokens if token.text[0] in "@["] == [
        "@author-2020",
        "[^note]",
        "[[Concept#Heading]]",
    ]


def test_units_stop_at_bucket_and_blank_line_boundaries():
    doc = tokenize("Body ^[note words] tail.\n\nSecond paragraph.")

    for unit in (*doc.sentences, *doc.paragraphs):
        buckets = {token.bucket for token in doc.tokens[unit.start_token:unit.end_token]}
        assert len(buckets) == 1
    assert len([unit for unit in doc.paragraphs if unit.kind == "paragraph"]) == 6


def test_bare_cr_blank_line_starts_a_new_paragraph():
    doc = tokenize("First paragraph.\r\rSecond paragraph.")
    assert len(doc.paragraphs) == 2


def test_code_and_math_nested_in_notes_remain_apparatus():
    doc = tokenize(
        "^[note `code` and $math$]\n"
        "```draftnote\n"
        "draft ``nested ` code`` words\n"
        "```\n"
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
