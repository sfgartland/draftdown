# Abstract Presentation Refinements Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the abstract from generated contents lists, give only the PDF abstract 1.15 line spacing, and show an abstract word-count statement governed by the paper's existing `--no-wordcount` flag.

**Architecture:** `generate_draft.py` will count `abstract.md` with the existing `count_words()` function and pass the result as Pandoc metadata. The existing Lua filter will mark the heading unlisted and append the count, while the LaTeX template will scope a `spacing` environment to `$abstract$` only.

**Tech Stack:** Python 3, pytest, Pandoc 3.6+, Pandoc Lua filters, LaTeX `setspace`, PDF text/image inspection.

## Global Constraints

- Preserve the existing prose in `abstract.md` unchanged.
- Preserve all unrelated uncommitted title-page and final-build changes in `generate_draft.py` and `templates/template_repaper-draft1.tex`.
- Use `count_words()` for both the paper and abstract counts.
- `--no-wordcount` suppresses both word-count statements.
- `--no-abstract` continues to skip reading and rendering the abstract.
- Apply 1.15 spacing only to the PDF abstract; do not change DOCX, Markdown, or paper-body spacing.
- Keep the visible `Abstract` heading while excluding it from generated tables of contents.

---

### Task 1: Count, classify, and space the abstract

**Files:**
- Modify: `tests/test_generate_draft_abstract.py`
- Modify: `generate_draft.py:357-371,403-427,458-462`
- Modify: `templates/abstract-page.lua:23-45`
- Modify: `templates/template_repaper-draft1.tex:285-288`

**Interfaces:**
- Consumes: `count_words(content: str) -> int`
- Produces: `get_abstract_pandoc_args(no_abstract: bool, abstract_file: str = ABSTRACT_FILE, no_wordcount: bool = False) -> str`
- Produces: Pandoc metadata keys `abstract-file` and optional `abstract-word-count`
- Produces: an `Abstract` heading with classes `unnumbered` and `unlisted`

- [ ] **Step 1: Read the good-test rules**

Run:

```bash
sed -n '1,260p' /home/severingartland/.codex/plugins/cache/openai-curated-remote/superpowers/6.2.0/skills/test-driven-development/writing-good-tests.md
```

Expected: the complete test-design reference is read before changing tests.

- [ ] **Step 2: Add focused failing tests**

Append tests that exercise real Python and Pandoc behavior:

```python
def test_abstract_arguments_include_count_from_shared_counter(tmp_path):
    abstract = tmp_path / "abstract.md"
    source = "One two three.\n"
    abstract.write_text(source, encoding="utf-8")

    args = generate_draft.get_abstract_pandoc_args(False, str(abstract))

    expected = generate_draft.count_words(source)
    assert f'-M abstract-word-count="{expected:,}"' in args


def test_abstract_arguments_omit_count_when_requested(tmp_path):
    abstract = tmp_path / "abstract.md"
    abstract.write_text("One two three.\n", encoding="utf-8")

    args = generate_draft.get_abstract_pandoc_args(
        False, str(abstract), no_wordcount=True
    )

    assert "abstract-file=" in args
    assert "abstract-word-count=" not in args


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
```

- [ ] **Step 3: Run the new tests and verify RED**

Run:

```bash
uv run pytest \
  tests/test_generate_draft_abstract.py::test_abstract_arguments_include_count_from_shared_counter \
  tests/test_generate_draft_abstract.py::test_abstract_arguments_omit_count_when_requested \
  tests/test_generate_draft_abstract.py::test_markdown_abstract_is_unlisted_and_reports_word_count \
  tests/test_generate_draft_abstract.py::test_latex_abstract_is_unlisted_and_uses_compact_spacing \
  -q
```

Expected: all four tests fail because the count metadata, unlisted class, and scoped 1.15 spacing do not exist yet.

- [ ] **Step 4: Extend the Python abstract metadata contract**

Keep the existing positional `abstract_file` parameter compatible and add the flag after it:

