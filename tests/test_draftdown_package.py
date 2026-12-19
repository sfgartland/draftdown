"""Guards the package boundary: the flat public surface must survive the split."""
import pytest

import draftdown

PUBLIC_SURFACE = [
    # transform
    "strip_frontmatter", "transform_criticmarkup", "prepare_for_pandoc",
    "strip_inline_footnotes",
    # counting
    "compute_breakdown", "count_words",
    # spans
    "ProseSpan", "classify_prose_spans",
    # document
    "Section", "parse_markdown",
    # dialect constants used directly by consumers
    "RE_CRITIC_ADD", "RE_CRITIC_DEL", "RE_CRITIC_SUB", "RE_CRITIC_HL",
    "RE_CRITIC_COM", "RE_FENCED_BLOCK", "RE_FENCED_DRAFTNOTE",
    "RE_FENCED_KEEPNOTE", "RE_DIV_DRAFTNOTE", "RE_DIV_KEEPNOTE",
    "RE_INLINE_DRAFTNOTE", "RE_INLINE_FOOTNOTE", "RE_REF_FOOTNOTE_DEF",
    "RE_HEADING",
]


def test_every_public_name_is_exported():
    missing = [name for name in PUBLIC_SURFACE if not hasattr(draftdown, name)]
    assert missing == [], f"package dropped public names: {missing}"


def test_semantic_version_is_declared():
    assert isinstance(draftdown.SEMANTIC_VERSION, str)
    assert draftdown.SEMANTIC_VERSION


def test_palimpsest_private_symbols_still_importable():
    """Palimpsest imports these today; 1.x keeps them working."""
    from draftdown import _WORD_RE, _fenced_regions, classify_prose_spans  # noqa: F401


def test_dialect_module_owns_the_syntax():
    from draftdown import dialect
    assert dialect.RE_CRITIC_ADD.search("{++x++}")
    assert dialect.RE_INLINE_DRAFTNOTE.search("a `? note` b")
    assert dialect.WORD_RE.fullmatch("state-of-the-art")
    assert dialect.WORD_RE.fullmatch("don't")


def test_word_re_public_alias_is_the_same_object():
    """The promotion must be an alias, not a copy -- Palimpsest embeds
    WORD_RE.pattern in its own tokenizer regex."""
    from draftdown import dialect, WORD_RE, _WORD_RE
    assert WORD_RE is dialect.WORD_RE
    assert _WORD_RE is dialect.WORD_RE


def test_transform_module_owns_the_rewrites():
    from draftdown import transform
    assert transform.transform_criticmarkup("{++a++}", mode="strip") == "a"
    assert transform.transform_criticmarkup("{--a--}", mode="strip") == ""
    assert "criticIns" in transform.transform_criticmarkup("{++a++}")
    # Frontmatter is blanked, not deleted, so body line numbers survive.
    stripped = transform.strip_frontmatter("---\nk: v\n---\nbody")
    assert stripped.strip() == "body"
    assert stripped.count("\n") == 3


BREAKDOWN_KEYS = {
    "body", "proper_footnotes", "inline_footnotes", "draftnotes", "keepnotes",
}


def test_counting_module_owns_the_totals():
    from draftdown import counting
    breakdown = counting.compute_breakdown("one two three")
    assert set(breakdown) == BREAKDOWN_KEYS
    assert breakdown["body"] == 3


def test_count_words_tuple_is_body_plus_proper_footnotes_then_everything():
    from draftdown import counting
    text = "body words here\n\n[^a]: footnote words\n\n```draftnote\nnote words\n```\n"
    filtered, unfiltered = counting.count_words(text)
    breakdown = counting.compute_breakdown(text)
    assert filtered == breakdown["body"] + breakdown["proper_footnotes"]
    assert unfiltered == sum(breakdown.values())


def test_spans_module_owns_classification():
    from draftdown import spans
    result = spans.classify_prose_spans("plain body prose")
    assert result
    assert all(isinstance(s, spans.ProseSpan) for s in result)
    assert {s.bucket for s in result} == {"body"}


def test_span_buckets_use_the_singular_vocabulary():
    """Palimpsest's PROSE_BUCKETS is frozenset(('body', 'proper_footnote')).
    These names are load-bearing; renaming them changes attribution."""
    from draftdown import spans
    assert "proper_footnote" in spans.SPAN_BUCKETS
    assert "apparatus" in spans.SPAN_BUCKETS
    assert "proper_footnotes" not in spans.SPAN_BUCKETS


def test_fenced_regions_public_alias_is_the_same_object():
    from draftdown import spans, _fenced_regions
    assert _fenced_regions is spans.fenced_regions


def test_apparatus_is_classified_apart_from_body():
    from draftdown import spans
    text = "body words `? a note` more body"
    buckets = {s.bucket for s in spans.classify_prose_spans(text)}
    assert "body" in buckets
    assert buckets - {"body"}, "the inline note must not be classified as body"


def test_legacy_module_is_gone():
    import importlib
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("draftdown._legacy")


def test_document_module_owns_the_section_tree():
    from draftdown import document
    root = document.parse_markdown("# A\n\nword word\n\n## B\n\nword\n")
    assert root.level == 0
    assert [c.title for c in root.children] == ["A"]
    assert [c.title for c in root.children[0].children] == ["B"]


def test_package_declares_no_runtime_dependencies():
    """Zero dependencies is a selling point; guard it."""
    tomllib = pytest.importorskip("tomllib")  # Python 3.11+; the floor is 3.10
    from pathlib import Path

    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert data["project"]["dependencies"] == []
    assert data["project"]["requires-python"] == ">=3.10"
    assert data["project"]["name"] == "draftdown"
