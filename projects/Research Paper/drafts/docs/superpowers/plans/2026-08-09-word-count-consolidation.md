# Word-Count Consolidation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `draftdown.py` the sole word-count engine, with compound-aware tokens, robust footnotes, automatic frontmatter removal, and identical CLI/build counts.

**Architecture:** `draftdown.compute_breakdown()` becomes the canonical boundary for document cleanup and disjoint count buckets. `draftdown.count_words()` and section properties derive from that breakdown; `wordcount_toc.py` becomes a presentation/compatibility wrapper, and `generate_draft.py` delegates to the same tuple-returning API.

**Tech Stack:** Python 3, standard-library `re` and dataclasses, pytest, existing Pandoc integration tests.

## Global Constraints

- Count straight/curly apostrophe-, ASCII/Unicode/non-breaking-hyphen-, and slash-joined compounds as one word.
- Count body prose, headings, and named/reference-style footnotes in the primary total.
- Exclude inline `^[...]` comment notes, draftnotes, and keepnotes from the primary total while retaining their breakdown buckets.
- Strip well-formed leading YAML frontmatter inside the shared counting boundary; support `---` and `...` closers.
- Leave citation syntax in the count; do not add citation-specific stripping or rendering.
- Preserve `wordcount_toc.py` CLI, JSON, TOC, and import compatibility.
- Preserve all pre-existing dirty-worktree changes, especially unrelated `generate_draft.py` title-page work.
- Do not commit implementation checkpoints because target files already contain user-owned uncommitted changes; use focused diffs and `git diff --check` at each checkpoint.

---

## File Map

- Modify `scripts/draftdown.py`: canonical tokenizer, frontmatter invariant, balanced inline-note extraction, named-footnote bucketing, count API, and section totals.
- Modify `scripts/tests/test_draftdown_pipeline.py`: canonical engine regressions.
- Modify `scripts/wordcount_toc.py`: thin imports plus CLI/TOC presentation only.
- Modify `scripts/tests/test_wordcount_toc.py`: wrapper identity and compatibility coverage while retaining existing regressions.
- Modify `projects/Research Paper/drafts/generate_draft.py`: delegate integer count to `draftdown.count_words()`.
- Modify `projects/Research Paper/drafts/tests/test_generate_draft_abstract.py`: frontmatter and shared-counter parity regressions.

---

### Task 1: Canonical Compound Tokenizer and Frontmatter Boundary

**Files:**
- Modify: `scripts/draftdown.py:49-60,137-140,220-278`
- Test: `scripts/tests/test_draftdown_pipeline.py`

**Interfaces:**
- Produces: `_wc(text: str) -> int`
- Produces: `compute_breakdown(text: str) -> Dict[str, int]`, which always strips well-formed leading frontmatter.
- Consumes later: Tasks 2-4 use `_wc()` and `compute_breakdown()` without additional frontmatter handling.

- [x] **Step 1: Add failing tokenizer and whitespace tests**

```python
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
```

- [x] **Step 2: Add failing frontmatter tests**

```python
@pytest.mark.parametrize("closer", ["---", "..."])
def test_compute_breakdown_strips_leading_frontmatter(closer):
    text = f"---\ntitle: Metadata Words\nauthor: Test Name\n{closer}\nBody words.\n"
    assert draftdown.compute_breakdown(text)["body"] == 2


def test_frontmatter_scalar_containing_dashes_does_not_close_block():
    text = "---\ntitle: alpha---beta\nauthor: Test Name\n---\nBody words.\n"
    assert draftdown.compute_breakdown(text)["body"] == 2


def test_unterminated_frontmatter_is_not_silently_truncated():
    text = "---\ntitle: Metadata Words\nBody words.\n"
    assert draftdown.compute_breakdown(text)["body"] > 0
```

- [x] **Step 3: Run the focused tests and confirm RED**

Run: `cd scripts && uv run pytest tests/test_draftdown_pipeline.py -k "word_tokens or frontmatter" -v`

Expected: compound and frontmatter cases fail under the current `\w+` counter and caller-managed stripping.

- [x] **Step 4: Implement the compound tokenizer**

