from pathlib import Path
import re
import subprocess
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import generate_draft


FILTER = ROOT / "templates" / "abstract-page.lua"
MARKDOWN_TEMPLATE = ROOT / "templates" / "template_repaper.md"
LATEX_TEMPLATE = ROOT / "templates" / "template_repaper-draft1.tex"


def run_pandoc(*args):
    return subprocess.run(
        ["pandoc", *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )


def test_no_abstract_skips_missing_source(tmp_path):
    missing = tmp_path / "missing-abstract.md"

    assert generate_draft.get_abstract_pandoc_args(True, str(missing)) == ""


def test_default_abstract_requires_source(tmp_path):
    missing = tmp_path / "missing-abstract.md"

    with pytest.raises(OSError, match="missing-abstract.md"):
        generate_draft.get_abstract_pandoc_args(False, str(missing))


def test_default_abstract_returns_shared_pandoc_arguments(tmp_path):
    abstract = tmp_path / "abstract.md"
    abstract.write_text("Abstract body.\n", encoding="utf-8")

    args = generate_draft.get_abstract_pandoc_args(False, str(abstract))

    assert f'-M abstract-file="{abstract}"' in args
    assert '--lua-filter="templates/abstract-page.lua"' in args


def test_abstract_arguments_include_count_from_shared_counter(tmp_path):
    abstract = tmp_path / "abstract.md"
    abstract.write_text("One two three.\n", encoding="utf-8")

    args = generate_draft.get_abstract_pandoc_args(False, str(abstract))

    assert '-M abstract-word-count="3"' in args


def test_paper_count_uses_shared_counter_and_excludes_frontmatter():
    source = (
        "---\n"
        "title: Metadata Words\n"
        "author: Test Name\n"
        "---\n\n"
        "## Heading words\n\n"
        "Body compound-word.\n\n"
        "[^n]: Named footnote words.\n"
    )

    assert generate_draft.count_words(source) == 7
    assert (
        generate_draft.count_words(source)
        == generate_draft.draftdown.count_words(source)[0]
    )


def test_paper_count_delegates_to_shared_counter(monkeypatch):
    monkeypatch.setattr(
        generate_draft.draftdown,
        "count_words",
        lambda _content: (23, 99),
    )

    assert generate_draft.count_words("ignored content") == 23


def test_citation_syntax_remains_counted():
    assert generate_draft.count_words("Body [@doe2020, p. 10].") == 4


def test_abstract_arguments_omit_count_when_requested(tmp_path):
    abstract = tmp_path / "abstract.md"
    abstract.write_text("One two three.\n", encoding="utf-8")

    args = generate_draft.get_abstract_pandoc_args(
        False, str(abstract), no_wordcount=True
    )

    assert "abstract-file=" in args
    assert "abstract-word-count=" not in args


def test_cli_help_exposes_no_abstract_flag():
    result = subprocess.run(
        [sys.executable, str(ROOT / "generate_draft.py"), "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )

    assert "--no-abstract" in result.stdout


def test_approved_abstract_is_body_only_and_within_character_cap():
    text = (ROOT / "abstract.md").read_text(encoding="utf-8").strip()

    assert text
    assert not any(line.startswith("#") for line in text.splitlines())
    assert len(text) <= 3500


def test_markdown_template_places_abstract_before_body(tmp_path):
    paper = tmp_path / "paper.md"
    abstract = tmp_path / "abstract.md"
    paper.write_text("## Body\n\nPaper body.\n", encoding="utf-8")
    abstract.write_text("An *iterable* abstract.\n", encoding="utf-8")

    result = run_pandoc(
        paper,
        "-s",
        "-t", "markdown",
        "--template", MARKDOWN_TEMPLATE,
        "--metadata", f"abstract-file={abstract}",
        "--lua-filter", FILTER,
    )

    assert result.stdout.index("# Abstract") < result.stdout.index("## Body")
    assert "An *iterable* abstract." in result.stdout
    assert "\\newpage" in result.stdout


def test_markdown_template_omits_abstract_without_metadata(tmp_path):
    paper = tmp_path / "paper.md"
    paper.write_text("## Body\n\nPaper body.\n", encoding="utf-8")

    result = run_pandoc(
        paper,
        "-s",
        "-t", "markdown",
        "--template", MARKDOWN_TEMPLATE,
        "--lua-filter", FILTER,
    )

    assert "# Abstract" not in result.stdout
    assert "\\newpage" not in result.stdout
    assert "Paper body." in result.stdout


def test_markdown_abstract_is_unlisted_and_reports_word_count(tmp_path):
    paper = tmp_path / "paper.md"
    abstract = tmp_path / "abstract.md"
    paper.write_text("## Body\n\nPaper body.\n", encoding="utf-8")
    abstract.write_text("Abstract body.\n", encoding="utf-8")

    result = run_pandoc(
        paper,
        "-s",
        "-t", "markdown",
        "--template", MARKDOWN_TEMPLATE,
        "--metadata", f"abstract-file={abstract}",
        "--metadata", "abstract-word-count=2",
        "--lua-filter", FILTER,
    )

    assert "# Abstract {.unnumbered .unlisted}" in result.stdout
    assert "**Word count:** 2 words." in result.stdout


def test_docx_abstract_is_wrapped_in_page_breaks(tmp_path):
    paper = tmp_path / "paper.md"
    abstract = tmp_path / "abstract.md"
    output = tmp_path / "paper.docx"
    paper.write_text(
        "---\ntitle: Test Paper\nauthor: Test Author\n---\n\n## Body\n\nPaper body.\n",
        encoding="utf-8",
    )
    abstract.write_text("Abstract body.\n", encoding="utf-8")

    run_pandoc(
        paper,
        "-o", output,
        "--toc",
        "--metadata", f"abstract-file={abstract}",
        "--lua-filter", FILTER,
    )

    with zipfile.ZipFile(output) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    breaks = [
        match.start()
        for match in re.finditer(r'<w:br\s+w:type="page"\s*/>', xml)
    ]
    abstract_pos = xml.index("Abstract")
    body_pos = xml.index("Paper body")

    assert len(breaks) >= 2
    assert breaks[0] < abstract_pos < breaks[1] < body_pos


def test_docx_abstract_heading_uses_non_toc_style(tmp_path):
    paper = tmp_path / "paper.md"
    abstract = tmp_path / "abstract.md"
    output = tmp_path / "paper.docx"
    paper.write_text("## Body\n\nPaper body.\n", encoding="utf-8")
    abstract.write_text("Abstract body.\n", encoding="utf-8")

    run_pandoc(
        paper,
        "-o", output,
        "--toc",
        "--metadata", f"abstract-file={abstract}",
        "--lua-filter", FILTER,
    )

    with zipfile.ZipFile(output) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    heading = re.search(
        r'<w:p\b.*?<w:t[^>]*>Abstract</w:t>.*?</w:p>', xml, re.DOTALL
    )

    assert heading is not None
    assert re.search(
        r'<w:pStyle\s+w:val="AbstractTitle"\s*/>', heading.group(0)
    )
    assert not re.search(
        r'<w:pStyle\s+w:val="Heading1"\s*/>', heading.group(0)
    )


def test_latex_template_places_abstract_before_contents(tmp_path):
    paper = tmp_path / "paper.md"
    abstract = tmp_path / "abstract.md"
    paper.write_text(
        "---\ntitle: Test Paper\nauthor: Test Author\n---\n\n## Body\n\nPaper body.\n",
        encoding="utf-8",
    )
    abstract.write_text("Abstract body.\n", encoding="utf-8")

    result = run_pandoc(
        paper,
        "-s",
        "-t", "latex",
        "--template", LATEX_TEMPLATE,
        "--metadata", f"abstract-file={abstract}",
        "--lua-filter", FILTER,
        "-V", "created_date=01 Jan 2026",
        "-V", "last_edited=01 Jan 2026",
    )

    abstract_pos = result.stdout.index("Abstract body.")
    contents_pos = result.stdout.index("\\tableofcontents")
    body_pos = result.stdout.index("Paper body.")

    assert abstract_pos < contents_pos < body_pos
    assert "\\clearpage" in result.stdout[abstract_pos:contents_pos]


def test_latex_abstract_is_unlisted_and_uses_compact_spacing(tmp_path):
    paper = tmp_path / "paper.md"
    abstract = tmp_path / "abstract.md"
    paper.write_text(
        "---\ntitle: Test Paper\nauthor: Test Author\n---\n\n## Body\n\nPaper body.\n",
        encoding="utf-8",
    )
    abstract.write_text("Abstract body.\n", encoding="utf-8")

    result = run_pandoc(
        paper,
        "-s",
        "-t", "latex",
        "--template", LATEX_TEMPLATE,
        "--metadata", f"abstract-file={abstract}",
        "--lua-filter", FILTER,
        "-V", "created_date=01 Jan 2026",
        "-V", "last_edited=01 Jan 2026",
    )

    front_matter = result.stdout[:result.stdout.index("\\tableofcontents")]
    assert "\\begin{spacing}{1.15}" in front_matter
    assert "\\end{spacing}" in front_matter
    assert "\\addcontentsline{toc}{section}{Abstract}" not in front_matter


def test_latex_abstract_word_count_is_pushed_to_page_bottom(tmp_path):
    paper = tmp_path / "paper.md"
    abstract = tmp_path / "abstract.md"
    paper.write_text(
        "---\ntitle: Test Paper\nauthor: Test Author\n---\n\n"
        "## Body\n\nPaper body.\n",
        encoding="utf-8",
    )
    abstract.write_text("Abstract body.\n", encoding="utf-8")

    common_args = (
        paper,
        "-s", "-t", "latex",
        "--template", LATEX_TEMPLATE,
        "--metadata", f"abstract-file={abstract}",
        "--lua-filter", FILTER,
        "-V", "created_date=01 Jan 2026",
        "-V", "last_edited=01 Jan 2026",
    )
    with_count = run_pandoc(
        *common_args,
        "--metadata", "abstract-word-count=2",
    ).stdout
    without_count = run_pandoc(*common_args).stdout

    def real_abstract_section(latex):
        heading_pos = latex.rindex("\\section*{Abstract}")
        contents_pos = latex.index("\\tableofcontents", heading_pos)
        return latex[heading_pos:contents_pos]

    counted_section = real_abstract_section(with_count)
    prose_pos = counted_section.index("Abstract body.")
    fill_pos = counted_section.index("\\vfill")
    count_pos = counted_section.index("\\textbf{Word count:} 2 words.")
    clearpage_pos = counted_section.index("\\clearpage", count_pos)

    assert prose_pos < fill_pos < count_pos < clearpage_pos
    assert "\\vfill" not in real_abstract_section(without_count)
