---
id: 202608182100
title: "Revision Plan 4: the 2026-08-18 comment pass — cuts, de-duplication, and the flagged-paragraph rebuilds"
created: 2026-08-18
updated: 2026-08-18
tags: ["#ReMA/coursework/resem-early-reception-of-kant"]
upstream:
  - "[[../draft.md]] at d375c15 — the commented draft this plan revises"
  - "[[comment-review-2026-08-18.md]] every comment's disposition; this plan executes the accepted ones"
  - "[[flow-analysis-2026-08-18.md]] sentence maps of all flagged paragraphs incl. the full conclusion; the duplication inventory (#1–#13)"
  - "[[open-items-2026-08-18.md]] budget state and the three hand-typed citations"
  - "[[quote-report.md]] every quote's verification"
---

# Revision Plan 4 — the comment-pass execution

**Goal:** resolve the 2026-08-18 full-draft comment pass: the three global
draftnotes, the duplication inventory, the flagged-paragraph rebuilds, and
the conclusion cut package — leaving the draft at roughly 5,750–5,850
counted words with every accepted comment applied and deleted.

## Protocol (supersedes revision-plan-3's conventions where they differ)

- **Propose → discuss → apply, one item at a time.** No batch execution of
  this plan without per-task user rulings. Tasks below are sized to one
  discussion round each.
- **Checkpoint-commit before each editing task.** Commit only when told.
- **No `— HANDLED` markers** (convention since 2026-08-10): once an edit is
  agreed and applied, its `? comment` is deleted outright — git is the
  record. Pure-praise comments are deleted when their host sentence is
  touched, or in T8.
