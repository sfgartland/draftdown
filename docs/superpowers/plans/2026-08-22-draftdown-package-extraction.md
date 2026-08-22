# DraftDown Package Extraction (P1 + P2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the single 990-line `scripts/draftdown.py` into an installable
`draftdown` package with a `Document` API and a configurable counting policy,
without changing any observable behaviour.

**Architecture:** A conservative split along five existing responsibility seams
(`dialect` / `transform` / `counting` / `spans` / `document`), with
`__init__.py` re-exporting the entire current public surface so every existing
consumer keeps working untouched. Two private symbols Palimpsest depends on are
promoted to public names. A `CountPolicy` value object is then layered strictly
_above_ span classification, so configurability never reaches attribution
semantics.

**Tech Stack:** Python ≥3.10, stdlib only (`re`, `dataclasses`, `typing`),
pytest, hypothesis (already used by the existing suite).

**Spec:** `docs/superpowers/specs/2026-08-22-draftdown-package-design.md`

## Global Constraints

- **Zero third-party runtime dependencies.** `re`, `dataclasses`, `typing` only.
  Adding any dependency is a plan failure.
- **Python floor is `>=3.10`.** Do _not_ inherit `scripts/pyproject.toml`'s
  `requires-python = ">=3.14"`.
- **No behaviour changes in P1.** Functions move; their bodies do not change.
  The only permitted edits during extraction are import statements.
- **`scripts/tests/test_draftdown_pipeline.py` and `test_wordcount_toc.py` must
  pass unmodified** at the end of every task. They import flat
  (`import draftdown`; `draftdown.prepare_for_pandoc(...)`), so a correct
  `__init__.py` re-export requires zero test edits. If you find yourself editing
  these tests, the re-export is wrong — fix the package, not the test.
- **Two bucket vocabularies stay distinct.** `COUNT_BUCKETS` (plural:
  `body`, `proper_footnotes`, `inline_footnotes`, `draftnotes`, `keepnotes`) and
  `SPAN_BUCKETS` (singular: `body`, `proper_footnote`, `draftnote`, `keepnote`,
  `apparatus`). Never rename or merge them — the singular names are load-bearing
  for Palimpsest's `PROSE_BUCKETS`.
- **Module dependency order is a DAG, enforced by import direction:**
  `dialect` → `transform` → `counting`; `dialect` → `spans`; all → `document`.
  No module may import `document`. A cycle is a plan failure.
- **Commit after every task.** Never bundle two tasks into one commit.

---

## File Structure

New package at `scripts/draftdown/` (replacing `scripts/draftdown.py`):

| File | Responsibility |
|---|---|
| `draftdown/__init__.py` | Public API. Re-exports everything. Declares `SEMANTIC_VERSION`. |
| `draftdown/dialect.py` | Every `RE_*` syntax constant + `WORD_RE` + sentinels. No logic. |
| `draftdown/transform.py` | `strip_frontmatter`, `transform_criticmarkup`, `prepare_for_pandoc`, `strip_inline_footnotes`, `_extract_inline_notes` |
| `draftdown/counting.py` | `compute_breakdown`, `count_words`, `CountPolicy`, `COUNT_BUCKETS`, fence/footnote extraction helpers |
| `draftdown/spans.py` | `ProseSpan`, `classify_prose_spans`, `fenced_regions`, `SPAN_BUCKETS`, all masking helpers |
| `draftdown/document.py` | `Section`, `parse_markdown`, `Document`, `parse` |
| `draftdown/pyproject.toml` | Package metadata + README, staged in-vault until repo extraction (later phase) |

Line-number source map from the current `scripts/draftdown.py` (990 lines):

- `dialect.py` ← 21–64, 172, 181–186, 743–752
- `transform.py` ← 71–170
- `counting.py` ← 175–435 (minus what moves to dialect)
- `spans.py` ← 438–925
- `document.py` ← 928–990

---

## Task 1: Package scaffold with full re-export

**Files:**
- Create: `scripts/draftdown/__init__.py`
- Create: `scripts/draftdown/_legacy.py` (temporary — the verbatim old module)
- Delete: `scripts/draftdown.py` (moved, see Step 3)
- Test: `scripts/tests/test_draftdown_package.py`

**Interfaces:**
- Consumes: nothing.
- Produces: importable package `draftdown` exposing every name the flat module
  exposed, plus `draftdown.SEMANTIC_VERSION: str`.

This task proves the package boundary works before any code is actually split.
`_legacy.py` is the untouched old file; `__init__.py` re-exports from it. Tasks
2–6 then drain `_legacy.py` one module at a time, and Task 7 deletes it.

- [ ] **Step 1: Write the failing test**

Create `scripts/tests/test_draftdown_package.py`:

```python
"""Guards the package boundary: the flat public surface must survive the split."""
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py -v`
Expected: FAIL — `AttributeError: module 'draftdown' has no attribute 'SEMANTIC_VERSION'`

- [ ] **Step 3: Create the package around the untouched module**

