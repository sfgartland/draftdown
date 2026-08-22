import draftdown

SAMPLE = (
    "---\ntitle: t\n---\n"
    "# Heading\n\n"
    "Body words here.\n\n"
    "[^a]: A named footnote.\n"
)


def test_parse_returns_a_document_preserving_source_bytes():
    doc = draftdown.parse(SAMPLE)
    assert doc.text == SAMPLE


def test_body_strips_frontmatter():
    doc = draftdown.parse(SAMPLE)
    assert "title: t" not in doc.body
    assert "Body words here." in doc.body


def test_breakdown_matches_the_functional_api():
    doc = draftdown.parse(SAMPLE)
    assert doc.breakdown == draftdown.compute_breakdown(SAMPLE)


def test_spans_match_the_functional_api():
    doc = draftdown.parse(SAMPLE)
    assert doc.spans == draftdown.classify_prose_spans(SAMPLE)


def test_sections_match_the_functional_api():
    doc = draftdown.parse(SAMPLE)
    assert [c.title for c in doc.sections.children] == ["Heading"]


def test_expensive_properties_are_cached():
    doc = draftdown.parse(SAMPLE)
    assert doc.spans is doc.spans
    assert doc.breakdown is doc.breakdown
