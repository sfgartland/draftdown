---
id: 202608181600
title: "Open Items after the Reference-System Port (2026-08-18)"
created: 2026-08-18
updated: 2026-08-18
tags: ["#ReMA/coursework/resem-early-reception-of-kant"]
upstream:
  - "[[citation-conversion-plan.md]] the conversion list and its evidence"
  - "[[../CLAUDE.md]] how the classic system and the build work"
---

# Open items after the reference-system port

State at `ba22953`. The port is done and building; these are decisions left to
you, not unfinished work. Ordered by how much they matter.

---

## 1. Word count is 6,074 against a 4,500 target

The outline's `**Target:** ~4,500 words (body + named footnotes)`. You already
ruled ~5,640 acceptable over the hard 5,000 at Stage D (`e295b9e`). Two things
have moved since:

| | words |
|---|---|
| body prose | 5,050 |
| named footnotes | 638 |
| **text total** | **5,688** |
| bibliography | 386 |
| **counted total** | **6,074** |

The bibliography now counts (your instruction), which added 386 at a stroke, and
it grew by ~20 when *Ideas* entered the reference list. Per section:

| § | words |
|---|---|
| §0 Introduction | 680 |
| §1 Speculative physics | 911 |
| §2 Demand for closure | 404 |
| §3a Universal organism | 776 |
| §3b Space and time | 1,511 |
| §4 Conclusion | 1,386 |

§3b and §4 are the two heavy sections, and your own comments already flag both
("this whole discussion is a bit jumbled", "the argumentation needs again to be
much much clearer"). **Decide whether 6,074 is acceptable before cutting** — if
the limit counts the bibliography, the real text budget is ~4,100.

One lever that costs nothing: `SUPPRESSED_CSL_FIELDS` in `generate_draft.py`
drops the series field from the reference list. Measured saving: **16 words**.
Not worth it on its own; noted so you don't go looking for it.

---

## 2. Three citations left hand-typed, each needing a punctuation call

These are not missing data — all three have correct locators. Citeproc would
change the text if converted, so I stopped:

| Citation | Problem | Options |
|---|---|---|
| `(STI, SW III 467–68; Heath p. 104)` | a semicolon splits a pandoc citation into two | drop `; Heath p. 104`, or replace `;` with `,` |
| `(FO, SW III [141]n; the seam exhibited in §3b)` | same | replace `;` with `,`, or move the aside outside the citation |
| `(IO §§3–4, SW III [274]–[276])` | citeproc rewrites `§§3–4` to "secs. 3–4"; no escape prevents it | accept "secs. 3–4", or move `§§3–4` into the prose |

The first one carries two of your open comments — *"What is this reference?"* and
*"Unclear reference, restructure citation, perhaps use a quotation if possible?"*
— so it wants a substantive answer, not just punctuation.

Until they convert, those three are the only canonical references not in the
bibliography's evidence chain. They still *read* correctly.

---

## 3. Converted shorthands are italicised, unconverted ones are not

CSL renders a `classic` short title in italics, so converted cites read
*(FO*, SW III [132]) while the three above read (FO, SW III …) in roman. This is
the correct convention — it matches the *KrV* usage in the Philosophy of God
paper — but the mixture is visible until item 2 is settled.

---

## 4. Two frontmatter values I guessed

```yaml
course: "ReSem -- The Early Reception of Kant"   # inferred from folder + tag
institution: "KU Leuven"                          # certain
```

`course` prints on the cover page **and** in the `--final` running header, so a
wrong value shows twice on the submitted PDF. There is no `term:` field — I
didn't know it and the template treats it as optional; add one if the cover
should carry it.

I also dropped the `Draft: ` prefix from the title when splitting it into
`title:` + `subtitle:`, since `--final` now marks the submission build.

---

## 5. The reference list looks different from your last build

Switching from biblatex to citeproc means the CSL is now Chicago **18th** ed.,
which:

- **drops publisher locations** — "Harvard University Press." not "Cambridge, MA:
  Harvard University Press."
- **drops ISBNs** — previously printed as "isbn: 978-0-674-00769-7"
- **re-cases some titles** — "Philosophies of Nature *After* Schelling"

This is style-correct, not a bug, and it is why the bibliography is only 386
words. Say the word if you want the older look back — it means a different CSL,
and the `classic` patch would need re-applying to it.

---

## 6. Twelve bare marginal back-references, deliberately left alone

`([118])`, `([126])`, `([78]n)`, `([267–68])`, `([117–18], [229–30])` and so on.
Each follows a named work in the same sentence and reads as a continuation
locator. Converting them would add "FO, " twelve times to a paper already over
budget, for no gain in clarity. `(STI 341)` is the same case — converting it
would silently add "SW III" to the text.

---

## 7. Housekeeping

- **`resem-*-clean.md` and `resem-*.docx` are not gitignored**, though `*.pdf`
  is (`.gitignore:24`). They accumulate in `git status` as untracked noise. One
  line in `.gitignore` fixes it.
- **Stale-buffer overwrites have now happened twice** (`e02686d`, and again
  today, repaired in `ba22953`). Both times an editor buffer predating the last
  commit was saved over `draft.md`. The reliable check is a diff against HEAD on
  citation and comment counts, which is what caught and scoped today's. Closing
  the buffer before a session, or telling me to hold, avoids it.

---

## Not open — settled and verified

- All 41 canonical references except the three in item 2 are real citations.
- All five Schelling primary texts plus Kant reach the bibliography.
- The six locators that had no recorded marginal are resolved against the
  Peterson / Heath / Harris–Heath PDFs (`~/zotfile/…/Primary/`), with the
  evidence and three gotchas recorded in [[citation-conversion-plan.md]] §D —
  including that `(Ideas, p. 63)` had been citing a **PDF page, not a book page**.
- 108 inline `?`-comments intact; none has been deleted at any point.