```bash
cd /home/severingartland/_Zettlekasten/scripts
mkdir -p draftdown
git mv draftdown.py draftdown/_legacy.py
```

Create `scripts/draftdown/__init__.py`:

```python
"""DraftDown: a Markdown dialect for academic revision.

Markdown that distinguishes an author's submitted prose from the apparatus
around it -- editorial notes, revision marks, comments -- so word counts,
linting and rendering can each treat the two differently.
"""

# SEMANTIC_VERSION is a stability promise to downstream analysis tools
# (notably Palimpsest, which folds it into its attribution cache key).
# Bump it ONLY when classify_prose_spans can produce different output for
# the same input. Docstring fixes, refactors and new APIs do not bump it.
SEMANTIC_VERSION = "1"

from draftdown._legacy import *  # noqa: F401,F403
# Private names `import *` skips, but which consumers and tests reach for.
# `_wc` is used by tests/test_draftdown_pipeline.py; the other two by
# Palimpsest's tokenizer.
from draftdown._legacy import (  # noqa: F401
    _WORD_RE,
    _fenced_regions,
    _wc,
)
```

Note: `_legacy.py` has no `__all__`, so `import *` skips underscore names —
hence the explicit second import. The externally-reached private surface is
exactly three names (`_wc`, `_WORD_RE`, `_fenced_regions`), verified with
`grep -rhoE "draftdown\._[A-Za-z_]+" --include="*.py" scripts/ projects/`.
Omitting `_wc` fails eight parametrised cases in
`test_word_tokens_handle_whitespace_and_compounds`.

- [ ] **Step 4: Run the new test and the full existing suite**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py tests/test_draftdown_pipeline.py tests/test_wordcount_toc.py -v`
Expected: ALL PASS. The pipeline and wordcount tests must pass **with no edits**.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_package.py
git commit -m "refactor(draftdown): wrap flat module in a package with full re-export"
```

---

## Task 2: Extract `dialect.py`

**Files:**
- Create: `scripts/draftdown/dialect.py`
- Modify: `scripts/draftdown/_legacy.py` (delete moved constants, import them back)
- Modify: `scripts/draftdown/__init__.py`
- Test: `scripts/tests/test_draftdown_package.py`

**Interfaces:**
- Consumes: nothing.
- Produces: `draftdown.dialect` exposing every `RE_*` constant, plus
  `WORD_RE: re.Pattern` (public promotion of `_WORD_RE`) and the sentinel
  characters `NOTE_MARK`, `HIDE_OPEN`, `HIDE_CLOSE`.

- [ ] **Step 1: Write the failing test**

Append to `scripts/tests/test_draftdown_package.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py -v -k dialect`
Expected: FAIL — `ImportError: cannot import name 'dialect'`

- [ ] **Step 3: Create `dialect.py`**

Move these _verbatim_ from `_legacy.py` into `scripts/draftdown/dialect.py`,
prefixed with `import re`:

- lines 21–39: `RE_CRITIC_ADD`, `RE_CRITIC_DEL`, `RE_CRITIC_SUB`, `RE_CRITIC_HL`,
  `RE_CRITIC_COM`, `RE_FENCED_BLOCK`, `RE_FENCED_DRAFTNOTE`, `RE_FENCED_KEEPNOTE`,
  `RE_DIV_DRAFTNOTE`, `RE_DIV_KEEPNOTE`, `RE_INLINE_DRAFTNOTE`,
  `RE_INLINE_FOOTNOTE`, `RE_REF_FOOTNOTE_DEF`
- lines 44–64: `_INLINE_NOTE_BODY`, `_INLINE_NOTE_RE`, `_INLINE_NOTE_CAP`,
  `RE_HEADING`, `_HEADING_COUNT_RE`, `_BLANK_PARAGRAPH_RE`,
  `_REFERENCE_MARKER_RE`, `_REF_FOOTNOTE_START_RE`,
  `_FOOTNOTE_IMMEDIATE_CONTINUATION_RE`, `_FOOTNOTE_BLOCK_CONTINUATION_RE`
- lines 181–186: `_NOTE_MARK`, `_HIDE_OPEN`, `_HIDE_CLOSE`, `_FENCE_OPEN_RE`,
  `_FENCE_CLOSE_RE`
- lines 743–752: `_HTML_COMMENT_RE`, `_DISPLAY_MATH_RE`, `_INLINE_MATH_RE`,
  `_LINK_DESTINATION_RE`, `_IMAGE_RE`, `_REFERENCE_MARKER_SPAN_RE`,
  `_HEADING_COUNT_ANNOTATION_RE`

Then add the public promotions at the end of `dialect.py`:

```python
# Public promotion of the word tokenizer. Downstream analysis tools embed
# WORD_RE.pattern in their own regexes, so this is API, not an internal.
WORD_RE = re.compile(r"\w+(?:['’/\-‐‑]\w+)*")

# Sentinels used to mask regions without changing source offsets.
# Unicode Private Use Area characters. Copy these escape sequences
# verbatim -- the rendered glyphs are invisible and mangle on paste.
NOTE_MARK = '\uE000'
HIDE_OPEN = '\uE001'
HIDE_CLOSE = '\uE002'

# 1.x compatibility aliases.
_WORD_RE = WORD_RE
_NOTE_MARK = NOTE_MARK
_HIDE_OPEN = HIDE_OPEN
_HIDE_CLOSE = HIDE_CLOSE
```

