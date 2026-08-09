# Abstract Word-Count Bottom Alignment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Anchor the enabled abstract word-count statement to the bottom of its LaTeX PDF page with stretchable vertical space.

**Architecture:** Keep abstract block construction in `templates/abstract-page.lua`. When that filter is producing LaTeX and has an abstract word count, insert a raw `\vfill` block immediately before the existing count paragraph; Pandoc's Markdown and DOCX block sequences remain unchanged.

**Tech Stack:** Python 3, pytest, Pandoc Lua filters, Pandoc LaTeX output, LaTeX `\vfill`

## Global Constraints

- Apply bottom alignment only to LaTeX/PDF output.
- Insert `\vfill` immediately before the enabled abstract word-count paragraph.
- Emit no filler when `--no-wordcount` suppresses that paragraph.
- Preserve the abstract's 1.15 line spacing, contents exclusion, counting rules, wording, and page margins.
- Preserve existing Markdown and DOCX presentation.
- Do not modify `abstract.md` or the paper body.

---

### Task 1: Anchor the LaTeX Abstract Count

**Files:**
- Modify: `tests/test_generate_draft_abstract.py`
- Modify: `templates/abstract-page.lua`

**Interfaces:**
- Consumes: Pandoc's global `FORMAT` string and `meta['abstract-word-count']` metadata in `Meta(meta)`.
- Produces: For LaTeX with a count, abstract blocks ordered as prose, raw `\vfill`, and the existing count paragraph; all other cases retain their current block order.

- [ ] **Step 1: Write the failing integration test**

Add this test after the existing LaTeX abstract tests in `tests/test_generate_draft_abstract.py`:

```python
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
```

This test catches a missing, misplaced, or unconditional filler. It exercises the real Pandoc filter and derives the expected block order independently.

- [ ] **Step 2: Run the focused test and verify RED**

Run:

```bash
uv run pytest -q tests/test_generate_draft_abstract.py::test_latex_abstract_word_count_is_pushed_to_page_bottom
```

Expected: FAIL because the counted abstract section does not yet contain `\vfill`.

- [ ] **Step 3: Add the minimal format-specific filler**

In `templates/abstract-page.lua`, insert the LaTeX raw block inside the existing `abstract_word_count ~= nil` branch and immediately before the count paragraph:

```lua
  local abstract_word_count = meta['abstract-word-count']
  if abstract_word_count ~= nil then
    if FORMAT == 'latex' then
      table.insert(blocks, pandoc.RawBlock('latex', '\\vfill'))
    end
    table.insert(
      blocks,
      pandoc.Para({
```

Do not change the existing count paragraph or the DOCX-specific page-break handling.

- [ ] **Step 4: Run the focused test and verify GREEN**

Run:

```bash
uv run pytest -q tests/test_generate_draft_abstract.py::test_latex_abstract_word_count_is_pushed_to_page_bottom
```

Expected: PASS.

- [ ] **Step 5: Run the complete automated verification**

Run:

```bash
uv run pytest -q
uv run python -m py_compile generate_draft.py
git -c core.whitespace=cr-at-eol diff --check -- templates/abstract-page.lua tests/test_generate_draft_abstract.py
```

Expected: all tests pass, Python compilation exits zero, and the whitespace check emits no output.

- [ ] **Step 6: Build and inspect the PDF**

Run:

```bash
uv run python generate_draft.py --format pdf --titlepage --no-history --no-lint
```

Select the newest generated custom PDF, render its abstract page, and extract
the following contents page with:

```bash
latest_abstract_pdf=$(ls -t repaper-*-custom.pdf | head -n 1)
test -n "$latest_abstract_pdf"
pdftoppm -f 2 -singlefile -png -r 150 "$latest_abstract_pdf" /tmp/abstract-bottom
pdftotext -f 3 -l 3 -layout "$latest_abstract_pdf" -
```

Inspect `/tmp/abstract-bottom.png`. Verify that the heading and prose remain at the top in 1.15 spacing, the word count sits at the bottom of the text area, and the page does not overflow. Confirm the following contents page still starts with §0 and has no Abstract entry.

- [ ] **Step 7: Commit the implementation**

Stage only the two implementation files and verify the staged diff before committing:

```bash
git add tests/test_generate_draft_abstract.py templates/abstract-page.lua
git diff --cached --check
git diff --cached --stat
git commit -m "fix: align abstract word count at page bottom"
```