```python
_WORD_RE = re.compile(r"\w+(?:['’/\-‐‑]\w+)*")


def _wc(text: str) -> int:
    """Count Unicode word tokens, preserving approved internal connectors."""
    return len(_WORD_RE.findall(text))
```

Do not include en dash or em dash. Do not add citation-specific preprocessing.

- [x] **Step 5: Make frontmatter stripping a breakdown invariant**

```python
def compute_breakdown(text: str) -> Dict[str, int]:
    text = strip_frontmatter(text)
    text, fenced_notes = _extract_fences(text)
    text = _strip_noncounting(text)
```

Retain the existing line-oriented `strip_frontmatter()` implementation because it already supports `---`, `...`, and embedded `---` inside scalar lines.

- [x] **Step 6: Run Task 1 tests and inspect the diff**

Run: `cd scripts && uv run pytest tests/test_draftdown_pipeline.py -k "word_tokens or frontmatter" -v`

Run: `git diff --check -- scripts/draftdown.py scripts/tests/test_draftdown_pipeline.py`

Expected: all focused tests pass and the diff check is clean.

---

### Task 2: Balanced Inline Notes and Complete Named Footnotes

**Files:**
- Modify: `scripts/draftdown.py:36-39,99-130,245-267`
- Test: `scripts/tests/test_draftdown_pipeline.py`

**Interfaces:**
- Produces: `_extract_inline_notes(text: str) -> Tuple[str, List[str]]`
- Updates: `strip_inline_footnotes(content: str) -> str` to delegate to the shared scanner.
- Updates: `compute_breakdown(text: str) -> Dict[str, int]` while retaining the five existing bucket names.

- [x] **Step 1: Add failing named-footnote regressions**

```python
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
```

- [x] **Step 2: Add failing balanced-inline-note regressions**

```python
def test_inline_note_with_nested_brackets_does_not_leak_into_body():
    text = "Body words.^[See [@doe2020, p. 10] and [linked text](url).] Final words."
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 4
    assert breakdown["inline_footnotes"] == 7


def test_inline_note_nested_in_named_footnote_is_excluded_from_primary_note():
    text = "Body.[^n]\n\n[^n]: Proper words.^[Inline comment words.] End note.\n"
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] == 1
    assert breakdown["proper_footnotes"] == 4
    assert breakdown["inline_footnotes"] == 3


def test_unbalanced_inline_note_does_not_swallow_later_paragraphs():
    text = "Body ^[unfinished note\n\nLater paragraph words."
    breakdown = draftdown.compute_breakdown(text)
    assert breakdown["body"] >= 5
    assert breakdown["inline_footnotes"] == 0
```

- [x] **Step 3: Run footnote tests and confirm RED**

Run: `cd scripts && uv run pytest tests/test_draftdown_pipeline.py -k "footnote or inline_note" -v`

Expected: nested inline-note cases fail; named multiline behavior documents the current shared-regex baseline.

- [x] **Step 4: Implement one balanced inline-note scanner**

```python
def _extract_inline_notes(text: str) -> Tuple[str, List[str]]:
    output: List[str] = []
    notes: List[str] = []
    i = 0
    while i < len(text):
        if text[i:i + 2] != "^[":
            output.append(text[i])
            i += 1
            continue
        body_start = i + 2
        depth = 1
        j = body_start
        matched = False
        while j < len(text) and text[j:j + 2] != "\n\n":
            if text[j] == "[":
                depth += 1
            elif text[j] == "]":
                depth -= 1
                if depth == 0:
                    notes.append(text[body_start:j])
                    i = j + 1
                    matched = True
                    break
            j += 1
        if not matched:
            output.append(text[i])
            i += 1
    return "".join(output), notes
```

Make `strip_inline_footnotes()` return `_extract_inline_notes(content)[0]`.

- [x] **Step 5: Integrate the scanner into disjoint bucketing**

Declare `inline_count` before `_take_footnote()`. Within the callback:

```python
def _take_footnote(m):
    nonlocal proper_count, inline_count
    body = re.sub(r'^\s*\[\^[^\]]+\]:', '', m.group(0))
    body, nested_inline = _extract_inline_notes(body)
    inline_count += sum(_wc(note) for note in nested_inline)
    proper_count += _wc(body)
    return ''
```

