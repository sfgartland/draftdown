# Standalone Abstract Build Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Store the approved abstract in `abstract.md`, include it by default on a dedicated front-matter page in PDF, DOCX, and Markdown, and omit it consistently with `--no-abstract`.

**Architecture:** `generate_draft.py` passes an `abstract-file` metadata value to Pandoc unless `--no-abstract` is set. A Lua filter parses that Markdown into Pandoc's `abstract` metadata, adds an unnumbered heading, and wraps DOCX output in OpenXML page breaks; the LaTeX and Markdown templates place the same metadata in their format-specific front matter.

**Tech Stack:** Python 3, pytest, Pandoc 3.6+, Pandoc Lua filters, LaTeX, OpenXML/DOCX, Markdown.

## Global Constraints

- Work in the current checkout because `generate_draft.py` and `templates/template_repaper-draft1.tex` contain uncommitted title-page work that this feature extends.
- Preserve every pre-existing hunk in those two files; stage only abstract-feature hunks with `git add -p` and inspect the cached diff before committing.
- `abstract.md` contains body prose only; the build supplies the unnumbered heading.
- Abstract inclusion is the default for PDF, DOCX, and Markdown.
- `--no-abstract` disables inclusion for every format and does not require `abstract.md` to exist.
- `--clean` and `--final` retain the abstract unless `--no-abstract` is supplied.
- The reported body-and-footnotes word count continues to exclude `abstract.md`.
- A normal build fails before Pandoc when the abstract source is missing or unreadable.
- Non-final `--no-abstract` builds use the `-custom` suffix; `--final` keeps `-final` precedence.
- Follow red-green-refactor for every behavior change and read `superpowers:test-driven-development/references/writing-good-tests.md` before editing tests.

---

### Task 1: Abstract source and CLI contract

**Files:**
- Create: `abstract.md`
- Create: `tests/test_generate_draft_abstract.py`
- Modify: `generate_draft.py:12-20,354-430,474-484`

**Interfaces:**
- Produces: `get_abstract_pandoc_args(no_abstract: bool, abstract_file: str = ABSTRACT_FILE) -> str`
- Produces: CLI flag `--no-abstract` with default `False`
- Produces: constants `ABSTRACT_FILE`, `ABSTRACT_FILTER`, and `MARKDOWN_TEMPLATE`
- Consumes: the approved prose in the design spec and the existing suffix/profile logic

- [ ] **Step 1: Read the good-test rules before creating the test file**

Run:

```bash
sed -n '1,260p' /home/severingartland/.codex/plugins/cache/openai-curated-remote/superpowers/6.2.0/skills/test-driven-development/writing-good-tests.md
```

Expected: the complete test-design reference is read before any test is written.

- [ ] **Step 2: Write failing tests for the helper, CLI flag, and source file**

Create `tests/test_generate_draft_abstract.py` with:

```python
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import generate_draft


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

    assert text.startswith("The internet has become one of the central repositories")
    assert "# Abstract" not in text
    assert len(text) <= 3500
```