Delete lines 21–64, 172, 181–186 and 743–752 from `_legacy.py` and replace them
with a single import near the top:

```python
from draftdown.dialect import *  # noqa: F401,F403
from draftdown.dialect import (  # noqa: F401
    _BLANK_PARAGRAPH_RE, _FENCE_CLOSE_RE, _FENCE_OPEN_RE,
    _FOOTNOTE_BLOCK_CONTINUATION_RE, _FOOTNOTE_IMMEDIATE_CONTINUATION_RE,
    _HEADING_COUNT_ANNOTATION_RE, _HEADING_COUNT_RE, _HIDE_CLOSE, _HIDE_OPEN,
    _HTML_COMMENT_RE, _IMAGE_RE, _INLINE_MATH_RE, _INLINE_NOTE_BODY,
    _INLINE_NOTE_CAP, _INLINE_NOTE_RE, _LINK_DESTINATION_RE, _NOTE_MARK,
    _REF_FOOTNOTE_START_RE, _REFERENCE_MARKER_RE, _REFERENCE_MARKER_SPAN_RE,
    _DISPLAY_MATH_RE, _WORD_RE,
)
```

In `__init__.py`, add below the existing imports:

```python
from draftdown import dialect  # noqa: F401
from draftdown.dialect import WORD_RE  # noqa: F401
```

- [ ] **Step 4: Run the full suite**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py tests/test_draftdown_pipeline.py tests/test_wordcount_toc.py -v`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_package.py
git commit -m "refactor(draftdown): extract dialect.py; promote WORD_RE to public API"
```

---

## Task 3: Extract `transform.py`

**Files:**
- Create: `scripts/draftdown/transform.py`
- Modify: `scripts/draftdown/_legacy.py`
- Test: `scripts/tests/test_draftdown_package.py`

**Interfaces:**
- Consumes: `draftdown.dialect` (all `RE_*`).
- Produces: `strip_frontmatter(text) -> str`,
  `transform_criticmarkup(content, mode='render') -> str`,
  `prepare_for_pandoc(content) -> str`,
  `strip_inline_footnotes(content) -> str`,
  `_extract_inline_notes(text) -> Tuple[str, List[str]]`.

- [ ] **Step 1: Write the failing test**

Append to `scripts/tests/test_draftdown_package.py`:

```python
def test_transform_module_owns_the_rewrites():
    from draftdown import transform
    assert transform.transform_criticmarkup("{++a++}", mode="strip") == "a"
    assert transform.transform_criticmarkup("{--a--}", mode="strip") == ""
    assert "criticIns" in transform.transform_criticmarkup("{++a++}")
    # Frontmatter is blanked, not deleted, so body line numbers survive
    # (see test_frontmatter_stripping_preserves_body_line_number).
    stripped = transform.strip_frontmatter("---\nk: v\n---\nbody")
    assert stripped.strip() == "body"
    assert stripped.count("\n") == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py -v -k transform`
Expected: FAIL — `ImportError: cannot import name 'transform'`

- [ ] **Step 3: Move the functions**

Move `_legacy.py` lines 71–170 verbatim into `scripts/draftdown/transform.py`,
headed by:

```python
import re
from typing import List, Tuple

from draftdown.dialect import (
    RE_CRITIC_ADD, RE_CRITIC_COM, RE_CRITIC_DEL, RE_CRITIC_HL, RE_CRITIC_SUB,
    RE_FENCED_DRAFTNOTE, RE_FENCED_KEEPNOTE, RE_INLINE_DRAFTNOTE,
    _BLANK_PARAGRAPH_RE,
)
```

Replace those lines in `_legacy.py` with:

```python
from draftdown.transform import (  # noqa: F401
    _extract_inline_notes, prepare_for_pandoc, strip_frontmatter,
    strip_inline_footnotes, transform_criticmarkup,
)
```

Add to `__init__.py`:

```python
from draftdown import transform  # noqa: F401
```

- [ ] **Step 4: Run the full suite**

Run: `cd scripts && python -m pytest tests/ -v -k "draftdown or wordcount"`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_package.py
git commit -m "refactor(draftdown): extract transform.py"
```

---

## Task 4: Extract `counting.py`

**Files:**
- Create: `scripts/draftdown/counting.py`
- Modify: `scripts/draftdown/_legacy.py`
- Test: `scripts/tests/test_draftdown_package.py`

**Interfaces:**
- Consumes: `draftdown.dialect`, `draftdown.transform._extract_inline_notes`.
- Produces: `compute_breakdown(text) -> Dict[str, int]`,
  `count_words(text) -> Tuple[int, int]`, and the private helpers `_wc`,
  `_bucket_wc`, `_extract_fences`, `_strip_noncounting`,
  `_strip_reference_markers`, `_clean_fenced_note_body`,
  `_extract_reference_footnotes`.

- [ ] **Step 1: Write the failing test**

Append to `scripts/tests/test_draftdown_package.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py -v -k counting`
Expected: FAIL — `ImportError: cannot import name 'counting'`

- [ ] **Step 3: Move the functions**

Move `_legacy.py` lines 175–435 (excluding line 172 `_WORD_RE` and lines
181–186, already in `dialect`) verbatim into `scripts/draftdown/counting.py`,
headed by:

```python
import re
from typing import Dict, List, Tuple