- Voice: match the draft's academic register; italics with underscores;
  never ascribe intuition/representation/feeling to nature ("universal
  sensibility" only verbatim, hedged as in §3a); antithesis "X, not Y"
  rationed.
- Quotes only from quote-report.md; any new quote (the §0 either/or
  candidate) gets verified against the PDF before it enters the draft.
- **Cut prose routing (user directive 2026-08-19):** reusable prose →
  `work-reports/parked-prose.md` (entry: where it lived, why cut, future
  use); everything removed also logged in the cycle's cut-material file.
- Wordcount after every task:
  `cd scripts && source .venv/bin/activate && python wordcount_toc.py "<draft path>"`.
- Lint + `--format md --clean` build at T8; full PDF build at the end.

## The three gates (rule before their tasks run)

### R1 — the possibility/actuality thread — **RULED OUT 2026-08-19**

Consequences now fixed: cut formula + seam (−50); counterparts-¶ gloss
rewritten as the plain statement of the two dependencies; "This is why"
re-wired to the dependencies; NO finitude additions in §3b/conclusion;
[^regulative]'s §76 corollary loses its harvest — supports the Stage-E trim.
The two dependencies themselves stay (thesis-level, not gated).

<details original gate follows>

### R1 — the possibility/actuality thread (gates T2's finitude clause and T7's merge shape)

History, for a ruling with eyes open: revision-plan-3 (2026-07-07) ruled
"possible/actual apparatus **goes**" (keeping only being-is-act); the
round-2 revision (5f61a14) brought the formula back; the merge cycle
(e94f888, 2026-08-13) ratified it into §4, and the architecture memo the
same day wired it into the ideal/real semantics defense; your comment pass
(08-17/18) praised it ("quite fire") and asked to develop the discursivity
idea; on 08-18 you proposed cutting it.

Fixed regardless of the ruling: **both dependencies stay** ([141]n and
Gardner p. 280) — dependency 2 *is* possibility/actuality in substance, and
without it co-constitution collapses into one-directional dependence,
contradicting §0's thesis statement. ¶2's modal material (epigenesis,
being-is-act, modality-is-reflective) also stays — it works locally.

- **R1-in (thread kept):** keep formula + seam; cut the counterparts-¶
  gloss-sentence (inventory #8); add the finitude clause in §3b ¶4
  ("determined and measured" = rendered finite) and one harvest sentence at
  the seam. Net ≈ −20 vs current.
- **R1-out (thread cut):** cut formula + seam (−50); rewrite the
  counterparts-¶ gloss as the plain statement of the two dependencies;
  re-wire "This is why" to the dependencies; skip the finitude additions.
  Net ≈ −70 vs current. Leaner paper, shallower answer to "why can two
  sciences never merge."

### R2 — the trio — **RULED IN 2026-08-19** (intussusception: wholesale)

**Flags all ruled 2026-08-19, as recommended:** 1 wholesale · 2 yes · 3 yes
· 4 yes · 5 [^substantive] wholesale + Allison clause · 6 circularity gone
· 7 Kant compressed into [^regulative] · 8 Stage-E footnote batch all ·
9 no translator note.

### R2 — the trio (gates T1, parts of T2)

Gravity promoted to the ¶5 lead with the organic-self-relation link
(floor-compliant per section-3b-brief: [159] ensouling ground, gravity
itself non-organic; [269] binding); intussusception cut (⚑ sub-ruling:
footnote-of-intent ~35 w, or wholesale to cut-material); [^indifference]
relocated to the gravity movement (Berger's worry and his binds-concession
co-sited); §4 architecture kept, isolation fixed by signposting.

### R3 — the word limit (gates nothing here, but decides whether a Stage-E cut plan follows)

Projected landing ~5,750–5,850 counted (incl. bibliography). If the
assignment limit is 5,000 including bibliography, a further ~750-word cut
stage is needed beyond this plan — different conversation, per open-items
item 1.

---

## Tasks

> **Execution status 2026-08-19:** T0–T8 executed (commits `6f2b7af` T1,
> `146846b` T2, `3e2c3a9` T3, `d15f411` T4, `fe3ede3` T5, `e40a1fc`
> T6+T7+roadmap); T9 zettels created (4 in `main/`). Two Opus adversary
> passes launched over the full edit surface; their verified findings are
> applied on top. Remaining reserves if further cutting is wanted: Sturma
> (§0 ¶1, ~−50 + bib), the [269] quote's analogy half (~−25), §0 ¶2
> compression (§0 grew to 751 in this pass).

### T0 — checkpoint
- [ ] Checkpoint-commit the current state; baseline wordcount + lint.

### T1 — §3/§3a: the trio execution (R2) — net ≈ −105 to −140
- [ ] Cut the intussusception ¶ (−108) per the ⚑ sub-ruling
      (footnote-of-intent +~35, or wholesale; prose to cut-material-3.md).
- [ ] Relocate [^indifference] content to §3b's gravity movement (T2 lands
      it); drop its chemical-cancellation anchor; keep natura-naturans +
      [257] internal-opposition + Berger p. 95 concession. Fixes the broken
      quote (`object t"to itself"`) by rewrite.
- [ ] §3a ¶4 repairs: "Grant *requires*" → "is the shape Grant's charge
      fits"; expand the elliptical ending into the two-step (no outside →
      nothing unassimilated → the series totalizes).
- [ ] Move the term-fixing sentence up; fuse with ¶4's two-senses
      distinction (inventory #9, −15). ⚑ Sub-ruling: prose terms (universal
      organism / organic self-relation / finite organism) confirmed over
      subscripts — NB revision-plan-3 §4 ruled subscripts in but they were
      never executed; this re-reverses an unexecuted ruling.
- [ ] Add the explicit sentence: the self-construction of matter is organic
      in the *formal-structure* sense (the embedded draftnote's question,
      answered affirmatively), where Grant's Potenz-concession is cashed.
