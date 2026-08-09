import pytest
import draftdown
import subprocess
import tempfile
import os

def test_inline_draftnote_transformation():
    # 1. Test Python Pre-processing
    raw_md = "This is some prose with an inline `? test note` in it."
    processed = draftdown.prepare_for_pandoc(raw_md)
    assert "[test note]{.draftnote-inline}" in processed

def test_fenced_draftnote_transformation():
    raw_md = "```draftnote\nThis is a block note.\n```"
    processed = draftdown.prepare_for_pandoc(raw_md)
    assert "::: draftnote" in processed
    assert "This is a block note." in processed

def test_criticmarkup_transformation():
    raw_md = "This is a {++test++}."
    processed = draftdown.prepare_for_pandoc(raw_md)
    assert "[test]{.criticIns}" in processed

def test_pandoc_lua_filter_integration():
    # 2. Test Pandoc + Lua compilation
    raw_md = "Body text. `? inline note`\n\n```draftnote\nBlock note\n```"
    
    processed = draftdown.prepare_for_pandoc(raw_md)
    
    # We must run this test in the drafts directory so it can find div-to-env.lua
    scripts_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    drafts_dir = os.path.abspath(os.path.join(scripts_dir, "..", "projects", "Research Paper", "drafts"))
    lua_filter = os.path.join(drafts_dir, "templates", "div-to-env.lua")
    
    # Write to a temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
        f.write(processed)
        tmp_name = f.name
        
    try:
        # Run pandoc to convert to LaTeX
        cmd = ["pandoc", tmp_name, "--lua-filter", lua_filter, "-t", "latex"]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        latex_out = result.stdout
        
        # Verify the Lua filter intercepted the Span and Div
        assert "\\draftfootnote{inline note}" in latex_out, "Inline note failed to compile to \\draftfootnote"
        assert "\\begin{draftnote}" in latex_out, "Block note failed to compile to \\begin{draftnote}"
        assert "Block note" in latex_out
        
    finally:
        os.remove(tmp_name)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("one      two", 2),
        ("one\t\ttwo", 2),
        ("one\r\n\r\ntwo", 2),
        ("one\u00a0\u00a0two", 2),
        ("don't network’s", 2),
        ("state-of-the-art non‑linear co‐constituted", 3),
        ("TCP/IP subject/object", 2),
        ("one—two three–four", 4),
    ],
)
def test_word_tokens_handle_whitespace_and_compounds(text, expected):
    assert draftdown._wc(text) == expected


@pytest.mark.parametrize("closer", ["---", "..."])
def test_compute_breakdown_strips_leading_frontmatter(closer):
    text = (
        f"---\ntitle: Metadata Words\nauthor: Test Name\n{closer}\n"
        "Body words.\n"
    )
    assert draftdown.compute_breakdown(text)["body"] == 2


def test_frontmatter_scalar_containing_dashes_does_not_close_block():
    text = "---\ntitle: alpha---beta\nauthor: Test Name\n---\nBody words.\n"
    assert draftdown.compute_breakdown(text)["body"] == 2


def test_unterminated_frontmatter_is_not_silently_truncated():
    text = "---\ntitle: Metadata Words\nBody words.\n"
    assert draftdown.compute_breakdown(text)["body"] > 0


def test_frontmatter_stripping_preserves_body_line_number():
    text = "---\ntitle: Metadata Words\n---\nBody words.\n"
    stripped = draftdown.strip_frontmatter(text)
    assert stripped.splitlines().index("Body words.") == 3


@pytest.mark.parametrize("scalar_delimiter", ["---", "..."])
def test_frontmatter_block_scalar_delimiter_is_not_a_closer(scalar_delimiter):
    text = (
        "---\n"
        "description: |\n"
        f"  {scalar_delimiter}\n"
        "  Metadata Words\n"
        "author: Test Name\n"
        "---\n"
        "Body words.\n"
    )
    assert draftdown.compute_breakdown(text)["body"] == 2


def test_named_footnote_counts_reference_marker_zero_and_body_once():
    text = "Body words[^long-id].\n\n[^long-id]: Three note words.\n"
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 2
    assert breakdown["proper_footnotes"] == 3


