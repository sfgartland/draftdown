---
id: 202607021940
title: "Cut Plan: 7,890 → budget (options A/B/C)"
created: 2026-07-02
updated: 2026-07-02
tags: ["#ReMA/coursework/resem-early-reception-of-kant"]
upstream:
  - "[[draft.md]] the draft being cut"
  - "[[work-reports/revision-plan-2.md]] round-2 plan (Task Q failed its budget)"
  - "[[work-reports/argument-audit.md]] audit whose repairs this plan reserves words for"
---

# Cut Plan — from 7,890 words

## Corrected arithmetic (2026-07-02)

`wordcount_toc.py` had a counting bug (fixed, commit `996d76e`): adjacent
inline `?`-comments mispaired backticks and swallowed real prose, so every
recent count of this draft was **low by ~660 words**. Corrected numbers:

| | old script | corrected |
|---|---|---|
| pre-round-2 baseline (`a069ffc`) | 5,847 | 5,837 |
| current draft | 7,226 | **7,890** |
| round-2 net addition | ~1,400 | **~2,050** |
| overrun vs 4,500 target | ~2,700 | **~3,390 (43%)** |

Corrected section sizes (body ¶ figures measured individually; footnotes
counted in the section where defined): §0 786 · §1 1,626 · §2 461 ·
§3a 592 · §3b 990 · §3c 1,133 · §4 1,584 · §5 718.

**Repair reserve: +150.** The [[work-reports/argument-audit.md]] findings
1, 2, 3, 6, 8 need ~125–150 words of additions; every option below already
prices this in.

---

## The ledger

### Tier 1 — ornaments and repetition (≈ −580; no argumentative cost)

| item | now | after | saves |
|---|---|---|---|
| [^prize] cut (Meillassoux, R9a parked as cut) | 76 | 0 | 76 |
| [^chora] cut (Platonic ancestry, already halved) | 75 | 0 | 75 |
| [^organon] cut (organon-inversion, already halved) | 54 | 0 | 54 |
| [^garcia] → bare citation | 77 | 15 | 62 |
| [^homology] compress to the guard-sentence | 84 | 40 | 44 |
| §5 1830-lectures ¶ cut (R9c parked as cut) | 77 | 0 | 77 |
| §0 roadmap ¶ compress | 165 | 100 | 65 |
| §0 opening ¶ trim | 189 | 150 | 39 |
| §5 result-¶ trim | 319 | 270 | 49 |
| §5 open-questions ¶ trim | 194 | 155 | 39 |

### Tier 2 — compression (≈ −1,150; cost: density rises, no content lost)

Per-paragraph targets (now → after): §0 thesis 179→135, Grant 127→108;
§1 speculative-physics 196→150, which-transcendental 139→112, camps
176→130, against-both 253→175; [^substantive] 160→80, [^critical] 146→95,
[^potency] 106→75, [^foerster] 86→70; §2 −31 across three ¶s; §3a
tempting-closure 202→155, misc −20; §3b twofold 169→140, identification
197→155, crossing 293→230, elementary 176→145; §3c opening 132→110,
chemical 195→155, duplicity 224→165, real-consuming 109→85,
returns-to-space 148→110; §4 two-modes 183→150, exact-regional 109→92,
slide 246→195, retreat 135→112, Beiser 316→245, decisive 174→148, eternity
120→90; §5 never-merge 128→110.

**Tiers 1+2 together: ≈ −1,730 → lands at ≈ 6,310 (with repair reserve).**

### Tier 3 — strands (structural; each priced with its cost)

| # | strand | saves | argumentative cost |
|---|---|---|---|
| S3 | Sturma / empirical-realism thread (§1 ¶; keep one payoff clause) | ~80 | LOW-MED. §3c's "forms of intuition, not categories" sentence loses its §1 anchor — keep the one-clause version there. |
| S6 | three-senses-of-"regional" apparatus (§1 ¶ + §4 recap ¶ → one sentence each) | ~85 | MED-LOW. The slide-diagnosis ("first sense to the third") must be restated in a single sentence; loses the concessive structure (spatial sense conceded). |
| S4 | seam exhibit in §3b (the [269]+[141]n pair; §5 keeps [141]n) | ~80 | MED-LOW. Loses "the wobble is evidence" where it does forward work; §5 still documents the TP-side dependency. Respects the never-cite-[269]-alone rule by cutting [269] entirely. |
| S2 | positioning apparatus: biocentrist roster + quadrant placement + KU §67 anti-cliché + Barton | ~210 | MED. Undoes Task J1's "on Grant's own map" self-location and the anti-cliché differentiation; Barton's loss simplifies §4 (Beiser alone suffices as the subordination pole — see audit finding 12). |
| S9 | footnote armor: [^spinoza] + [^realism] | ~236 | MED. Two referee-defenses go: "what is the ground, if neither substance nor mind?" and "why is this not transcendental realism?" Halving both instead saves ~120 at half the risk. |
| S5 | magnetism/gravity ¶ (§3b) | ~125 | MED. Loses the crossing-in-matter exhibit and the "first becomes distinguishable" emergence-operator; §4's "already in the forces" needs a relocated clause (+20, priced in). |
| S7 | eternity-objection ¶ (§4) | ~90 | MED. An obvious objection from the IO text goes unanswered — a reader who knows [322] will raise it. Cut last. |
| S1 | modal argument ([^regulative] + §4 modal edge + §5 discursive-seam sentence) | ~275 | HIGH. Round 2's showpiece: the argued backing for potency-not-potentiality goes, and [^regulative] also carries the §73 hylozoism defense — keep one sentence of that in [^critical] (+25, priced in). Cut only if 4,500 is hard. |

---

## Options

### Option A — hit ~4,500–4,650 (hard-limit scenario)
Tiers 1+2 + **all strands S1–S9** + deeper second-pass trims on §0, §2,
§3b-crossing, §5-result (~−300 more). What survives is the lean core arc:
regress → whole-first principle → two senses of organic → forces construct
space/time → chiasm → chemical-first intussusception → two modes →
reversal → co-constitution. What is lost: the modal argument, the
map-positioning, Sturma, the seam exhibit, the magnetism illustration, the
eternity pre-emption, and most footnote armor. A legitimate, tight seminar
paper — but it undoes three of round 2's four goals in their argued form
(they survive as assertions with citations).

### Option B — ~5,400–5,600 (if ~20% tolerance exists)
Tiers 1+2 + S3, S6, S4 + **one** of the two big strands (S2 positioning
_or_ S1 modal — keep the other) + S9 at half depth. My ordering: sacrifice
S2 (positioning) and keep S1 (modal): the modal argument does argumentative
work; the positioning does rhetorical work. Keeps the eternity ¶ and the
magnetism ¶.

### Option C — ~6,300 (soft limit / "submit long")
Tiers 1+2 only. Nothing argued is lost; the paper reads denser. Still 40%
over the stated 4,500 — only viable if the target was self-imposed rather
than a course requirement.

**Recommendation.** B, with the S1-kept variant, _if_ the course allows
~5,500. If 4,500 is hard, A — with the strand order S3 → S6 → S4 → S2 →
S9 → S5 → S1 → S7, stopping when the count lands.

## Decisions needed

1. **What is the real hard limit?** (The outline's "~4,500" — course
   requirement or self-imposed?)
2. Option A / B / C (or a limit for me to cut to).
3. If B: confirm sacrificing S2 (positioning) rather than S1 (modal).
4. Whether the audit's +150 repair reserve is spent (recommended) or the
   repairs are skipped to save the words.
