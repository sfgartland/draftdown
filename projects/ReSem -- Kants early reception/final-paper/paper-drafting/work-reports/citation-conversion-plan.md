---
id: 202608181430
title: "Citation Conversion Plan: hand-typed canonical refs to `classic` citations"
created: 2026-08-18
updated: 2026-08-18
tags: ["#ReMA/coursework/resem-early-reception-of-kant"]
upstream:
  - "[[quote-report.md]] the verified SW-marginal / Peterson-page concordance this plan resolves against"
---

# Citation conversion plan

The build now supports CSL `classic` citations (see `CLAUDE.md` → "Canonical
works"). This is the list of `draft.md` edits that would put the paper's ~59
hand-typed canonical references through citeproc. **Not yet applied.**

Why it matters beyond tidiness: the five Schelling primary texts are in
`references.bib` but cited zero times with `[@key]`, so **none of them appear in
the built bibliography.** Verified against `resem-e295b9e-clean.pdf`, whose
reference list runs Allison → Sturma with no Schelling entry at all.

Conventions settled before this plan (see `CLAUDE.md`):

- `SW` stays a **locator**, never a key: `[@schelling-fo, SW III [229--30]]`.
- Translator-page cites convert to **SW marginals**, for one uniform scheme.
- Rendered output is byte-identical to the current hand-typed text, so none of
  these edits changes a word of the paper as read.

---

## A. Direct — marginal already present, mechanical

Each `(WORK, SW III [N])` becomes `[@key, SW III [N]]`. Note the en-dashes in
locators must be written `--` in the source.

| Current | Becomes |
|---|---|
| `(FO, SW III [69])` | `[@schelling-fo, SW III [69]]` |
| `(FO, SW III [74])` | `[@schelling-fo, SW III [74]]` |
| `(FO, SW III [78]n)` | `[@schelling-fo, SW III [78]n]` |
| `(FO, SW III [91–92]n)` | `[@schelling-fo, SW III [91--92]n]` |
| `(FO, SW III [117–18])` | `[@schelling-fo, SW III [117--18]]` |
| `(FO, SW III [118])` | `[@schelling-fo, SW III [118]]` |
| `(FO, SW III [126])` | `[@schelling-fo, SW III [126]]` |
| `(FO, SW III [141])` | `[@schelling-fo, SW III [141]]` |
| `(FO, SW III [141]n)` | `[@schelling-fo, SW III [141]n]` |
| `(FO, SW III [159–60])` | `[@schelling-fo, SW III [159--60]]` |
| `(FO, SW III [172–73])` | `[@schelling-fo, SW III [172--73]]` |
| `(FO, SW III [180])` | `[@schelling-fo, SW III [180]]` |
| `(FO, SW III [229–30])` ×2 | `[@schelling-fo, SW III [229--30]]` |
| `(FO, SW III [257])` | `[@schelling-fo, SW III [257]]` |
| `(FO, SW III [265]–[270])` | `[@schelling-fo, SW III [265]--[270]]` |
| `(FO, SW III [267–68])` | `[@schelling-fo, SW III [267--68]]` |
| `(FO, SW III [269])` | `[@schelling-fo, SW III [269]]` |
| `(FO [81])` | `[@schelling-fo, SW III [81]]` |
| `(FO [257])` | `[@schelling-fo, SW III [257]]` |
| `(IO, SW III [275])` | `[@schelling-io, SW III [275]]` |
| `(IO, SW III [276])` | `[@schelling-io, SW III [276]]` |
| `(IO, SW III [277])` | `[@schelling-io, SW III [277]]` |
| `(IO, SW III [307])` | `[@schelling-io, SW III [307]]` |
| `(IO, SW III [322])` | `[@schelling-io, SW III [322]]` |
| `(IO §§3–4, SW III [274]–[276])` | `[@schelling-io, §§3--4, SW III [274]--[276]]` |
| `(STI, SW III 330–31)` | `[@schelling-sti, SW III 330--31]` |
| `(STI, SW III 341)` | `[@schelling-sti, SW III 341]` |
| `(STI, SW III 468–69)` | `[@schelling-sti, SW III 468--69]` |

## B. Resolved from `quote-report.md` — page cite converts to a verified marginal

| Current | Becomes | Warrant |
|---|---|---|
| `(FO p. 37n)` | `[@schelling-fo, SW III [104]n]` | quote-report: "epigenesis/preformation **FO p. 37n (SW III [104]n)** ✓" |
| `(FO pp. 172–74)` | `[@schelling-fo, SW III [246--47]]` | quote-report: "the pp. 172–74 material ([246–47])" |
| `(FO p. 183, SW III [261])` | `[@schelling-fo, SW III [261]]` | already paired; the Peterson page is redundant |

## C. Standalone `SW III` — needs a work attached (locator-only convention)

Proposed attributions, each defensible but worth your confirmation:

| Current | Proposed | Reasoning |
|---|---|---|
| `(SW III 288)` / `(SW III, 288)` | `[@schelling-io, SW III [288]]` | quote-report pairs "pure identity SW III [288] (Peterson p. 204)"; [288] sits in the IO's marginal range, adjacent to the [289] whirlpool passage the report labels "IO" |
| `(SW III 332–3)` | `[@schelling-sti, SW III 332--33]` | Gardner quotes it as Schelling's charge against Fichte; SW III 330–31 is already labelled STI in the draft |
| `(SW III 467–69)` | `[@schelling-sti, SW III 467--69]` | quote-report: "STI, SW III [468–69]; Heath pp. 104–05" |

## D. RESOLVED 2026-08-18 against the primary PDFs

The Peterson, Heath and Harris/Heath PDFs were located under `~/zotfile/` (the
earlier search only covered Downloads, attachments and the project tree, so it
missed them):

- FO — `~/zotfile/Uniemner/KU Leuven/Kant's early reception - ReSem/Block 2 (Spring 2026)/For Final Paper/Primary/Schelling_2004_First outline of a system of the philosophy of nature.pdf` (`schellingFirstOutlineSystem2004a`, 300 pp.)
- STI — same folder, `Schelling_1978_System of transcendental idealism (1800).pdf` (`schelling1978system`, 290 pp.)
- Ideas — `~/Downloads/Ideas for a philosophy of nature… 1989 … Anna's Archive.pdf` (Harris & Heath; **image-only, no text layer**)

Method for the FO: `pdftotext -layout`, then for each quoted passage the nearest
*preceding* `[NNN]` marginal, since Peterson prints the marginal where the SW page
begins. Printed page = PDF page − 34, an offset that held for all four passages
and confirms each is the right passage.

| Was | Now | Evidence |
|---|---|---|
| `(FO p. 69)` | `[@schelling-fo, SW III [132]]` | "no organic nature, no anorganic" sits between [132] and [133] — so [132], not the [133] the quote report guessed |
| `(FO p. 117)` | `[@schelling-fo, SW III [183]]` | "sensibility does not belong exclusively to organic nature" between [183] and [184] |
| `(FO p. 118)` | `[@schelling-fo, SW III [183]]` | "cease to be its own object … lose itself in itself" also in [183] |
| `(FO p. 173)` | `[@schelling-fo, SW III [247]]` | "a new body is formed as common product" between [247] and [248] |
| `(Ideas, p. 63)` | `[@schelling-ideas, p. 40]` | **was citing a PDF page, not a book page** — see below |
| `(STI, Heath p. 28)` | `[@schelling-sti, SW III 369--71]` | Heath's running head prints the SW III span per page |

Three findings worth recording:

1. **`(Ideas, p. 63)` was wrong.** It cited the page of a PDF copy, not the book:
   `quote-report.md`'s legend says its Ideas locators are "the page of *this PDF
   copy* (form-feed count)", and that provenance leaked into the draft. PDF page
   63 is printed page **40**, read directly off the page image. Now `(Ideas, 40)`.
2. **Heath's SW numbers extract with a corrupted leading digit.** The running-head
   `3` comes out as `8` on recto pages: p. 28 shows `[869-71]`, p. 25 `[866-67]`,
   p. 20 `[859-60]`. Verso pages are clean (`[355-57]`, `[394-96]`). The true
   values interpolate exactly against the known anchors (Heath p. 104 = [467-68],
   p. 135 = [506-7], p. 142 = [515-16]), so Heath p. 28 = SW III 369–71. **Don't
   trust a `pdftotext` reading of these heads without the cross-check.**
3. **"one identical occupation of space" occurs twice** — printed p. 173 (SW III
   [246]) and printed p. 183 (SW III [261]). The draft cites p. 183, so `[261]`
   is right; a global text search finds the p. 173 one first.

Citeproc strips a bare `p.` label, so `[@schelling-ideas, p. 40]` renders
`(Ideas, 40)`. No escape preserves it (`{p. 40}`, `p.\ 40` both fail); only a
word prefix does, e.g. `Harris and Heath p. 40`.

## E. Leave alone

- `(FO forces / STI self-activity)` ×2 — prose shorthand, not a citation.
- The ~12 bare marginal back-references — `([118])`, `([126])`, `([78]n)`,
  `([267–68])`, `([117–18], [229–30])`, etc. Each follows a named work in the
  same sentence and reads as a continuation locator. Converting them would add
  "FO, " twelve times to a paper already over budget, for no gain in clarity.
- `(STI 341)` — bare; same passage as `(STI, SW III 341)`, so converting it
  would render `(STI, SW III 341)` and silently add "SW III" to the text.
  Convert only if you want the two occurrences uniform.

## F. Frontmatter and tail changes

```yaml
bibliography: references.json     # was references.bib
nocite: "[@schelling-sw]"         # SW is only ever a locator; this puts it in the list
title: "The Transcendental as Condition of Determinacy"
subtitle: "Schelling's Two Sciences in the _First Outline_"
course: "..."                     # cover page + --final running header
institution: "KU Leuven"
term: "..."
```

The title splits into `title:` + `subtitle:` because the cover sets the second
half a size down, and the LaTeX-side colon split cannot handle the `_First
Outline_` markup (see `CLAUDE.md` → Known gaps).

At the end of the file:

```markdown
`\newpage`{=latex}

# Bibliography

::: {#refs}
:::
```