- [ ] 1–2 bridge sentences between the §3 heading and 3a (+30).
- [ ] [229–30] de-dup (inventory #1): §1 paraphrases, §3a keeps the quote
      (−12; the §1 edit itself runs in T5).
- [ ] ¶2 gets one what-the-organism-is gloss before the [183] pair (+15).
- [ ] **Refinements from the §3a flow map (2026-08-18):**
      ¶1/¶2 signposted as the two halves of the symmetric dependence
      ("from the anorganic side... / from the organic side...") — fixes the
      asymmetric-conclusion gap behind the "strictly accurate?" comment and
      ¶2's direction-equivocating opener. ¶5 S1's "as intussusception
      showed" re-anchored promissorily ("§3b exhibits it in matter's most
      elementary forces") — the replacement instances arrive only in §3b,
      so the reference must point forward. ¶5 S4 drops its §3b
      forward-guard clause (#18, fifth instance of the correspondence
      floor, −15). ¶5 S5 splits: common-ground clause stays, gravity-binds
      concession to §3b (−15 here, already in T2's +35). ¶6: cut the
      verbatim pre-claim of §3b's conclusion (#17, −15) — the T3
      hypothesis-sentence replaces it, conditional not assertoric.
      ⚑ Optional: one clause marking ¶2's "cease to be its own object" as
      the first self-objectification moment, prefiguring [257] (+8).

### T2 — §3b rebuild — net ≈ −60 to −90 (R1-in: −10 to −40)
- [ ] ¶1: "fixed in §1" → "established in §1"; merge the "space and time --
      space and time at least" repetition; end on a pointer to the twofold
      derivation instead of front-running it. **Flow-map refinements
      (2026-08-18):** compress S1's 30-word re-pose of §3a's question to
      ~15 (#19); drop the substantive-sense qualifier from S2 (invoked
      twice in the paragraph — S6 keeps it, −7); flip S3's "whose... and
      status" to match S4/S5's answer order; ⚑ optional: soften S7's final
      clause so the guard stops asserting ¶4's correspondence payoff
      (payoff-leakage principle: forward references raise the question or
      hypothesis, never the result).
- [ ] ¶2: swap the last two sentences (datelessness before the
      crossing-pointer, handoff last). Zero cost.
- [ ] ¶4: split at the movement boundaries (chiasm S2–S4 / valence S5–S6 /
      guards S7–S9); rewrite S1 per the immanence correction (the crossing
      is nature's own; the derivation is access); cut one floor statement
      (inventory #3, −20); R1-in: attach the finitude clause to S4 (+20).
- [ ] ¶5 gravity-first rebuild: order = third force [267–68] → binding
      [269] (keep the intellectual-world half of the quote) →
      ground/appearance glossed (magnetism : gravity = nonobjective ground
      : real appearance) → "ideal and real given together" as thesis-line →
      one merged receptivity movement (S2+S8, inventory #4, −25; no [257]
      pre-use, inventory #5) → Berger indifference + binds material (from
      T1, +35) → the seam with its forward-pointer, + the new
      organic-self-relation link sentence (+30).
- [ ] ¶6: signpost the terminology at the definition ("call these the
      operative and the transparent modes"); move the "documented above"
      sentence after the organ argument (or repoint forward); optional
      split at the Grant-inversion.

### T3 — operative/transparent threading + the organic↔transcendental spine — net ≈ +50 to +70
- [ ] §4 ¶1 reorder: the two-senses distinction *before* the concession;
      reminder appositions at the first §4 uses of transparent/operative;
      split the overloaded organization-concession sentence; name the two
      senses at the back-reference.
- [ ] **The organic↔transcendental thread, stated at four sites** (the
      user's tighten-the-tie note; the claim is currently only in
      fragments — §3b ¶5's ending, ¶6's individuation clause, [^potency],
      the conclusion's recap — never as one sentence). The claim, both
      directions: only a self-organizing nature can be its own condition
      (organicism grounds the thesis's possibility); the organic structure
      is formal, not vital (the transcendental disciplines the organicism).
      1. §1 ¶4 (rebuilt): the why-sentence after "organicist... in the
         potency sense" (+20) — this is the *emphasis* the user's §1
         comment asks for, compatible with the Stage-E Kant compression.
      2. §3a handoff: question → hypothesis ("if the forms too prove
         products of self-organization, self-relation and transcendental
         condition are one structure at different potencies") (+18).
      3. §3b ¶6: one clause at the individuation sentence closing the
         loop — the function's self-relational structure IS §3a's organic
         self-relation in its form-articulating office; STI-frame
         attributed, structural only (no cognition ascribed to nature)
         (+12).
      4. §4 ¶1: the existing valence sentence is the cash-out; #14's
         de-dup makes it the sole full statement.
- [ ] ⚑ Optional fifth site (+20): §0/§1 problem-development sentence —
      all four interlocutors position the transcendental relative to the
      organic (Grant anti-biocentrism, Beiser's organic powers, Barton's
      organism-conditions, Berger's anti-organicism); the dispute's return
      to the organism is no accident. Lands with T4 if ruled in.

### T4 — §0 — net ≈ +15
- [ ] Reframe the two-sciences question: Schelling affirms both sciences;
      the question is the standing of each — candidate quote: the STI
      Introduction's either/or passage (⚑ verify locator against the Heath
      PDF first; must not spoil the 330–31 bookend).
- [ ] P2: unpack the Barton and Berger sentences slightly (adversary F1
      attribution preserved: topical claim only); label Berger
      *anti-organicist* here (+10).
- [ ] P3: add the anti-Barton clause ("its topic determinacy as such, not
      organismality", +12); resharpen the "which is everywhere in nature"
      tail; soften "deliberately inverted" → "inverting Beiser's term".
- [ ] P4 roadmap: rewrite as a developed movement, same content (±0).
      **Sequencing note:** this sub-item runs AFTER T5–T7 — the roadmap
      must mirror the rebuilt sections (§1's regionality-closer, the
      hypothesis-handoff), so it is written last even though it lives in
      §0. The ⚑ fifth-site organic sentence lands at ¶2's end, after
      Berger, if ruled in.
- [ ] Fichte clause stays (ruled).

### T5 — §1 — net ≈ −40 to −65
- [ ] Cut the ¶1 hinge sentence (¶2's "But *which* transcendental?" does
      the job, −15).
- [ ] ¶2 reflow: definition before label; gloss "substantive"
      ("ontologically committal — a claim about the constitution of the
      real"); cut the ¶2 self-summary closing sentence (−20); add the
      bound-only-through-the-transcendental clause your comment asked for
      (+10).
- [ ] ¶3: split the overloaded Grant sentence; modest Beiser clarification.
- [ ] ¶4: cut the opening appositive (inventory #7, −14); split the
      cliché/Kant-direction sentence; two-sentence Kant-reversal unpack
      (+15); [229–30] → paraphrase (T1's de-dup); emphasize the organicism
      claim as the paper's spine (one clause).
- [ ] [^foerster]: gloss "parallelism" inline (+8).
- [ ] ⚑ [^substantive]: trim (−25) or cut the De Boer half (−45) — user's
      call.

### T6 — §2 — net ≈ −10 to +10
- [ ] Rebuild the §1→§2 transition sentence.
- [ ] ¶1: "appear" → "come to be"; "most elementary expressions" →
      Schelling's "stages of the dynamical process" + locator (⚑ verify
      locator in quote-report/PDF).
- [ ] ¶3 rebuild: fix the "two demands" frame; open from ¶2's established
      endlessness (inventory #6, −15); enumeration argument on the [276]
      standard (science = systematic connection; infinity forecloses
      completing the inventory); intuitive-intellect parenthesis → own
      sentence with the never-intuiting guard; direction recast as the
      appearance of whole-priority; tighten the handoff.

### T7 — conclusion — net ≈ −220 to −285 (R1-out) / −170 to −235 (R1-in)
- [ ] ¶2: connective clause in the epigenesis sentence; compress the
      no-senior-partner guard (inventory #10, −15); move [^origination]'s
      anchor to the datelessness sentence (inventory #12) + gloss
      "dateless"; land the Grant-vs-Beiser sharpening line at S2.
- [ ] ¶3: tighten the dilemma sentence only — the paragraph is otherwise
      the paper's cleanest.
- [ ] Result-¶: anchor "not competitors" to master/servant + ground/grounded
      vocabulary; fuse S4+S5, trim "and each dependency is documented";
      dependency 1: paraphrase [141]n + cross-ref §3b (inventory #2, −27),
      gloss "synthetic proof"; dependency 2: keep whole, gloss
      "requirements of ideality" (+12 total glosses).
- [ ] Merge result-¶ + counterparts-¶ per R1: formula-vs-gloss choice
      (inventory #8, −20), re-wire "This is why" if R1-out; compress the
      verdicts' Grant half (inventory #13, −8); the naming sentence becomes
      the paper's final sentence.
- [ ] Cut the open-questions-¶ wholesale, **no final-line rescue**
      (inventory #11; ¶3 S4 is the canonical statement) (−126).
      ⚑ Sub-ruling: circularity as a one-clause footnote (+30) or gone.
- [ ] R1-in only: the seam keeps one harvest sentence tying discursivity to
      the finitude nature produces, attributed via the STI potency frame
      (+25).

### T8 — mechanical pass + verification — net ≈ +10
- [ ] The three hand-typed citations (open-items item 2): drop "; Heath
      p. 104"; [141]n aside outside the citation (likely dissolved by T7's
      de-dup anyway); "§§3–4" into prose.
- [ ] "(KU §67, 5:378–79)" → prose §-reference + `[@kant2000, 5:378--79]`;
      test build to check citeproc's § handling.
- [ ] "FO p. 173" → SW III [247] (if the footnote survives T1 in any form).
- [ ] First-use glosses: "(FO)" in §0, "_Introduction to the Outline_ (IO)"
      in §1; mark "self-consumption" as coinage at §3a.
- [ ] Double space in §3b ¶5; sweep remaining praise-comments; ⚑ optional
      one-line translator-convention note for Peterson's capitals.
- [ ] Full build (`--format pdf`), lint, wordcount; log the outcome.

### T9 — zettels + parking
- [ ] `zk nmain`: contraction/time/organism (your parked note); species–
      individual/Aristotle; intellectual-intuition-without-divine-cognition
      (+ the intussusception locality-contrast if cut wholesale in T1).
- [ ] Update cut-material-3/4.md with everything removed.

## Budget ledger (vs 6,074 counted at d375c15)

| Source | R1-out | R1-in |
|---|---|---|
| Duplication inventory #1–#13 | −200 | −180 |
| Intussusception (T1) | −108 (+35 if footnote) | same |
| Open-questions-¶ (T7) | −126 (+30 if footnote) | same |
| Result/counterparts merge extras (T7) | −45 | −45 |
| Formula + seam | −50 | 0 |
| Additions (glosses, bridges, gravity link, unpacks) | +205 | +255 |
| T3 organic↔transcendental spine (upgraded) | +50–90 | +50–90 |
| **Projected after this plan** | **≈ 5,800–5,880** | **≈ 5,870–5,950** |

Toward the 5,000-incl.-bibliography target, the Stage-E annex (footnote
package with its bibliography cascade ≈ −245 to −350; the §1 rebuild per
flow-analysis ≈ −230 to −280 total incl. its footnotes, partially
overlapping the footnote package; body trims ≈ −150) then closes the
remaining ~800–950. The overlap: [^substantive]/[^critical]/[^regulative]
are counted once — they appear in both Stage-E lines. Realistic landing:
**≈ 5,000–5,100 aggressive, ≈ 5,200 moderate.**

## Not doing (ruled in comment-review-2026-08-18)

Renaming "natural transcendentalism"; cutting the Fichte clause; cutting
the counterparts-¶ wholesale; cutting [^substantive] wholesale; running §4
through §3; the things-in-themselves footnote; developing the
intellectual-intuition framing in the paper; the species–individual reading
in the paper; subscript naming.
