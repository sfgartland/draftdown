# Abstract Word-Count Bottom Alignment Design

## Goal

Place the abstract's word-count statement at the bottom of its page in the
LaTeX PDF while preserving the current abstract text, 1.15 line spacing, and
behavior in other output formats.

## Existing Context

`templates/abstract-page.lua` appends the abstract word count as the final
abstract paragraph whenever `abstract-word-count` metadata is present. The
LaTeX template renders all abstract blocks inside a `spacing` environment and
then ends the abstract page with `\clearpage`. Consequently, the count now
appears immediately after the abstract prose.

## Design

For LaTeX output only, the Lua filter will insert a raw `\vfill` block directly
before the abstract word-count paragraph. TeX's stretchable vertical glue will
consume the unused height before `\clearpage`, placing the count at the bottom
of the available text area. If the abstract grows to fill the page, the glue
will collapse instead of forcing overlap or fixed excess spacing.

The filler is conditional on the word-count paragraph. A `--no-wordcount`
build will emit neither the count nor the otherwise unnecessary `\vfill`.
Markdown and DOCX will retain their existing block sequences and presentation.

No new command-line option or template variable is needed. The layout remains
owned by the shared abstract filter, adjacent to the block whose placement it
controls.

## Testing

A focused integration test will generate LaTeX through Pandoc and verify this
order within the abstract front matter:

1. abstract prose;
2. `\vfill`;
3. abstract word-count statement;
4. `\clearpage` and the table of contents.

The existing suite will confirm that Markdown and DOCX behavior remains
unchanged. A fresh PDF build will then be inspected to verify the word count is
visually anchored at the bottom of the abstract page.

## Scope

This change affects only the position of an enabled abstract word count in
LaTeX/PDF output. It does not change counting rules, abstract wording, line
spacing, page margins, paper-body word counts, or the contents page.
