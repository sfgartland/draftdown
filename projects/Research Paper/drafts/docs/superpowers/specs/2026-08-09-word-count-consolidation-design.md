# Word-Count Consolidation Design

**Date:** 2026-08-09

## Goal

Make `scripts/draftdown.py` the single source of truth for word counting across
the standalone word-count CLI, editor/LSP integration, and research-paper build
pipeline. At the same time, correct compound-word tokenization, Pandoc footnote
edge cases, and accidental YAML-frontmatter counting without changing citation
policy.

## Scope

This change will:

- count apostrophe-, hyphen-, and slash-joined compounds as one word;
- count named Pandoc footnotes, including their indented continuation blocks,
  without counting labels or reference markers;
- continue treating Pandoc inline notes as comments that are excluded from the
  main count, while parsing nested brackets safely;
- strip leading YAML frontmatter inside the shared counting entry point;
- move all counting and section-hierarchy behavior into `draftdown.py`;
- retain `wordcount_toc.py` as a thin compatibility and presentation layer;
- make `generate_draft.py` use the same shared count as the CLI; and
- retain the current handling of Pandoc citations.

This change will not introduce a Pandoc subprocess or AST-based counter, remove
citation syntax from counts, alter bibliography handling, or redesign unrelated
Markdown stripping behavior.

## Counting Contract

### Word tokens

The shared tokenizer will recognize a Unicode `\w+` segment followed by zero or
more internal connector-plus-segment pairs. Supported internal connectors are:

- straight and curly apostrophes (`'`, `’`);
- ASCII, Unicode, and non-breaking hyphens (`-`, `‐`, `‑`); and
- slash (`/`).

Thus `don't`, `network’s`, `state-of-the-art`, `TCP/IP`, and
`subject/object` each count as one word. En dashes and em dashes remain word
separators. Numbers and underscores retain their existing `\w` behavior.
Whitespace amount and kind do not affect token count.

Citation syntax will not receive special treatment. Citation keys and locators
will continue to pass through the ordinary tokenizer. A hyphenated citation key
may therefore become one token as a consequence of the global compound rule,
but citations will neither be removed nor rendered before counting.

### Counted and excluded content

The primary count is:

```text
body prose + section headings + named/reference-style footnote prose
```

The primary count excludes fenced and inline draftnotes, keepnotes, Pandoc
inline notes, code, math, HTML comments, image syntax, and non-visible link
destinations, as before.

The breakdown remains disjoint:

- `body`
- `proper_footnotes`
- `inline_footnotes`
- `draftnotes`
- `keepnotes`

The filtered count is `body + proper_footnotes`. The unfiltered count is the sum
of all five prose buckets. Neither count includes footnote labels, reference
identifiers, or other bookkeeping markers.

## Footnote Parsing

### Named footnotes

A reference definition begins with `[^id]:`. Its first line and all Pandoc-style
indented continuation lines or paragraphs belong to the same named footnote.
The definition label and every in-text `[^id]` reference are removed before
tokenization. All remaining named-footnote prose contributes to
`proper_footnotes` and therefore to the primary count.

Inline comment notes nested inside a named footnote are extracted first. Their
prose contributes to `inline_footnotes`, not `proper_footnotes`, so comment text
does not enter the primary total.

### Inline notes

Inline notes use `^[...]` and remain comment-only. A balanced-bracket scanner
will locate their full extent, allowing citations, links, and other nested square
brackets in their content. The scanner may cross ordinary line breaks but stops
at a blank paragraph. A balanced note is removed from body prose and its content
is counted only in `inline_footnotes`.

An unbalanced `^[` sequence is left intact instead of consuming later prose.
Malformed-source reporting remains the linter's responsibility.

## Frontmatter

`draftdown.compute_breakdown()` will call the existing line-oriented
`strip_frontmatter()` at its boundary. A well-formed leading YAML block closed by
either `---` or `...` is removed while line positions remain stable. A malformed
or unterminated block is left intact rather than causing silent truncation.

Because stripping is an invariant of the shared entry point, callers do not need
to remember it. In particular, `generate_draft.count_words()` cannot include
title, author, tags, dates, or other YAML fields in the submission count.

## Architecture and Compatibility

### `draftdown.py`

`draftdown.py` will own:

- the word-token matcher and raw token counter;
- fence and non-counting-markup preparation;
- balanced inline-note extraction;
- multiline named-footnote extraction;
- `compute_breakdown()`;
- `count_words()`, returning the existing `(filtered, unfiltered)` tuple;
- `Section`; and
- `parse_markdown()` with heading words included in section totals.

`compute_breakdown()` is the central implementation. Both document-level counts
and section properties derive from it so totals and buckets cannot drift.

### `wordcount_toc.py`

`wordcount_toc.py` will import and re-export the shared public names needed by
existing users, including `count_words`, `compute_breakdown`, `strip_frontmatter`,
`Section`, and `parse_markdown`. It will retain argument parsing, JSON output,
range handling, TOC rendering, and human-readable terminal output.

This preserves current imports in tests and `zettel_lsp.py` while removing the
second counting engine.

### `generate_draft.py`

The local integer-returning `count_words()` wrapper will delegate to
`draftdown.count_words(content)[0]`. The appended submission statement and
abstract metadata will therefore use the same rules as the standalone CLI.
Existing staged and unstaged title-page/build work remains untouched.

## Testing

Development will follow red-green-refactor. Failing regressions will be added
before implementation for:

- repeated spaces, tabs, CRLF, and non-breaking spaces;
- straight and curly apostrophes;
- ASCII/Unicode/non-breaking hyphens;
- slash compounds;
- named-footnote reference and definition markers;
- multiline and multi-paragraph named footnotes;
- inline notes containing nested citation/link brackets;
- inline notes nested inside named footnotes;
- unbalanced inline-note safeguards;
- YAML closed by `---` and `...`, including a scalar containing `---`;
- heading inclusion and TOC/breakdown reconciliation;
- generator/CLI parity on a frontmatter-bearing document;
- compatibility imports through `wordcount_toc`; and
- citation content remaining counted rather than stripped.

Counting-engine tests will live with `test_draftdown_pipeline.py`.
`test_wordcount_toc.py` will cover wrapper compatibility and CLI/TOC behavior.
Generator-specific YAML and parity coverage will live with the research-paper
generator tests.

Final verification will run the shared-library, compatibility CLI, generator,
and live-draft lint suites, plus a fresh comparison of the CLI and generated
word-count basis.

## Success Criteria

- Every consumer obtains its count from `draftdown.py`.
- The CLI and generator report the same primary count for the same document.
- YAML metadata never contributes to a well-formed document's count.
- Compounds using the approved connectors count as one word.
- Named-footnote prose counts exactly once; labels and references count zero.
- Inline comment notes count only in their breakdown bucket, including when
  they contain nested brackets.
- Citation behavior remains otherwise unchanged.
- Existing public CLI output shapes and imports remain compatible.