After named definitions have been removed:

```python
text, remaining_inline = _extract_inline_notes(text)
inline_count += sum(_wc(note) for note in remaining_inline)
```

Stop using `RE_INLINE_FOOTNOTE` for counting, but retain the constant for compatibility.

- [x] **Step 6: Run Task 2 and existing pipeline tests**

Run: `cd scripts && uv run pytest tests/test_draftdown_pipeline.py -v`

Run: `git diff --check -- scripts/draftdown.py scripts/tests/test_draftdown_pipeline.py`

Expected: the new regressions and existing Pandoc/DraftDown transformations pass.

---

### Task 3: Shared Count and Section APIs; Thin CLI Wrapper

**Files:**
- Modify: `scripts/draftdown.py:281-330`
- Modify: `scripts/wordcount_toc.py:1-290`
- Modify: `scripts/tests/test_wordcount_toc.py`
- Test: `scripts/tests/test_draftdown_pipeline.py`

**Interfaces:**
- Produces: `count_words(text: str) -> Tuple[int, int]` in `draftdown.py`.
- Produces: integer `Section` own/total filtered/unfiltered properties.
- Re-exports from `wordcount_toc.py`: `count_words`, `compute_breakdown`, `strip_frontmatter`, `Section`, and `parse_markdown`.

- [x] **Step 1: Add failing canonical API tests**

```python
def test_count_words_derives_marker_free_totals_from_buckets():
    text = "Body.[^n]\n\n[^n]: Proper note.\n\n^[Inline comment.] `? draft comment`"
    breakdown = draftdown.compute_breakdown(text)
    filtered, unfiltered = draftdown.count_words(text)
    assert filtered == breakdown["body"] + breakdown["proper_footnotes"]
    assert unfiltered == sum(breakdown.values())


def test_section_totals_include_heading_words_and_reconcile():
    text = "## Heading compound-word\n\nBody words.\n\n[^n]: Note words.\n"
    root = draftdown.parse_markdown(text)
    breakdown = draftdown.compute_breakdown(text)
    assert root.total_word_count == breakdown["body"] + breakdown["proper_footnotes"]
```

- [x] **Step 2: Add failing wrapper-identity coverage**

```python
import draftdown
import wordcount_toc


def test_wordcount_module_reexports_shared_engine():
    assert wordcount_toc.count_words is draftdown.count_words
    assert wordcount_toc.compute_breakdown is draftdown.compute_breakdown
    assert wordcount_toc.parse_markdown is draftdown.parse_markdown
```

Retain the existing wrapper-level regressions.

- [x] **Step 3: Run API and wrapper tests and confirm RED**

Run: `cd scripts && uv run pytest tests/test_draftdown_pipeline.py tests/test_wordcount_toc.py -k "count_words or section_totals or reexports" -v`

Expected: `draftdown.count_words` is absent, heading reconciliation fails, and wrapper identity fails.

- [x] **Step 4: Implement canonical tuple-returning counts**

```python
def count_words(text: str) -> Tuple[int, int]:
    """Return (primary_count, all_prose_count), excluding markup markers."""
    breakdown = compute_breakdown(text)
    filtered = breakdown['body'] + breakdown['proper_footnotes']
    unfiltered = sum(breakdown.values())
    return filtered, unfiltered
```

- [x] **Step 5: Make section properties derive from shared functions**

```python
@property
def own_word_count(self) -> int:
    filtered, _ = count_words("\n".join(self.content_lines))
    return filtered + (_wc(self.title) if self.level > 0 else 0)

@property
def own_unfiltered_word_count(self) -> int:
    _, unfiltered = count_words("\n".join(self.content_lines))
    return unfiltered + (_wc(self.title) if self.level > 0 else 0)

@property
def total_word_count(self) -> int:
    return self.own_word_count + sum(child.total_word_count for child in self.children)

@property
def total_unfiltered_word_count(self) -> int:
    return self.own_unfiltered_word_count + sum(
        child.total_unfiltered_word_count for child in self.children
    )
```

Keep `parse_markdown()` line-oriented and preserve heading-count annotation handling.