- [ ] **Step 3: Run the focused tests and verify RED**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py -q
```

Expected: collection or tests fail because `get_abstract_pandoc_args`, `--no-abstract`, and `abstract.md` do not yet exist.

- [ ] **Step 4: Create the approved abstract source**

Create `abstract.md` with exactly this single paragraph and no heading:

```markdown
The internet has become one of the central repositories of human memory: through it we archive our lives and access records first produced elsewhere. What is put there sediments as material inscription, and to remember through the internet is to reactivate what has thus sedimented. Like writing, it preserves past experience in signs that can be returned to and composed into meaningful wholes. The analogy reaches its limit in the interval between inscription and return: the mark still does nothing of itself, but the network that holds it can select, relocate, and recompose it before a consciousness encounters it again. This paper asks what becomes of the inscription's capacity to carry meaning once composition passes into the technical system itself; I call the material difference rendered determinate and operable by that organization a *cybernetic inscription*. Drawing on Derrida's iterability and Stiegler's account of technical memory, I analyse TCP/IP's protocol architecture and end-to-end division of labour through Simondon's recurrent causality, which explains the distributed network's material coherence. At the level of network operation, *distributed recursivity* names how prior circulation can become part of operations governing later availability and composition across the network, without any single locus containing the process as a whole. These operations also condition the field in which inscriptions appear and are reactivated. They institute *second-degree iterability*: the historically specific, standing possibility that already-iterable marks are selected and recomposed within the system before conscious uptake. That possibility need not be exercised. An unchanged PDF and a dynamically assembled page both belong to this field: the first remains unchanged as a stored file while the second is assembled anew at each access yet remains recognizable, and the network delivers both as addressable and composable. By composing the field before consciousness encounters it, the network alters the conditions of meaningful return and reorganizes the rememberable—the field available for human reactivation. Remembering remains the work of consciousness.
```

- [ ] **Step 5: Add the minimal Python contract**

Near the existing title-page constants in `generate_draft.py`, add:

```python
ABSTRACT_FILE = 'abstract.md'
ABSTRACT_FILTER = 'templates/abstract-page.lua'
MARKDOWN_TEMPLATE = 'templates/template_repaper.md'
```

Before `main()`, add:

```python
def get_abstract_pandoc_args(no_abstract, abstract_file=ABSTRACT_FILE):
    """Return shared Pandoc arguments for the standalone abstract."""
    if no_abstract:
        return ''
    try:
        with open(abstract_file, 'r', encoding='utf-8'):
            pass
    except OSError as exc:
        raise OSError(
            f'Cannot read {abstract_file}; restore it or use --no-abstract.'
        ) from exc
    return (
        f'-M abstract-file="{abstract_file}" '
        f'--lua-filter="{ABSTRACT_FILTER}" '
    )
```

Add the parser option:

```python
parser.add_argument(
    '--no-abstract', action='store_true',
    help='Omit abstract.md from PDF, DOCX, and Markdown output'
)
```

After the target-file existence check, add:

```python
try:
    abstract_pandoc_args = get_abstract_pandoc_args(args.no_abstract)
except OSError as exc:
    print(f'Error: {exc}')
    return
```

Update the suffix choice so `args.no_abstract` selects `-custom` after the existing `args.final` check and before `args.clean`.

- [ ] **Step 6: Run the focused tests and verify GREEN for Task 1**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py -q
```

Expected: all five Task 1 tests pass.

- [ ] **Step 7: Commit only Task 1 changes**

Run:

```bash
git add abstract.md tests/test_generate_draft_abstract.py
git add -p generate_draft.py
git diff --cached --check
git diff --cached -- generate_draft.py abstract.md tests/test_generate_draft_abstract.py
git commit -m "feat: add standalone abstract contract"
```

At the interactive staging prompt, include only the abstract constants/helper/flag/validation/suffix hunks. The cached diff must not contain the pre-existing title-page, supervisor, final-build, or word-count work.

---

### Task 2: Pandoc abstract loader and Markdown/DOCX page behavior

**Files:**
- Create: `templates/abstract-page.lua`
- Create: `templates/template_repaper.md`
- Modify: `tests/test_generate_draft_abstract.py`

**Interfaces:**
- Consumes: Pandoc metadata key `abstract-file`
- Produces: Pandoc `abstract` metadata containing an unnumbered level-one heading plus parsed Markdown blocks
- Produces: DOCX-only OpenXML page breaks immediately before and after the abstract blocks
- Produces: Markdown template ordering `abstract`, raw `\newpage`, `body`

- [ ] **Step 1: Add failing Pandoc integration tests**

Append to `tests/test_generate_draft_abstract.py`:

```python
import re
import zipfile

FILTER = ROOT / "templates" / "abstract-page.lua"
MARKDOWN_TEMPLATE = ROOT / "templates" / "template_repaper.md"


def run_pandoc(*args):
    return subprocess.run(
        ["pandoc", *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )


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
```