from draftdown.dialect import (
    RE_DIV_DRAFTNOTE, RE_DIV_KEEPNOTE, WORD_RE,
    _FENCE_CLOSE_RE, _FENCE_OPEN_RE,
    _FOOTNOTE_BLOCK_CONTINUATION_RE, _FOOTNOTE_IMMEDIATE_CONTINUATION_RE,
    _HEADING_COUNT_RE, _HIDE_CLOSE, _HIDE_OPEN, _INLINE_NOTE_CAP,
    _INLINE_NOTE_RE,
    _NOTE_MARK, _REF_FOOTNOTE_START_RE, _REFERENCE_MARKER_RE,
)
from draftdown.transform import _extract_inline_notes, strip_frontmatter
```

Inside the moved body, rename the single use of `_WORD_RE` in `_wc` to
`WORD_RE`. That is the only permitted body edit in this task.

Replace those lines in `_legacy.py` with:

```python
from draftdown.counting import (  # noqa: F401
    _bucket_wc, _clean_fenced_note_body, _extract_fences,
    _extract_reference_footnotes, _strip_noncounting,
    _strip_reference_markers, _wc, compute_breakdown, count_words,
)
```

Add to `__init__.py`:

```python
from draftdown import counting  # noqa: F401
```

- [ ] **Step 4: Run the full suite**

Run: `cd scripts && python -m pytest tests/ -v -k "draftdown or wordcount"`
Expected: ALL PASS — including the hypothesis property test
`test_word_tokens_handle_whitespace_and_compounds`.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_package.py
git commit -m "refactor(draftdown): extract counting.py"
```

---

## Task 5: Extract `spans.py`

**Files:**
- Create: `scripts/draftdown/spans.py`
- Modify: `scripts/draftdown/_legacy.py`
- Modify: `scripts/draftdown/__init__.py`
- Test: `scripts/tests/test_draftdown_package.py`

**Interfaces:**
- Consumes: `draftdown.dialect`.
- Produces: `ProseSpan` (frozen dataclass: `start: int`, `end: int`,
  `bucket: str`), `classify_prose_spans(text) -> Tuple[ProseSpan, ...]`,
  `fenced_regions(text) -> List[Tuple[int, int, int, int, str]]` (public
  promotion of `_fenced_regions`), and
  `SPAN_BUCKETS: frozenset[str]`.

This is the task Palimpsest's correctness depends on. `classify_prose_spans` must
be byte-for-byte identical in behaviour.

- [ ] **Step 1: Write the failing test**

Append to `scripts/tests/test_draftdown_package.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py -v -k spans`
Expected: FAIL — `ImportError: cannot import name 'spans'`

- [ ] **Step 3: Move the functions**

Move `_legacy.py` lines 438–925 verbatim into `scripts/draftdown/spans.py`
(that is: `_mask_range` through `classify_prose_spans`, including the
`ProseSpan` dataclass at 587), headed by:

```python
import re
from dataclasses import dataclass
from typing import List, Tuple

from draftdown.dialect import (
    RE_DIV_DRAFTNOTE, RE_DIV_KEEPNOTE, RE_HEADING,
    _BLANK_PARAGRAPH_RE, _DISPLAY_MATH_RE, _FENCE_CLOSE_RE, _FENCE_OPEN_RE,
    _FOOTNOTE_BLOCK_CONTINUATION_RE, _FOOTNOTE_IMMEDIATE_CONTINUATION_RE,
    _HEADING_COUNT_ANNOTATION_RE, _HTML_COMMENT_RE, _IMAGE_RE,
    _INLINE_MATH_RE, _INLINE_NOTE_CAP, _INLINE_NOTE_RE,
    _LINK_DESTINATION_RE, _REF_FOOTNOTE_START_RE, _REFERENCE_MARKER_SPAN_RE,
)

# The classification vocabulary. Singular by history, and load-bearing:
# Palimpsest selects prose with frozenset(("body", "proper_footnote")).
# Distinct from counting.COUNT_BUCKETS, which is plural. Do not merge.
SPAN_BUCKETS: frozenset[str] = frozenset(
    ("body", "proper_footnote", "draftnote", "keepnote", "apparatus")
)
```

Add the public promotion at the end of `spans.py`:

```python
# Public promotion: Palimpsest's tokenizer walks fenced regions directly.
fenced_regions = _fenced_regions
```

Replace those lines in `_legacy.py` with:

