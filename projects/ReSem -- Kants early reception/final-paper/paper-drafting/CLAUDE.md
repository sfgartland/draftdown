# CLAUDE.md — paper-drafting

This folder holds the working draft of the ReSem seminar paper ("The Transcendental
as Condition of Regionality") and the build pipeline that turns it into PDF/DOCX/MD.

## Files

- `draft.md` — the working draft. Markdown + the DraftDown dialect (see below).
  `bibliography: references.json` in its frontmatter; citations are `[@key, p. N]`,
  and canonical texts `[@schelling-fo, SW III [229--30]]` (see "Canonical works").
- `paper-outline.md` — the section plan and word budget the draft is built against.
- `references.bib` — this paper's own bibliography (separate from the RePaper one).
  **The single source of truth.** `references.json` beside it is a build artifact,
  regenerated on every build — edits there are wiped (see "Canonical works" below).
- `work-reports/` — session/revision reports (e.g. cut plans, quote reports).
- `generate_draft.py` — the build script. Run from *inside this folder*.
- `lint_draft.py` — pre-build syntax checker; `generate_draft.py` runs it
  automatically unless `--no-lint` is passed.
- `templates/` — `template_resem-draft1.tex` (LaTeX template), `reference_resem.docx`
  (Word reference doc), `chicago-author-date.csl` (**locally patched** — see below),
  `div-to-env.lua` (Pandoc Lua filter), `bib-only.lua` (bibliography word counting).

Both `generate_draft.py` and `lint_draft.py` import the shared `draftdown` library
from `../../../../scripts/` (word counting, CriticMarkup, draftnote/keepnote parsing).
This build was cloned from `projects/Research Paper/drafts/generate_draft.py` — if
that script gains a generically-useful fix, consider porting it here too.

## The DraftDown dialect (as used in `draft.md`)

- `` `? comment` `` — inline draft note (a quick aside, becomes a numbered "D#"
  footnote in the PDF). Convention in this draft: append `— HANDLED: ...` when
  a note has been acted on, so past notes stay visible as a revision log rather
  than being deleted. **Don't delete these when revising — see root CLAUDE.md
  guidance on preserving inline comments.**
- ```` ```draftnote ... ``` ```` / ```` ```keepnote ... ``` ```` — block-level notes;
  must be set off by blank lines above and below or they mis-render (lint catches this).
- `[^id]` / `[^id]: ...` — ordinary Pandoc reference footnotes. **Not** stripped by
  `--no-inlinenotes` — only `` `? ...` `` notes and `^[...]` inline footnotes are.
  This draft embeds a lot of its own revision commentary inside real `[^id]`
  footnotes rather than as draft notes, so `--clean` builds will still show that
  commentary as visible footnotes in the PDF. That's a property of the draft's
  current authoring, not a build bug — flag it to the user rather than "fixing" it
  by deleting footnote content.
- CriticMarkup `{++ins++}`, `{--del--}`, `{~~old~>new~~}`, `{==hl==}`, `{>>comment<<}`
  — rendered as colored inline markup unless `--accept-changes` strips it.

## Canonical works: the `classic` shorthand system

Schelling's and Kant's primary texts are cited by shorthand and canonical locator
— `(FO, SW III [229–30])`, `(CPJ, 5:375)` — not author-date. This uses CSL's
`classic` item type (CMOS18 14.143–14.147). Three parts, ported from the
Philosophy of God paper:

1. **`references.bib`** flags a canonical text with `keywords = {classic}` and a
   `shorttitle` (the shorthand). Current set: `FO`, `IO`, `STI`, `Ideas`, `CPJ`.
2. **`build_csl_json()`** in `generate_draft.py` converts the `.bib` to
   `references.json` on every build and rewrites those entries to `type: classic`
   — BibTeX has no entry type pandoc maps to `classic`, so the promotion happens
   here. It also emits a two-edition `origdate` (`1797/1803`) as a literal rather
   than a date range.
3. **`templates/chicago-author-date.csl`** carries a marked LOCAL MODIFICATION so
   a classic cites by shorthand alone (`FO, SW III [229–30]`) instead of CMOS's
   author + short title (`Schelling, FO, SW III [229–30]`). Restoring one
   commented-out line reverts to stock CMOS. **Don't overwrite this file with a
   fresh CSL download without re-applying the patch.**

Write these citations as `[@schelling-fo, SW III [229--30]]`. Square brackets
inside the locator survive citeproc, so the rendered text is identical to the
older hand-typed form.

Two conventions worth knowing:

- **`SW` is a locator, never a citation key.** *Sämmtliche Werke* is named inside
  another work's locator (`FO, SW III [229–30]`). It has no shorthand and is
  pulled into the reference list by the `nocite` field in `draft.md`'s
  frontmatter — remove that and it silently vanishes from the bibliography.
- **citeproc strips a leading `p.` label**, so `[@schelling-fo, p. 69]` renders
  `(FO, 69)`. Prefix it with a word to keep it (`[@schelling-fo, Peterson p. 69]`
  → `(FO, Peterson p. 69)`).

Citations and the bibliography are rendered by **citeproc for all three formats**,
including PDF — there is no biblatex/biber stage any more. The bibliography lands
at the `::: {#refs}` div that `draft.md` ends with, under its own heading.

## Word count

The closing statement is inserted automatically and **includes the bibliography**,
which this assignment counts against the limit:

    Word count: 6,039 words (5,673 body text and footnotes, 366 bibliography).

Body prose plus named footnotes are counted from `draft.md` on the same basis as
`scripts/wordcount_toc.py` — draftnotes and inline `` `? ` `` notes excluded — so
the number does not move with the build flags and never counts itself. The
bibliography is rendered to plain text via `templates/bib-only.lua` and counted on
whitespace. `--no-wordcount` omits the statement.

`SUPPRESSED_CSL_FIELDS` in `generate_draft.py` can drop the series and
original-title fields from the reference list to save words; it is empty by
default because that only saves 16 words against the current bibliography.

## Building

```bash
cd "projects/ReSem -- Kants early reception/final-paper/paper-drafting"
python3 generate_draft.py --format pdf              # annotated PDF, draft notes + CriticMarkup visible
python3 generate_draft.py --format pdf --clean       # clean PDF: no draftnotes, no CriticMarkup, no revision history
python3 generate_draft.py --format docx --clean      # clean DOCX for sharing/feedback
python3 generate_draft.py --format md --clean        # clean Markdown (fast, no LaTeX needed)
python3 generate_draft.py --format pdf --final       # submission build: clean + course header, no timestamps
python3 lint_draft.py draft.md                       # lint only, no build
```

Flags: `--no-blocknotes`, `--no-inlinenotes`, `--no-history`, `--accept-changes` compose
individually; `--clean` is shorthand for all four. `--no-lint` skips the pre-build check.
`--no-wordcount` omits the closing word-count statement.

`--final` is `--clean` plus the submission furniture: the running header carries the
`course` frontmatter field instead of the Created/Edited draft timestamps. It only
changes the header in PDF output — docx and md builds otherwise match `--clean`, and
the script warns when you ask for those.

Output filenames: `resem-<git-hash>[-uncommited]-<profile>.<ext>` in this same folder
(`-annotated` / `-custom` / `-clean` / `-final` depending on flags). These are build artifacts,
not the source of truth — `draft.md` is. Don't treat a generated PDF/DOCX as something
to hand-edit; edit `draft.md` and rebuild.

Requires `pandoc`, `latexmk`, `pdflatex` on PATH for the PDF path. `biber` is no
longer used — citeproc renders the bibliography before LaTeX runs (2026-08-18). No Python venv needed — the scripts use
only the stdlib plus the shared `draftdown` module.

## Known gaps

- `templates/reference_resem.docx` doesn't define custom Word styles for
  Draftnote/Keepnote/CriticInsertion/etc. — the Lua filter tags them, but without
  matching styles in the reference doc they render as plain text in DOCX output.
  Same caveat as RePaper's reference doc. Use `--accept-changes`/`--clean` for a
  DOCX free of that artifact.
- No cover-image title page (RePaper has `frontpage-bg.png`; this project has no
  equivalent asset) — the PDF template uses a typographic cover instead: title,
  subtitle a size down, then author / course -- institution / term.
- The cover takes its two halves from the `title:` and `subtitle:` frontmatter
  fields. Unlike the Philosophy of God template it does **not** split a single
  title at its colon: this paper's title contains markup (`_First Outline_`), and
  the `xstring` package that does the splitting scans character by character and
  chokes on the braces. Set the break point in the frontmatter instead.