- [x] **Step 6: Reduce `wordcount_toc.py` to presentation and imports**

Replace duplicate parsing/counting definitions with:

```python
from draftdown import (
    Section,
    compute_breakdown,
    count_words,
    parse_markdown,
    strip_frontmatter,
)
```

Retain `print_toc()`, argument parsing, range selection, JSON serialization, output formatting, and `main()`. Call `compute_breakdown(content)` directly because the shared boundary strips frontmatter.

- [x] **Step 7: Run all shared and wrapper tests**

Run: `cd scripts && uv run pytest tests/test_draftdown_pipeline.py tests/test_wordcount_toc.py -v`

Run: `git diff --check -- scripts/draftdown.py scripts/wordcount_toc.py scripts/tests/test_draftdown_pipeline.py scripts/tests/test_wordcount_toc.py`

Expected: all tests pass and no duplicate engine remains in `wordcount_toc.py`.

---

### Task 4: Build-Pipeline Delegation and YAML Parity

**Files:**
- Modify: `projects/Research Paper/drafts/generate_draft.py:271-275`
- Modify: `projects/Research Paper/drafts/tests/test_generate_draft_abstract.py`

**Interfaces:**
- Consumes: `draftdown.count_words(content: str) -> Tuple[int, int]`.
- Preserves: `generate_draft.count_words(content: str) -> int`.

- [x] **Step 1: Add failing generator parity regressions**

```python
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
    assert generate_draft.count_words(source) == generate_draft.draftdown.count_words(source)[0]


def test_citation_syntax_remains_counted():
    assert generate_draft.count_words("Body [@doe2020, p. 10].") == 4
```

- [x] **Step 2: Run generator count tests and confirm RED**

Run: `cd scripts && uv run pytest '../projects/Research Paper/drafts/tests/test_generate_draft_abstract.py' -k "paper_count or citation_syntax" -v`

Expected: shared-function parity fails until the wrapper delegates.

- [x] **Step 3: Delegate the generator wrapper**

Change only the existing wrapper:

```python
def count_words(content):
    """Return the shared DraftDown primary count for build metadata."""
    return draftdown.count_words(content)[0]
```

- [x] **Step 4: Run generator and cross-module tests**

Run: `cd scripts && uv run pytest tests/test_draftdown_pipeline.py tests/test_wordcount_toc.py '../projects/Research Paper/drafts/tests/test_generate_draft_abstract.py' -v`

Run: `git diff --check -- 'projects/Research Paper/drafts/generate_draft.py' 'projects/Research Paper/drafts/tests/test_generate_draft_abstract.py'`

Expected: all relevant tests pass and unrelated generator edits remain intact.

---

### Task 5: Full and Live-Draft Verification

**Files:**
- Verify only; no planned source changes.

**Interfaces:**
- Consumes all Task 1-4 outputs.
- Produces fresh CLI/shared/generator parity evidence.

- [x] **Step 1: Run complete suites**

Run: `cd scripts && uv run pytest -q`

Run: `cd scripts && uv run pytest '../projects/Research Paper/drafts/tests' -q`

Expected: both suites pass.

- [x] **Step 2: Run the live-draft linter**

Run: `cd 'projects/Research Paper/drafts' && ../../../scripts/.venv/bin/python lint_draft.py working-draft-repaper.md`

Expected: `✓ no issues found in working-draft-repaper.md`.

- [x] **Step 3: Verify live count parity read-only**

From `scripts/`, run:

```python
import sys
from pathlib import Path

import draftdown
import wordcount_toc

drafts = Path('../projects/Research Paper/drafts')
sys.path.insert(0, str(drafts))
import generate_draft

text = (drafts / 'working-draft-repaper.md').read_text(encoding='utf-8')
shared = draftdown.count_words(text)[0]
assert shared == wordcount_toc.parse_markdown(text).total_word_count
assert shared == generate_draft.count_words(text)
print(shared)
```

- [x] **Step 4: Inspect final scope**

Run: `git diff --check`

Run: `git status --short`

Run a focused `git diff` for the six implementation/test files and confirm that requested changes are isolated from preserved user edits.