- [ ] **Step 2: Run the new tests and verify RED**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py -q
```

Expected: the Markdown/DOCX tests fail because the Lua filter and Markdown template do not exist.

- [ ] **Step 3: Implement the Lua filter**

Create `templates/abstract-page.lua`:

```lua
local function docx_page_break()
  return pandoc.RawBlock(
    'openxml',
    '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
  )
end

function Meta(meta)
  local abstract_file = meta['abstract-file']
  if abstract_file == nil then
    return meta
  end

  local path = pandoc.utils.stringify(abstract_file)
  local handle, open_error = io.open(path, 'r')
  if handle == nil then
    error('Unable to read abstract file ' .. path .. ': ' .. open_error)
  end

  local source = handle:read('*a')
  handle:close()

  local blocks = pandoc.read(source, 'markdown').blocks
  table.insert(
    blocks,
    1,
    pandoc.Header(
      1,
      pandoc.Inlines({pandoc.Str('Abstract')}),
      pandoc.Attr('', {'unnumbered'}, {})
    )
  )

  if FORMAT == 'docx' then
    table.insert(blocks, 1, docx_page_break())
    table.insert(blocks, docx_page_break())
  end

  meta.abstract = pandoc.MetaBlocks(blocks)
  meta['abstract-file'] = nil
  return meta
end
```

- [ ] **Step 4: Implement the Markdown writer template**

Create `templates/template_repaper.md`:

```markdown
$if(abstract)$
$abstract$

\newpage

$endif$
$body$
```

- [ ] **Step 5: Run the focused tests and verify GREEN for Task 2**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py -q
```

Expected: all Task 1 and Task 2 tests pass.

- [ ] **Step 6: Commit Task 2**

Run:

```bash
git add templates/abstract-page.lua templates/template_repaper.md tests/test_generate_draft_abstract.py
git diff --cached --check
git commit -m "feat: render abstract metadata across formats"
```

---

### Task 3: Wire all writers and place the PDF abstract page

**Files:**
- Modify: `generate_draft.py:474-640`
- Modify: `templates/template_repaper-draft1.tex:280-298`
- Modify: `tests/test_generate_draft_abstract.py`

**Interfaces:**
- Consumes: `abstract_pandoc_args` produced by Task 1
- Consumes: `abstract` metadata produced by `templates/abstract-page.lua`
- Produces: PDF ordering `title page -> abstract -> contents -> body`
- Produces: Markdown ordering `abstract -> raw page break -> body`
- Produces: DOCX ordering `title block -> page break -> abstract -> page break -> contents -> body`

- [ ] **Step 1: Add a failing LaTeX placement test**

Append to `tests/test_generate_draft_abstract.py`:

```python
LATEX_TEMPLATE = ROOT / "templates" / "template_repaper-draft1.tex"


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
```

- [ ] **Step 2: Run the placement test and verify RED**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py::test_latex_template_places_abstract_before_contents -q
```

Expected: FAIL because the current LaTeX template does not render `$abstract$`.

- [ ] **Step 3: Add PDF abstract placement**

In `templates/template_repaper-draft1.tex`, immediately after the `$endif$` that closes the official/custom title-page branches and before `\tableofcontents`, add:

```tex
$if(abstract)$
$abstract$
\clearpage
$endif$
```

- [ ] **Step 4: Wire the abstract arguments into all Pandoc commands**

In each Markdown, DOCX, and PDF `pandoc_cmd`, insert the same `abstract_pandoc_args` variable before `templates/div-to-env.lua`.

For the Markdown command, also add standalone/template selection:

```python
f'-s --template="{MARKDOWN_TEMPLATE}" '
f'{abstract_pandoc_args}'
```

For DOCX and PDF, add:

```python
f'{abstract_pandoc_args}'
```

Do not alter the existing citation, bibliography, reference-DOCX, title-page, or final-build arguments.

- [ ] **Step 5: Run the complete focused test file and verify GREEN**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py -q
```

Expected: all tests pass.

- [ ] **Step 6: Run syntax and diff checks**

Run:

```bash
uv run python -m py_compile generate_draft.py
git diff --check -- generate_draft.py templates/template_repaper-draft1.tex templates/abstract-page.lua templates/template_repaper.md tests/test_generate_draft_abstract.py abstract.md
```

Expected: Python compilation exits zero and `git diff --check` prints nothing.

- [ ] **Step 7: Commit only Task 3 feature hunks**

Run:

```bash
git add tests/test_generate_draft_abstract.py
git add -p generate_draft.py templates/template_repaper-draft1.tex
git diff --cached --check
git diff --cached -- generate_draft.py templates/template_repaper-draft1.tex tests/test_generate_draft_abstract.py
git commit -m "feat: include abstract in paper builds"
```

At the interactive staging prompt, exclude every pre-existing title-page/final-build/word-count hunk. If a hunk mixes old and new changes, split it with `s`; if it cannot be split safely, leave the overlapping files uncommitted and report that constraint instead of staging user work.

---

### Task 4: End-to-end format verification

**Files:**
- Verify: `repaper-*-custom.md`
- Verify: `repaper-*-custom.docx`
- Verify: `repaper-*-custom.pdf`
- Verify: `abstract.md`

**Interfaces:**
- Consumes: complete build pipeline from Tasks 1-3
- Produces: evidence that default and `--no-abstract` behavior work in all formats

- [ ] **Step 1: Build each format without the abstract and inspect absence**

Run the no-abstract builds first so the final artifacts left in the workspace are the desired default builds:

```bash
uv run python generate_draft.py --format md --no-history --no-lint --no-wordcount --no-abstract
uv run python generate_draft.py --format docx --no-history --no-lint --no-wordcount --no-abstract
uv run python generate_draft.py --format pdf --titlepage --no-history --no-lint --no-wordcount --no-abstract
```

Expected: all three exit zero, use the `-custom` suffix, and contain no `Abstract` heading or abstract opening sentence.

Inspect with:

```bash
rg -n '^# Abstract|central repositories of human memory' repaper-*-custom.md
unzip -p repaper-*-custom.docx word/document.xml | rg 'Abstract|central repositories of human memory'
pdftotext repaper-*-custom.pdf - | rg 'Abstract|central repositories of human memory'
```

Expected: all three searches return no matches.

- [ ] **Step 2: Build each format with the default abstract behavior**

Run:

```bash
uv run python generate_draft.py --format md --no-history --no-lint --no-wordcount
uv run python generate_draft.py --format docx --no-history --no-lint --no-wordcount
uv run python generate_draft.py --format pdf --titlepage --no-history --no-lint --no-wordcount
```

Expected: all three exit zero and leave default artifacts containing the abstract.

- [ ] **Step 3: Verify Markdown ordering**

Run:

```bash
rg -n '^# Abstract|^## §0 Introduction|central repositories of human memory' repaper-*-custom.md
```

Expected: `# Abstract`, the abstract opening, and `## §0 Introduction` occur in that order, with a raw `\newpage` between abstract and introduction.

- [ ] **Step 4: Verify DOCX page order and breaks**

Run:

```bash
unzip -p repaper-*-custom.docx word/document.xml | rg -o 'Abstract|central repositories of human memory|§0 Introduction|<w:br w:type="page"/>'
```

Expected: a page break precedes `Abstract`, a second follows the abstract text, and §0 follows later in the document after the contents field.

- [ ] **Step 5: Verify PDF page order visually and textually**

Run:

```bash
pdfinfo repaper-*-custom.pdf
pdftotext -f 2 -l 2 -layout repaper-*-custom.pdf -
pdftotext -f 3 -l 3 -layout repaper-*-custom.pdf -
```

Expected: page 2 contains the `Abstract` heading and approved prose; page 3 begins the table of contents.

- [ ] **Step 6: Run final automated verification**

Run:

```bash
uv run pytest tests/test_generate_draft_abstract.py -q
uv run python -m py_compile generate_draft.py
git diff --check
git status --short
```

Expected: all tests pass, Python compiles, diff check is clean, and status shows only intentional feature changes plus the user's pre-existing unrelated changes.