```python
from draftdown.spans import (  # noqa: F401
    ProseSpan, SPAN_BUCKETS, _assign_bucket, _code_span_regions,
    _fenced_regions, _inline_code_regions, _inline_footnote_regions,
    _mask_code_and_html, _mask_fenced_regions, _mask_inline_notes,
    _mask_range, _mask_regex_regions, _mask_toc_hidden_regions,
    _masked_for_regions, _matching_code_span_end, _reference_footnote_regions,
    classify_prose_spans, fenced_regions,
)
```

Add to `__init__.py`:

```python
from draftdown import spans  # noqa: F401
from draftdown.spans import SPAN_BUCKETS, fenced_regions  # noqa: F401
```

- [ ] **Step 4: Run the full suite plus Palimpsest's tokenizer tests**

Run: `cd scripts && python -m pytest tests/ -v -k "draftdown or wordcount"`
Expected: ALL PASS.

Run: `cd scripts && python -m pytest tests/attribution/test_tokenizer.py tests/attribution/test_store.py -v`
Expected: ALL PASS. These exercise the imports Palimpsest makes today; they must
survive the extraction untouched.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_package.py
git commit -m "refactor(draftdown): extract spans.py; promote fenced_regions to public API"
```

---

## Task 6: Extract `document.py` and delete `_legacy.py`

**Files:**
- Create: `scripts/draftdown/document.py`
- Delete: `scripts/draftdown/_legacy.py`
- Modify: `scripts/draftdown/__init__.py`
- Test: `scripts/tests/test_draftdown_package.py`

**Interfaces:**
- Consumes: `draftdown.counting.count_words`, `draftdown.counting._wc`,
  `draftdown.spans._mask_toc_hidden_regions`, `draftdown.transform.strip_frontmatter`,
  `draftdown.dialect.RE_HEADING`.
- Produces: `Section` dataclass and `parse_markdown(text) -> Section`.

- [ ] **Step 1: Write the failing test**

Append to `scripts/tests/test_draftdown_package.py`:

```python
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
```

Add `import pytest` to the test file's imports if not already present.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py -v -k "legacy or document"`
Expected: FAIL — `_legacy` still imports successfully.

- [ ] **Step 3: Move and delete**

Move `_legacy.py` lines 928–990 (`Section`, `parse_markdown`) verbatim into
`scripts/draftdown/document.py`, headed by:

```python
from dataclasses import dataclass, field
from typing import List

from draftdown.counting import _wc, count_words
from draftdown.dialect import RE_HEADING
from draftdown.spans import _mask_toc_hidden_regions
from draftdown.transform import strip_frontmatter
```

Then delete `_legacy.py` entirely and rewrite `__init__.py` to import from the
real modules:

```python
"""DraftDown: a Markdown dialect for academic revision.

Markdown that distinguishes an author's submitted prose from the apparatus
around it -- editorial notes, revision marks, comments -- so word counts,
linting and rendering can each treat the two differently.
"""

# SEMANTIC_VERSION is a stability promise to downstream analysis tools
# (notably Palimpsest, which folds it into its attribution cache key).
# Bump it ONLY when classify_prose_spans can produce different output for
# the same input. Docstring fixes, refactors and new APIs do not bump it.
SEMANTIC_VERSION = "1"

from draftdown import counting, dialect, document, spans, transform  # noqa: F401
from draftdown.counting import _wc, compute_breakdown, count_words  # noqa: F401
from draftdown.dialect import *  # noqa: F401,F403
from draftdown.dialect import WORD_RE, _WORD_RE  # noqa: F401
from draftdown.document import Section, parse_markdown  # noqa: F401
from draftdown.spans import (  # noqa: F401
    SPAN_BUCKETS, ProseSpan, classify_prose_spans, fenced_regions,
    _fenced_regions,
)
from draftdown.transform import (  # noqa: F401
    prepare_for_pandoc, strip_frontmatter, strip_inline_footnotes,
    transform_criticmarkup,
)
```

```bash
git rm scripts/draftdown/_legacy.py
```

- [ ] **Step 4: Run the full suite**

Run: `cd scripts && python -m pytest tests/ -v -k "draftdown or wordcount or tokenizer or store"`
Expected: ALL PASS. `test_draftdown_pipeline.py` and `test_wordcount_toc.py`
still have **zero edits** — verify with `git diff --stat` showing no changes to
either file across Tasks 1–6.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_package.py
git commit -m "refactor(draftdown): extract document.py; drop the legacy shim"
```

---

## Task 7: `Document` object and `parse()`

**Files:**
- Modify: `scripts/draftdown/document.py`
- Modify: `scripts/draftdown/__init__.py`
- Test: `scripts/tests/test_draftdown_document.py`

**Interfaces:**
- Consumes: everything from Tasks 2–6.
- Produces: `parse(text: str) -> Document`, with properties `text`, `body`,
  `spans`, `breakdown`, `sections`, and method `count(policy=JOURNAL) -> int`.
  `count` is added in Task 8; this task ships everything else.

All properties are lazily computed and cached — `classify_prose_spans` is the
expensive one and callers who only want a word count must not pay for it.

- [ ] **Step 1: Write the failing test**

Create `scripts/tests/test_draftdown_document.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_document.py -v`
Expected: FAIL — `AttributeError: module 'draftdown' has no attribute 'parse'`

- [ ] **Step 3: Implement `Document`**

Append to `scripts/draftdown/document.py`:

```python
from functools import cached_property
from typing import Dict, Optional, Tuple

