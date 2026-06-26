# Husserl HUA Citation (§2.1) — Decision & Action Memo (2026-06-16)

_What to do about the miscited retention citation. Action layer; evidence is in the companion `husserl-retention-citation-verification-2026-06-15.md`. Deferred for the next work pass — not yet applied._

---

## The situation (one line)

§2.1 cites the primary/secondary-retention distinction to `[@passlec, HUA 11:72–73, 80–81]` — **wrong pages, wrong source** (Hua XI 72–73/80–81 = formal logic & universals; Hua XI never uses the "primary/secondary retention" terminology). The canonical home is **Hua X §§11–16**.

## What the citation is doing

Very little, argumentatively. It is an **attributive anchor** — it grounds "this is Husserl's distinction" before the paper extends it into tertiary retention. The argument does **not** turn on the passage's wording. So the cost of changing or dropping it is low. (One thing it *does* do: it is the paper's **only direct citation of Husserl's own text** — everywhere else Husserl comes via Derrida's _Origin of Geometry_ or via Stiegler.)

## Options (keeping the current cite is OFF the table)

| Option | Verdict | Cost | Risk at KU Leuven (Husserl Archives) |
|---|---|---|---|
| **A. Replace with Hua X §§11–16** | **Recommended** | One bib entry + one-token cite swap | Lowest — expected, precise, keeps one honest Husserl anchor |
| B. Drop the citation entirely | Acceptable | One deletion | Small but real — leaves a centrally-deployed Husserlian distinction with *no* locator and the paper with *zero* direct Husserl citations |
| C. Keep Hua XI 72–73/80–81 | **No** | — | Active error; signals the text wasn't checked |

## Recommendation: Option A

Replace, don't drop. Two reasons it beats dropping at no extra effort:

1. **Citing by *section* is safe without the PDF.** The blocker noted in the verification report (Hua X not on disk, couldn't verify verbatim) applies only to *page* numbers. `Hua X §§11–16` as the locus of the primary/secondary distinction is settled scholarly consensus — citing it is like citing "CPR, Transcendental Deduction." No retrieval needed to finalize a section-range every phenomenologist knows. (If you later want page numbers, *then* fetch Brough and verify — see fallback.)
2. **It preserves the paper's one direct Husserl-text citation**, which a phenomenology examiner will expect for a distinction the whole tertiary-retention move rests on.

## Steps to execute (Option A)

1. **Add a bib entry** to `repaper-bibliography.bib` (confirm fields against the actual edition; template below):
   ```bibtex
   @book{husserlInternalTime1991,
     title     = {On the Phenomenology of the Consciousness of Internal Time (1893–1917)},
     author    = {Husserl, Edmund},
     translator= {Brough, John Barnett},
     date      = {1991},
     series    = {Edmund Husserl: Collected Works},
     volume    = {4},
     publisher = {Kluwer Academic Publishers},
     location  = {Dordrecht},
     shorthand = {Hua X},
     langid    = {english}
   }
   ```
   (Hua X = Husserliana vol. X (German); the Brough translation is Collected Works vol. IV. Verify the exact series/volume strings against your citation style.)

2. **Swap the in-text cite** in §2.1:
   - From: `[@passlec, HUA 11:72–73, 80–81]`
   - To: `[@husserlInternalTime1991, §§11–16]`  — or, to match the `HUA`-sigla style you used for `@passlec`, `[@husserlInternalTime1991, Hua X §§11–16]`.

3. **(Optional) Keep a *correct* Hua XI cite** if you want the passive-synthesis/association angle as well: `[@passlec, §§17–19]` (Steinbock Eng. pp. 108–126) — **not** 72–73/80–81. Only worth it if the association point earns its place; otherwise leave it out.

## Fallback (Option B — if you'd rather just drop it now)

Delete `[@passlec, HUA 11:72–73, 80–81]`. The in-text "Husserl distinguishes two retentions" + the melody carries the attribution as common knowledge. Leave a `draftnote` so the decision is revisitable:
> `draftnote` HUA cite dropped 2026-06-16 (was miscited Hua XI 72–73/80–81). Distinction is textbook Husserl; if a locator is wanted, use Hua X §§11–16 (see husserl-hua-citation-decision-2026-06-16.md).

## If page-level precision is ever wanted
Retrieve Brough's Hua X (Collected Works IV) — needs a go-ahead per the find-source-via-skill rule — and verify the exact §§/pages for primary memory (retention) vs. secondary memory (recollection) and the melody, around §§11–16.

## Cross-references
- `husserl-retention-citation-verification-2026-06-15.md` — full verbatim evidence for the miscitation and the Hua X locus.
- `simondon-tt1-keying-verification-2026-06-15.md` — the parallel B1 citation worklist.
- Bib state: only one Husserl-authored entry exists (`@passlec` = Hua XI); no Hua X entry yet.