```python
def get_abstract_pandoc_args(
    no_abstract, abstract_file=ABSTRACT_FILE, no_wordcount=False
):
    """Return shared Pandoc arguments for the standalone abstract."""
    if no_abstract:
        return ''
    try:
        with open(abstract_file, 'r', encoding='utf-8') as f:
            abstract_source = f.read()
    except OSError as exc:
        raise OSError(
            f'Cannot read {abstract_file}; restore it or use --no-abstract.'
        ) from exc

    word_count_arg = ''
    if not no_wordcount:
        abstract_words = count_words(abstract_source)
        word_count_arg = f'-M abstract-word-count="{abstract_words:,}" '

    return (
        f'-M abstract-file="{abstract_file}" '
        f'{word_count_arg}'
        f'--lua-filter="{ABSTRACT_FILTER}" '
    )
```

Call it from `main()` with:

```python
abstract_pandoc_args = get_abstract_pandoc_args(
    args.no_abstract, no_wordcount=args.no_wordcount
)
```

Update the existing flag help to:

```python
help='Omit the paper and abstract word-count statements'
```

- [ ] **Step 5: Update the Lua blocks**

Give the heading both classes:

```lua
pandoc.Attr('', {'unnumbered', 'unlisted'}, {})
```

Before the DOCX page-break branch, append the optional count and clear its
transport metadata:

```lua
local abstract_word_count = meta['abstract-word-count']
if abstract_word_count ~= nil then
  table.insert(
    blocks,
    pandoc.Para({
      pandoc.Strong({
        pandoc.Str('Word'),
        pandoc.Space(),
        pandoc.Str('count:')
      }),
      pandoc.Space(),
      pandoc.Str(pandoc.utils.stringify(abstract_word_count)),
      pandoc.Space(),
      pandoc.Str('words.')
    })
  )
end
meta['abstract-word-count'] = nil
```

- [ ] **Step 6: Scope PDF abstract spacing**

Wrap only the abstract metadata in the existing LaTeX conditional:

```tex
$if(abstract)$
\begin{spacing}{1.15}
$abstract$
\end{spacing}
\clearpage
$endif$
```

Retain the LaTeX template's existing CRLF line-ending convention after the
edit.

- [ ] **Step 7: Run the focused suite and compilation**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py -q
uv run python -m py_compile generate_draft.py
```

Expected: all abstract tests pass and compilation exits zero.

- [ ] **Step 8: Audit and commit only in-scope changes**

Stage the test, Lua filter, and only the abstract/word-count hunks from the
overlapping Python and LaTeX files. Exclude title-page and final-build hunks.

```bash
git add tests/test_generate_draft_abstract.py templates/abstract-page.lua
git add -p generate_draft.py templates/template_repaper-draft1.tex
git -c core.whitespace=cr-at-eol diff --cached --check
git diff --cached
git commit -m "feat: refine abstract presentation"
```

Expected: the commit contains the paper `--no-wordcount` contract needed by
the abstract, abstract count metadata/rendering, the unlisted class, PDF
spacing, and tests—but no title-page/final-build changes.

---

### Task 2: End-to-end PDF verification

**Files:**
- Verify: `repaper-*-custom.pdf`
- Verify: `repaper-*-custom.md`

**Interfaces:**
- Consumes: the completed abstract metadata/filter/template path
- Produces: evidence for PDF layout, TOC exclusion, and flag behavior

- [ ] **Step 1: Build the default PDF**

Run:

```bash
uv run python generate_draft.py --format pdf --titlepage --no-history --no-lint
```

Expected: exit zero and a PDF whose second page is the abstract.

- [ ] **Step 2: Inspect abstract and contents pages**

Run:

```bash
pdfinfo repaper-*-custom.pdf
pdftotext -f 2 -l 3 -layout repaper-*-custom.pdf -
pdftoppm -f 2 -l 2 -singlefile -png -r 120 repaper-*-custom.pdf /tmp/repaper-abstract
```

Expected: page 2 contains the abstract and its word count, page 3 begins
`Contents` without an `Abstract` entry, and the rendered abstract uses visibly
tighter spacing than the 1.5-spaced paper body.

- [ ] **Step 3: Verify `--no-wordcount` in Markdown**

Run:

```bash
uv run python generate_draft.py --format md --no-history --no-lint --no-wordcount
rg -n "Word count:" repaper-*-custom.md
```

Expected: the build exits zero and the search returns no matches, proving the
flag suppresses both abstract and paper statements.

- [ ] **Step 4: Run final automated verification**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py -q
uv run python -m py_compile generate_draft.py
git -c core.whitespace=cr-at-eol diff --check
git status --short
```

Expected: all focused tests pass, Python compiles, no new whitespace errors
appear, and unrelated user changes remain unstaged.