def test_named_footnote_includes_indented_continuation_paragraphs():
    text = (
        "Body words[^n].\n\n"
        "[^n]: First note line.\n\n"
        "    Second note paragraph.\n"
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 2
    assert breakdown["proper_footnotes"] == 6


def test_inline_note_with_nested_brackets_does_not_leak_into_body():
    text = (
        "Body words.^[See [@doe2020, p. 10] and "
        "[linked text](url).] Final words."
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 4
    assert breakdown["inline_footnotes"] == 7


def test_inline_note_nested_in_named_footnote_is_excluded_from_primary_note():
    text = (
        "Body.[^n]\n\n"
        "[^n]: Proper words.^[Inline comment words.] End note.\n"
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 1
    assert breakdown["proper_footnotes"] == 4
    assert breakdown["inline_footnotes"] == 3


def test_reference_definition_syntax_inside_inline_note_stays_inline():
    text = (
        "Body.^[Comment starts\n"
        "[^x]: Literal inline words.\n"
        "ends.] Tail.\n"
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 2
    assert breakdown["proper_footnotes"] == 0
    assert breakdown["inline_footnotes"] == 6


def test_unbalanced_inline_note_does_not_swallow_later_paragraphs():
    text = "Body ^[unfinished note\n\nLater paragraph words."
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] >= 5
    assert breakdown["inline_footnotes"] == 0


def test_inline_note_treats_escaped_closing_bracket_as_content():
    text = r"Body ^[One escaped \] two.] End."
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 2
    assert breakdown["inline_footnotes"] == 3


def test_unbalanced_inline_note_stops_at_crlf_blank_paragraph():
    text = "Body ^[unfinished note\r\n \t\r\nLater words]. End."
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 6
    assert breakdown["inline_footnotes"] == 0


def test_reference_markers_inside_named_footnotes_count_zero():
    text = (
        "Body.[^a]\n\n"
        "[^a]: See other[^b].\n\n"
        "[^b]: Other words.\n"
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 1
    assert breakdown["proper_footnotes"] == 4


def test_one_space_paragraph_is_not_named_footnote_continuation():
    text = (
        "Body.[^n]\n\n"
        "[^n]: Note words.\n\n"
        " Ordinary body words.\n"
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 4
    assert breakdown["proper_footnotes"] == 2


def test_one_space_immediate_line_is_named_footnote_continuation():
    text = (
        "Body.[^n]\n\n"
        "[^n]: First words.\n"
        " continuation words.\n"
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 1
    assert breakdown["proper_footnotes"] == 4


def test_fence_info_suffix_is_recognized_and_generic_code_is_excluded():
    text = (
        "Body words.\n\n"
        "```python linenums=true\n"
        "Code `leak words` must disappear.\n"
        "```\n\n"
        "End words.\n"
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 4


def test_fenced_note_info_suffix_and_noncounting_markup_are_handled():
    text = (
        "Body words.\n\n"
        "```draftnote optional-attributes\n"
        "Visible note words plus `code words` <!-- comment words --> "
        "$math words$ ![alt](url) [link text](destination).\n"
        "```\n"
    )
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 2
    assert breakdown["draftnotes"] == 6


def test_count_words_derives_marker_free_totals_from_buckets():
    text = (
        "Body.[^n]\n\n"
        "[^n]: Proper note.\n\n"
        "^[Inline comment.] `? draft comment`"
    )
    breakdown = draftdown.compute_breakdown(text)
    filtered, unfiltered = draftdown.count_words(text)
    assert filtered == breakdown["body"] + breakdown["proper_footnotes"]
    assert unfiltered == sum(breakdown.values())


def test_section_totals_include_heading_words_and_reconcile():
    text = (
        "## Heading compound-word\n\n"
        "Body words.\n\n"
        "[^n]: Note words.\n"
    )
    root = draftdown.parse_markdown(text)
    breakdown = draftdown.compute_breakdown(text)
    assert root.total_word_count == (
        breakdown["body"] + breakdown["proper_footnotes"]
    )


def test_heading_count_annotation_does_not_enter_shared_total():
    text = "## Heading [10/20]\n\nBody word.\n"
    breakdown = draftdown.compute_breakdown(text)
    root = draftdown.parse_markdown(text)
    assert breakdown["body"] == 3
    assert root.total_word_count == 3


def test_heading_inside_fenced_code_does_not_create_toc_section():
    text = "Before.\n\n```text\n## Not a heading\n```\n\nAfter.\n"
    root = draftdown.parse_markdown(text)
    assert root.children == []
    assert root.total_word_count == draftdown.count_words(text)[0] == 2


def test_heading_inside_html_comment_does_not_create_toc_section():
    text = "Before.\n\n<!--\n## Not a heading\n-->\n\nAfter.\n"
    root = draftdown.parse_markdown(text)
    assert root.children == []
    assert root.total_word_count == draftdown.count_words(text)[0] == 2


def test_heading_inside_multiline_inline_note_does_not_create_toc_section():
    text = "Before.^[Comment starts\n## Not a heading\nends.] After.\n"
    root = draftdown.parse_markdown(text)
    assert root.children == []
    assert root.total_word_count == draftdown.count_words(text)[0] == 2


def test_hidden_inline_note_opener_does_not_suppress_real_toc_heading():
    text = "Before. <!-- ^[ hidden -->\n## Real heading\n\nBody.\n"
    root = draftdown.parse_markdown(text)
    assert [child.title for child in root.children] == ["Real heading"]


def test_inline_code_note_opener_does_not_suppress_real_toc_heading():
    text = "Before `^[literal` text.\n## Real heading\n\nBody.\n"
    root = draftdown.parse_markdown(text)
    assert [child.title for child in root.children] == ["Real heading"]


def test_heading_inside_multiline_code_span_does_not_create_toc_section():
    text = (
        "Before `code starts\n"
        "## Not a heading\n"
        "code ends`.\n\n"
        "## Real heading\n\n"
        "Body.\n"
    )
    root = draftdown.parse_markdown(text)
    assert [child.title for child in root.children] == ["Real heading"]
