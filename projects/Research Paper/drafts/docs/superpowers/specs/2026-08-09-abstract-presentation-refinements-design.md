# Abstract Presentation Refinements Design

## Goal

Refine the standalone abstract so it is excluded from generated tables of
contents, uses 1.15 line spacing in PDF output only, and reports its own word
count using the same counting rules and opt-out flag as the paper.

## Existing Context

`generate_draft.py` passes `abstract.md` to Pandoc through metadata, and
`templates/abstract-page.lua` turns it into abstract blocks shared by PDF,
DOCX, and Markdown. The LaTeX template currently applies the paper's global
1.5 line spacing to those blocks. The paper word-count statement is computed
in Python with `count_words()` and omitted by `--no-wordcount`.

## Design

### Contents exclusion

The Lua filter will give the generated `Abstract` heading both Pandoc's
`unnumbered` and `unlisted` classes. The heading remains visually present, but
Pandoc will exclude it from generated PDF and DOCX tables of contents.

### Abstract word count

Python will read `abstract.md` through the existing abstract-argument helper
and compute its count with the same `count_words()` function used for the main
paper. When word-count statements are enabled, the helper will pass the count
to Pandoc as metadata. The Lua filter will append a final paragraph of the
form `**Word count:** N words.` to the abstract blocks.

`--no-wordcount` will suppress both the paper and abstract statements.
`--no-abstract` will continue to skip the abstract file entirely. The paper's
reported count will remain unchanged and will continue to exclude
`abstract.md`.

### PDF spacing

The LaTeX template will wrap only `$abstract$` in a `spacing` environment with
a factor of `1.15`. The existing `setspace` package provides the environment.
The paper body retains 1.5 spacing, and DOCX and Markdown spacing are
unchanged.

## Testing

Focused integration tests will verify that:

- the abstract heading is emitted as unnumbered and unlisted and is absent
  from the LaTeX table-of-contents commands;
- the abstract count uses `count_words()`, appears when enabled, and is absent
  with `--no-wordcount`;
- the LaTeX abstract is wrapped in 1.15 spacing before the contents page;
- the existing abstract page breaks and format ordering continue to work.

Finally, the focused test suite and Python compilation will run, followed by
a fresh PDF build whose abstract and contents pages will be inspected.

## Scope

No prose in `abstract.md`, paper-body spacing, title-page behavior, or body
word-count rules will change.
