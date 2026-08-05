# Simondon / TT1 Citation-Keying — Verification Report (2026-06-15)

_Findings from a sonnet agent that cross-referenced every `@tt1`-keyed Simondon quote in §3.1 against **both** translations: TT1 = Stiegler, _Technics and Time 1_ (**Stanford 1998, trans. Beardsworth & Collins**) and MEOT = Simondon, _On the Mode of Existence of Technical Objects_ (**Univocal 2017, trans. Malaspina & Rogove**). Extends `simondon-meot-verification-2026-06-14.md`. **No fixes applied to the draft — to be handled properly by Severin.** This report is the worklist._

---

## The problem in one paragraph

§3.1 quotes Simondon's words but routes some quotes through `@tt1` (Stiegler's book, where Stiegler quotes/paraphrases Simondon) and others through `@simondon` (Simondon directly). Three things follow that an examiner would catch: (1) the **same author appears under two keys** with no visible principle; (2) for several **direct quotations of Simondon's sentences the secondary container (TT1) is cited** rather than Simondon — and since the two books use **different translators, the quoted wording silently belongs to Beardsworth, not to the `@simondon` edition**; (3) at least one footnote labels as "Simondon:" a sentence that is actually **Stiegler's paraphrase**, and §4 attributes to **Simondon** a question that is actually **Stiegler's**. The agent sorted, per quote, whose words they are and which edition/page they belong to.

Already-confirmed elsewhere (do not re-verify): the draft's `@simondon` citations at pp. 58, 59, 63, 66–67, 77–78, 78 are correct (Univocal) — see `simondon-meot-verification-2026-06-14.md`.

---

## Full verification table

| # | Quote (short) | On TT1 (Stanford) p.? | Stiegler's words or quoting Simondon? | MEOT (Univocal) p. | Draft wording = Stanford or Univocal? | Recommendation |
|---|---|---|---|---|---|---|
| 1 | "…that for which there is a genesis" | Yes, p. 71 | **Quoting Simondon** (block quote of MEOT pp. 19–20) | **p. 26** | **Stanford** (Univocal: "_of_ which there is genesis") | Re-key `@simondon` p. 26 (swap wording) **or** dual-cite |
| 2 | "[each component] cannot be other than it is" | Yes, p. 72 | **Quoting Simondon** (MEOT p. 21) | **pp. 26–27** | **Stanford** (Univocal: "cannot be _anything_ other than what it is") | Re-key `@simondon` p. 26 (swap wording) **or** dual-cite |
| 3 | "concretization — a becoming proper to organized inorganic matter" | **Phrase not in TT1** | **Author's own gloss** (no quote marks in draft; reads as paraphrase) | n/a | n/a | Keep as paraphrase; optionally widen locator to `@tt1` pp. 68–71. No quote implied. |
| 4 | typology "elements … individuals … ensembles" | Yes, p. 68 ("There are technical elements, individuals, and ensembles") | **Stiegler's paraphrase** of Simondon's scheme | (Univocal Intro p. 15 ff.; Pt I ch. 2 pp. 53–82) | paraphrase | **Keep `@tt1` p. 68.** Fine as paraphrase. |
| 5 | "concretization is effected in series of objects… the perfectly concrete technical object" (`[^concretization-series]`) | Yes, p. 77 | **Stiegler's paraphrase — NOT a Simondon quote** | nearest Simondon: **p. 29** ("This series goes from the abstract to the concrete mode…") | n/a | **Fix misattribution.** Drop the `Simondon:` prefix (present as Stiegler's gloss, `@tt1` p. 77) **or** replace with the real Simondon sentence at `@simondon` p. 29. |
| 6 | "tends toward unity" | Yes, p. 71 ("the technical object tends toward unity") | **Stiegler's own words** | n/a | n/a | **Keep `@tt1` p. 71.** Correct. |
| 7 | "could not the contemporary technical system itself be apprehended as an object, tending toward concretization?" | Yes, pp. 82–83 | **Stiegler's own question** (he then positions himself _against_ Simondon) | n/a | n/a | **Keep `@tt1` pp. 82–83.** Draft already calls it "Stiegler's two-part question." Correct. |
| 8 | "what is the third milieu engendered by contemporary technics?" | Yes, **p. 83** | **Stiegler's own question** (concept "third techno-geographic milieu" is Simondon's, MEOT **p. 69**, but the question is Stiegler's) | concept at p. 69 | n/a | **Keep `@tt1` (p. 83).** BUT fix §4 prose (see below). |

---

## Action items

**Three real fixes + one open decision.**

1. **Quotes 1 & 2 — decide keying (OPEN).** Both are Stiegler quoting Simondon; your wording is Beardsworth's (Stanford), so you cannot just swap the key without swapping the words. Pick one policy and apply to both:
   - **(a) Re-key to `@simondon`** (p. 26 / pp. 26–27) **and** change the quoted wording to the Univocal translation; or
   - **(b) Keep the Stanford wording, mark the prose as "Stiegler quotes Simondon," and dual-cite** ("Simondon, _MEOT_ p. 26, quoted in @tt1 p. 71").
   - _Recommendation:_ **(b)** — more honest given the argument reads Simondon partly through Stiegler, and it preserves the wording you already have. Lower friction.

2. **Quote 5 — fix the `[^concretization-series]` footnote.** It currently reads `Simondon: "concretization is effected in series…" [@tt1, p. 77]`. The sentence is **Stiegler's paraphrase**, not a Simondon quotation. Either present it as Stiegler's summary (drop "Simondon:"), or substitute the actual Simondon line at `@simondon` p. 29.

3. **§4 attribution bug.** §4 says _"Simondon's question had a second half: 'what is the third milieu engendered by contemporary technics?'"_ — it is **Stiegler's** question (TT1 p. 83), not Simondon's. §3.1 already frames it correctly ("Stiegler's second question"). **Change §4's "Simondon's question" → "Stiegler's question."** (The _concept_ of the third milieu is Simondon's — MEOT p. 69 — so you may keep a nod to that, but the question is Stiegler's.)

**No change needed:** quotes 3, 4, 6, 7 (paraphrase or Stiegler's own words; `@tt1` correct).

---

## Cross-references
- `simondon-meot-verification-2026-06-14.md` — confirms the `@simondon` (Univocal) pages already in the draft; notes the turbine-quote fix (`@tt1 p.80` → `@simondon p.58`) you already applied.
- Editions: `@tt1` = Stanford 1998 (Beardsworth & Collins); `@simondon` = Univocal 2017 (Malaspina & Rogove). Different translators — this is the root of the wording mismatch.
- Local TT1 source: `drafts/stiegler-sources/05_Part_I_Technology_and_Anthropology.pdf` (the Simondon chapter, Stanford pp. ~66–83).
- MEOT source: `~/Downloads/On the Mode of Existence of Technical Objects (Univocal) … Anna's Archive.pdf`.