from draftdown.counting import compute_breakdown
from draftdown.spans import ProseSpan, classify_prose_spans


class Document:
    """A parsed DraftDown source.

    The primary entry point. Holds the source bytes unchanged and computes
    each derived view lazily, so a caller who only wants a word count never
    pays for span classification.
    """

    def __init__(self, text: str) -> None:
        self._text = text

    @property
    def text(self) -> str:
        """The original source, byte-identical."""
        return self._text

    @cached_property
    def body(self) -> str:
        """The source with any leading YAML frontmatter removed."""
        return strip_frontmatter(self._text)

    @cached_property
    def spans(self) -> Tuple[ProseSpan, ...]:
        """Offset-preserving classification of every source character."""
        return classify_prose_spans(self._text)

    @cached_property
    def breakdown(self) -> Dict[str, int]:
        """Disjoint word counts per COUNT_BUCKETS bucket."""
        return compute_breakdown(self._text)

    @cached_property
    def sections(self) -> Section:
        """The heading hierarchy as a Section tree."""
        return parse_markdown(self._text)


def parse(text: str) -> Document:
    """Parse DraftDown source into a Document."""
    return Document(text)
```

Add to `__init__.py`:

```python
from draftdown.document import Document, parse  # noqa: F401
```

- [ ] **Step 4: Run the tests**

Run: `cd scripts && python -m pytest tests/test_draftdown_document.py tests/test_draftdown_pipeline.py -v`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_document.py
git commit -m "feat(draftdown): add Document API as the primary entry point"
```

---

## Task 8: `CountPolicy`

**Files:**
- Modify: `scripts/draftdown/counting.py`
- Modify: `scripts/draftdown/document.py`
- Modify: `scripts/draftdown/__init__.py`
- Test: `scripts/tests/test_draftdown_policy.py`

**Interfaces:**
- Consumes: `compute_breakdown`.
- Produces: `COUNT_BUCKETS: frozenset[str]`, `CountPolicy` (frozen dataclass with
  `counted: frozenset[str]`, `count_headings: bool = True`), the presets
  `JOURNAL`, `BODY_ONLY`, `EVERYTHING`, and `Document.count(policy=JOURNAL) -> int`.

- [ ] **Step 1: Write the failing test**

Create `scripts/tests/test_draftdown_policy.py`:

```python
import pytest

import draftdown

SAMPLE = (
    "Body words here now.\n\n"
    "[^a]: Named footnote words.\n\n"
    "```draftnote\nDraft note words.\n```\n"
)


def test_journal_reproduces_the_legacy_primary_count():
    doc = draftdown.parse(SAMPLE)
    assert doc.count(draftdown.JOURNAL) == draftdown.count_words(SAMPLE)[0]


def test_everything_reproduces_the_legacy_unfiltered_count():
    doc = draftdown.parse(SAMPLE)
    assert doc.count(draftdown.EVERYTHING) == draftdown.count_words(SAMPLE)[1]


def test_journal_is_the_default_policy():
    doc = draftdown.parse(SAMPLE)
    assert doc.count() == doc.count(draftdown.JOURNAL)


def test_body_only_excludes_footnotes():
    doc = draftdown.parse(SAMPLE)
    assert doc.count(draftdown.BODY_ONLY) == doc.breakdown["body"]
    assert doc.count(draftdown.BODY_ONLY) < doc.count(draftdown.JOURNAL)


def test_policy_rejects_a_span_bucket_name():
    """The singular vocabulary belongs to spans, not counting. A typo here
    must fail loudly rather than silently total zero."""
    with pytest.raises(ValueError, match="proper_footnote"):
        draftdown.CountPolicy(frozenset({"body", "proper_footnote"}))


def test_policy_rejects_an_unknown_bucket():
    with pytest.raises(ValueError, match="nonsense"):
        draftdown.CountPolicy(frozenset({"nonsense"}))


def test_buckets_are_disjoint_so_policies_compose():
    doc = draftdown.parse(SAMPLE)
    assert sum(doc.breakdown.values()) == doc.count(draftdown.EVERYTHING)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_policy.py -v`
Expected: FAIL — `AttributeError: module 'draftdown' has no attribute 'JOURNAL'`

- [ ] **Step 3: Implement `CountPolicy`**

Append to `scripts/draftdown/counting.py`:

