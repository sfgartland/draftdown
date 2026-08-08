# Standalone Abstract Build Design

## Goal

Store the paper abstract in its own Markdown file and include it by default as a dedicated front-matter page in every generated format, with one CLI flag that removes it consistently.

## Source and scope

- `abstract.md` is the sole editable source of the abstract and contains its body prose only.
- The build supplies the unnumbered `Abstract` heading; the heading is not duplicated in `abstract.md`.
- The abstract is included by default in PDF, DOCX, and Markdown output.
- `--no-abstract` omits the abstract in all three formats.
- The abstract remains outside the body-and-footnotes word count reported at the end of the paper.
- `--clean` and `--final` continue to include the abstract unless `--no-abstract` is also supplied.

## Architecture

Pandoc metadata is the single interface between `abstract.md` and all output writers. A small Lua filter reads `abstract.md`, parses its Markdown into blocks, adds an unnumbered `Abstract` heading, and assigns the result to Pandoc's `abstract` metadata field. The generator passes the abstract-file metadata by default and withholds it under `--no-abstract`.

Format-specific placement remains at the presentation layer:

- **PDF:** `templates/template_repaper-draft1.tex` renders the abstract metadata after either title-page branch and before the table of contents, followed by `\clearpage`.
- **DOCX:** Pandoc's native DOCX template already places `abstract` after the title block and before the table of contents. The Lua filter wraps the abstract metadata in raw OpenXML page breaks so the title, abstract, and contents begin on separate pages.
- **Markdown:** a minimal writer template renders the abstract before the paper body and follows it with a raw `\newpage`. Markdown has no intrinsic page model; the raw break preserves the requested page boundary when the export is subsequently typeset.

This design avoids three independent abstract-prepending implementations and keeps the format-specific page syntax out of `abstract.md`.

## CLI and failure behavior

`generate_draft.py` gains:

```text
--no-abstract    Omit abstract.md from the generated output
```

When inclusion is enabled and `abstract.md` is absent or unreadable, the build exits with a clear error before invoking Pandoc. When `--no-abstract` is present, no abstract file is required. Non-final builds using `--no-abstract` receive the existing `-custom` output suffix; `--final` retains the existing `-final` suffix precedence.

## Files

- Create `abstract.md`: approved abstract prose.
- Modify `generate_draft.py`: flag, validation, shared Pandoc arguments, and Markdown template selection.
- Modify `templates/template_repaper-draft1.tex`: PDF abstract placement.
- Create `templates/abstract-page.lua`: abstract loading, heading creation, and DOCX page breaks.
- Create `templates/template_repaper.md`: Markdown abstract/body ordering.
- Create `tests/test_generate_draft_abstract.py`: focused CLI/filter/template tests.

The existing uncommitted title-page and final-build changes in `generate_draft.py` and `templates/template_repaper-draft1.tex` are preserved and extended in place.

## Verification

Implementation proceeds test-first:

1. Verify `--no-abstract` is exposed and defaults to inclusion.
2. Verify enabled builds require `abstract.md`, while disabled builds do not.
3. Verify the Lua filter loads the source, creates an unnumbered heading, and adds DOCX-only page breaks.
4. Verify PDF and Markdown templates place the abstract before the contents/body respectively.
5. Generate Markdown, DOCX, and PDF with the default behavior and confirm abstract presence and ordering.
6. Generate all three with `--no-abstract` and confirm absence.
7. Inspect PDF page 2 and the DOCX document XML to confirm standalone abstract pages.
8. Run the existing relevant test suite and syntax checks.

## Non-goals

- The feature does not add the abstract to the reported paper word count.
- It does not duplicate the abstract inside `working-draft-repaper.md` or its YAML front matter.
- It does not redesign the title page, contents page, reference DOCX, bibliography, or existing output naming beyond treating `--no-abstract` as a custom-build flag.
