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

## D. UNRESOLVED — needs the Peterson PDF

The Peterson translation is **not on disk** (searched Downloads, attachments, and
the project tree; `quote-report.md` references it as
`Primary/Schelling_2004_First outline…pdf`, which is gone). These cite a
translator page with no marginal recorded anywhere, so the marginal cannot be
supplied without guessing:

| Current | What it anchors | Note |
|---|---|---|
| `(FO p. 69)` | "no organic nature, no anorganic. No anorganic, no organic" | quote-report says "near SW III [133]" and explicitly defers: "Pin the exact marginal in the Stage D fidelity sweep." **Also flags the trap: this p. 69 is a different passage from the [69] survey line (Peterson p. 6).** |
| `(FO p. 117)` | "sensibility of Nature" | no marginal recorded |
| `(FO p. 118)` | "cease to be its own object" / "lose itself in itself" | no marginal recorded; note the [117–18] span is a *different* passage (Peterson p. 54) |
| `(FO p. 173)` | "a new body is formed as common product" | inside the [246–47] span; exact marginal not pinned |
| `(Ideas, p. 63)` | "Nature becomes a circle which returns into itself" | Ideas is SW I/2, not III; no marginal recorded |
| `(STI, Heath p. 28)` | — | no SW III equivalent recorded |

Three ways forward, per cite: re-acquire the Peterson/Heath PDFs and pin the
marginals; keep the page form with a preserved label
(`[@schelling-fo, Peterson p. 69]` → `(FO, Peterson p. 69)`); or accept the bare
number (`(FO, 69)`).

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