```python
from dataclasses import dataclass

# The counting vocabulary: the keys compute_breakdown returns. Plural by
# history. Distinct from spans.SPAN_BUCKETS, which is singular and carries
# an extra 'apparatus' member. The two are deliberately not unified --
# the singular names are load-bearing for downstream attribution tools.
COUNT_BUCKETS: frozenset[str] = frozenset(
    ("body", "proper_footnotes", "inline_footnotes", "draftnotes", "keepnotes")
)


@dataclass(frozen=True)
class CountPolicy:
    """Which buckets total toward a word count.

    The default, JOURNAL, counts body prose and named footnotes -- the
    convention most word bands use. Journals that exclude footnotes want
    BODY_ONLY; EVERYTHING totals all prose including editorial notes.
    """

    counted: frozenset[str]
    count_headings: bool = True

    def __post_init__(self) -> None:
        unknown = set(self.counted) - COUNT_BUCKETS
        if unknown:
            raise ValueError(
                f"unknown count bucket(s): {sorted(unknown)}. "
                f"Valid buckets are {sorted(COUNT_BUCKETS)}. "
                "Note that span buckets (singular, e.g. 'proper_footnote') "
                "belong to draftdown.spans and are not countable."
            )

    def total(self, breakdown: Dict[str, int]) -> int:
        """Sum the buckets this policy counts from a compute_breakdown result."""
        return sum(breakdown[name] for name in self.counted)


JOURNAL = CountPolicy(frozenset({"body", "proper_footnotes"}))
BODY_ONLY = CountPolicy(frozenset({"body"}))
EVERYTHING = CountPolicy(COUNT_BUCKETS)
```

`count_words` deliberately keeps its own implementation rather than delegating
to these presets. Spec §5 describes it as "implemented as `JOURNAL` and
`EVERYTHING`"; keeping the original body is the safer reading of the no-
behaviour-change constraint, and the two equivalence tests in Step 1 are what
prove the presets agree with it.

Add the `count` method to `Document` in `document.py`:

```python
    def count(self, policy: Optional["CountPolicy"] = None) -> int:
        """Total the buckets `policy` counts. Defaults to JOURNAL."""
        if policy is None:
            policy = JOURNAL
        return policy.total(self.breakdown)
```

and replace `document.py`'s counting import line with the full union it now
needs — `_wc` (Task 6, used by the Section properties and by `Section.count`)
and `count_words` (Task 6) must survive:

```python
from draftdown.counting import (
    JOURNAL, CountPolicy, _wc, compute_breakdown, count_words,
)
```

Add to `__init__.py`:

```python
from draftdown.counting import (  # noqa: F401
    BODY_ONLY, COUNT_BUCKETS, EVERYTHING, JOURNAL, CountPolicy,
)
```

- [ ] **Step 4: Run the tests**

Run: `cd scripts && python -m pytest tests/test_draftdown_policy.py tests/test_draftdown_document.py -v`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_policy.py
git commit -m "feat(draftdown): add configurable CountPolicy above span classification"
```

---

## Task 9: Policy-aware `Section`

**Files:**
- Modify: `scripts/draftdown/document.py`
- Test: `scripts/tests/test_draftdown_policy.py`

**Interfaces:**
- Consumes: `CountPolicy`, `JOURNAL`.
- Produces: `Section.count(policy=JOURNAL, recursive=False) -> int`. The four
  existing properties (`own_word_count`, `own_unfiltered_word_count`,
  `total_word_count`, `total_unfiltered_word_count`) remain as `JOURNAL`- and
  `EVERYTHING`-bound aliases.

- [ ] **Step 1: Write the failing test**

Append to `scripts/tests/test_draftdown_policy.py`:

```python
NESTED = "# A\n\nalpha beta\n\n## B\n\ngamma\n\n[^n]: delta\n"


def test_section_count_matches_the_legacy_properties():
    root = draftdown.parse_markdown(NESTED)
    section_a = root.children[0]
    assert section_a.count(draftdown.JOURNAL) == section_a.own_word_count
    assert (
        section_a.count(draftdown.EVERYTHING)
        == section_a.own_unfiltered_word_count
    )


def test_section_recursive_count_includes_children():
    root = draftdown.parse_markdown(NESTED)
    section_a = root.children[0]
    recursive = section_a.count(draftdown.JOURNAL, recursive=True)
    assert recursive == section_a.total_word_count
    assert recursive > section_a.count(draftdown.JOURNAL)


def test_section_body_only_policy_excludes_the_footnote():
    root = draftdown.parse_markdown(NESTED)
    section_b = root.children[0].children[0]
    assert section_b.count(draftdown.BODY_ONLY) < section_b.count(
        draftdown.JOURNAL
    )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_policy.py -v -k section`
Expected: FAIL — `AttributeError: 'Section' object has no attribute 'count'`

- [ ] **Step 3: Add `Section.count`**

Add to the `Section` class in `document.py`, leaving the four existing
properties in place:

```python
    def count(
        self, policy: Optional["CountPolicy"] = None, recursive: bool = False
    ) -> int:
        """Total this section under `policy`.

        `recursive=True` includes all descendant sections. The heading's own
        words count when policy.count_headings is set and this is not the
        synthetic root.
        """
        if policy is None:
            policy = JOURNAL
        own = policy.total(compute_breakdown("\n".join(self.content_lines)))
        if policy.count_headings and self.level > 0:
            own += _wc(self.title)
        if not recursive:
            return own
        return own + sum(
            child.count(policy, recursive=True) for child in self.children
        )
```

Note: the existing `total_word_count` property short-circuits on
`self.level == 0 and self.source_text is not None` by counting `source_text`
whole. `count(recursive=True)` deliberately does **not** replicate that
shortcut — it always sums the tree. The existing property keeps its own
behaviour so `test_section_totals_include_heading_words_and_reconcile` in
`test_draftdown_pipeline.py` continues to pass unchanged.

- [ ] **Step 4: Run the full suite**

Run: `cd scripts && python -m pytest tests/ -v -k "draftdown or wordcount"`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/ scripts/tests/test_draftdown_policy.py
git commit -m "feat(draftdown): make Section counting policy-aware"
```

---

## Task 10: Package metadata

**Files:**
- Create: `scripts/draftdown/pyproject.toml`
- Create: `scripts/draftdown/README.md`
- Test: `scripts/tests/test_draftdown_package.py`

**Interfaces:**
- Consumes: the finished package.
- Produces: an installable distribution. No new Python API.

- [ ] **Step 1: Write the failing test**

Append to `scripts/tests/test_draftdown_package.py`:

```python
def test_package_declares_no_runtime_dependencies():
    """Zero dependencies is a selling point; guard it."""
    import tomllib
    from pathlib import Path

    pyproject = Path(__file__).resolve().parents[1] / "draftdown" / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert data["project"]["dependencies"] == []
    assert data["project"]["requires-python"] == ">=3.10"
    assert data["project"]["name"] == "draftdown"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd scripts && python -m pytest tests/test_draftdown_package.py -v -k dependencies`
Expected: FAIL — `FileNotFoundError`

- [ ] **Step 3: Write the metadata**

Create `scripts/draftdown/pyproject.toml`:

```toml
[project]
name = "draftdown"
version = "0.1.0"
description = "A Markdown dialect that distinguishes submitted prose from editorial apparatus"
readme = "README.md"
requires-python = ">=3.10"
license = { text = "MIT" }
keywords = ["markdown", "pandoc", "academic-writing", "word-count", "criticmarkup"]
dependencies = []

[project.optional-dependencies]
dev = ["pytest>=8", "hypothesis>=6"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

Create `scripts/draftdown/README.md`:

````markdown
# DraftDown

Markdown that knows the difference between your prose and your apparatus.

Notes-to-self, revision marks and editorial comments live in the source file,
stay out of the word count that matters, and are stripped or styled on the way
out — so one file serves both the working draft and the submitted document.

```python
import draftdown

doc = draftdown.parse(open("paper.md").read())

doc.count()                          # body + named footnotes (the default)
doc.count(draftdown.BODY_ONLY)       # journals that exclude footnotes
doc.count(draftdown.EVERYTHING)      # including your own draft notes
doc.breakdown                        # {'body': 4210, 'proper_footnotes': 830, ...}
```

## Counting policy

`CountPolicy` names which buckets total. `JOURNAL` (body + named footnotes) is
the default because it matches how most word bands are written.

## Two bucket vocabularies

They are related but distinct, and are deliberately not unified:

| Set | Names | Where |
|---|---|---|
| `COUNT_BUCKETS` | `body`, `proper_footnotes`, `inline_footnotes`, `draftnotes`, `keepnotes` | `compute_breakdown` keys — plural |
| `SPAN_BUCKETS` | `body`, `proper_footnote`, `draftnote`, `keepnote`, `apparatus` | `ProseSpan.bucket` — singular |

`CountPolicy` accepts `COUNT_BUCKETS` names only, and raises `ValueError` on a
singular one rather than silently counting zero.

## SEMANTIC_VERSION

`draftdown.SEMANTIC_VERSION` is a stability promise to tools that build on span
classification. It changes only when `classify_prose_spans` can produce
different output for the same input — never for refactors, docstring fixes or
new APIs. Downstream analysis tools can safely fold it into a cache key.

## Requirements

Python 3.10+. No dependencies.

## Licence

MIT.
````

- [ ] **Step 4: Run the full suite**

Run: `cd scripts && python -m pytest tests/ -v -k "draftdown or wordcount or tokenizer or store"`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/draftdown/
git commit -m "chore(draftdown): add package metadata and README"
```

---

## Done When

- `scripts/draftdown.py` no longer exists; `scripts/draftdown/` is a package of
  six modules plus metadata.
- `git diff --stat` shows **zero changes** to `tests/test_draftdown_pipeline.py`
  and `tests/test_wordcount_toc.py` across all ten tasks.
- `cd scripts && python -m pytest tests/` is green, including Palimpsest's suite.
- `draftdown.parse(text).count(draftdown.BODY_ONLY)` works.
- No module imports `document`; no cycles.

## Not In This Plan

P3 (lint extraction), P4 (render assets and the `build` CLI, including the
authored `reference.docx`), and P5 (the Palimpsest seam, `origin-v5` and the
vault replay) each get their own plan. Nothing here touches Palimpsest's source —
Task 5 only runs its tests as a regression gate.
