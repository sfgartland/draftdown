---
id: 202607071900
title: "Revision Plan 3: the three-round review batch, executed inside cut-plan-2"
created: 2026-07-07
updated: 2026-07-07
tags: ["#ReMA/coursework/resem-early-reception-of-kant"]
upstream:
  - "[[draft.md]] the draft being revised"
  - "[[work-reports/cut-plan-2.md]] hard targets per section; this plan executes inside them"
  - "[[work-reports/quote-report.md]] every quote used below is verified there (or in this plan's header)"
  - "[[work-reports/berger-review.md]] Berger integration cards; the +25/+55 additions priced there"
---

# Revision Plan 3 — the review batch (§2 rebuild, §3a rework, subscripts, Schweben, Berger, binary trims)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline execution recommended — prose voice must stay consistent across tasks; do not dispatch per-task subagents). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Execute every decision from the 2026-07-06/07 review rounds on `draft.md`, inside cut-plan-2's hard targets, leaving the draft ready for the remaining pure-compression passes.

**Architecture (decisions locked — do not relitigate):**
1. **(A) is load-bearing for the authority sense of "regional," not merely the spatial sense.** Rationale documented in the conference materials themselves: sophisticated Grant concedes holism/non-isolability while holding "dependence ≠ governance" (conference-handout.md, Move 2→3 transition); only the chiasm — the forms constructed nature-wide — reaches governance. (B) (organic self-relation) is the paper's deepest *result* and carries the anti-Berger/anti-Beiser front; it is never the derivation of transcendentality. §3b's core (twofold derivation, chiasm quote, STI 341) is uncuttable.
2. **Kant import stays minimal and fenced.** 5:407 names the whole-first requirement; ONE status clause (regulative for Kant / nature's own reality for Schelling); all history in footnote [^intuitive] (Vom Ich testimony + Förster's intuitive-understanding ≠ intellectual-intuition). No reflective-judgment discussion in the body. **User is sceptical: checkpoint after Task 1.**
3. **Possible/actual apparatus goes.** [^regulative] loses its §76/modal corollary chain; §4 keeps a single sentence (being-is-act, FO [172–73]) as the answer to "merely possible governance" — this is the surviving splinter of the v2 talk's actual/possible-governance defense. **Checkpoint in Task 5.**
4. **Subscripts:** organic~1~ = universal sense, organic~2~ = finite sense (matches working shorthand); the *organic self-relation* stays unsubscripted as the tying structure. Pandoc subscript syntax `organic~1~`.
5. **One potency-pattern, three instances.** Named once at STI 341 (§3b); organic~1~/organic~2~ and operative/transparent introduced as instances; "two senses of regional" demoted from apparatus to a derived gloss in §4.
6. **Two problems, one hinge:** closure (§2) and determinacy (§3b) are two faces of inhibition — flagged in one sentence at §2's close; licenses cutting §3's connective tissue.
7. **Sensibility = pedagogy + constitutivity auxiliary only** (finite-first gloss without quote in §3a; the FO p. 117 quote appears exactly once, at the universalization; §3b re-quote becomes a back-reference). Never definitional ("the organic is self-feeling" — never).

**Verified quotes new to this plan** (not in quote-report — verified 2026-07-07 against the Förster PDF, `zotfile/.../Förster_The Twenty-five Years of Philosophy.pdf`):
- Schelling on KU §76: "Never, perhaps, have so many deep thoughts been pressed together in so few pages as is the case in section 76 of the Critique of the Teleological Power of Judgment" (AA I,2:175; SW I:242) — quoted at Förster p. 141.
- Förster, intuitive understanding ≠ intellectual intuition: pp. 143–44 ("Previous Kant scholarship has failed to recognize that these are in fact two distinct faculties"). Context pp. 140–44. Bib key `@forster2012` already in references.bib.

## Global constraints

- Hard targets (cut-plan-2): §0 520 · §1 600 · §2 440 (+40 flex for [^intuitive], compensated from §1) · §3a 470 · §3b 640 (may go to ~580) · §3c 640 · §4 1,010 · §5 430.
- Wordcount after every task: `cd scripts && source .venv/bin/activate && python wordcount_toc.py "<draft path>"` (body + named footnotes; footnotes count in the defining section).
- Every quote from quote-report.md or this header only. No new sourcing.
- Mark each user comment addressed: append `— HANDLED: <one-line rationale>` inside the backtick comment. Never delete a user comment.
- Never ascribe intuition/representation/feeling to nature; "universal sensibility" only verbatim. "Potential" never qualifies the forms' authority.
- Italics with underscores. Match the draft's academic voice — no drama.
- Commit per task, message style: `ReSem paper: rev-plan-3 T<n> — <summary> (<wordcount>)`.

---

### Task 0: Snapshot

- [ ] Run wordcount_toc.py on draft.md; record per-section counts at the top of this file as a comment.
- [ ] `git status` clean check; draft.md's uncommitted changes (the new §3a comments) committed first as `ReSem paper: review comments round 3 (§2–§3a)`.

### Task 1: §2 rebuild (two-step + Kant fence + hinge)

**Files:** Modify `draft.md` §2 (lines ~57–63). Add footnote `[^intuitive]` at end of §2.

- [ ] **Step 1: Replace ¶1's tail** (from "These forces are not things…" to "…not the whole of what they yield.") with:

> These forces are not things, nor local causes among others: they are the universal factors of all production, and their products are not beings set free from them but the productivity itself held at determinate degrees — its potencies. No product is therefore a terminus: "productivity passes over into product, and where it is again restored, product passes over into productivity" (IO, SW III [307]); magnetism, electricity, and the chemical process are the first stages of this interplay, not the whole of what it yields.

(Delivers: "universal forms" reword; potency ontology preempt; termini fold; "first stages" retune. HANDLED marks for the three ¶1 comments + the ¶2 structural comment.)

- [ ] **Step 2: Delete old ¶2** ("These products are not termini… toward the organic."). Its Stufenfolge clause moves to ¶3 (Step 3). HANDLED mark on its comment explains the merge.

- [ ] **Step 3: Rebuild ¶3.** Keep the opening ("The difficulty is that this productivity is without end." + FO [81] quote + "must again only be sought IN ITSELF"). Delete the duplicated "The series has no internal stopping point — every product reopens into further production, without limit --". Then replace everything from "Here the requirement of a science becomes a principle." to the paragraph's end with:

> Here the requirement of a science becomes a principle. The series is not a flat infinity but a graduated one — the _Stufenfolge_, climbing from the most elementary dynamical relations toward the organic — yet gradation does not close it: a graduated series still has no last term. To grasp nature product by product is to follow the path Kant assigns our discursive understanding, which goes from the parts to the whole; an infinite productivity can never be totalized that way — the philosophy of nature would be an infinite enumeration, and an enumeration is not a science. Whole-first cognition, from the "synthetically universal," the intuition of a whole as such, Kant reserves for an intuitive intellect ([@kant2000, 5:407]).[^intuitive] If nature is to be a system at all — granting, with Schelling and his realist readers alike, the postulate that a speculative physics is possible — the whole must be prior to its parts: what Kant allowed only as the mode of a merely conceivable understanding, Schelling takes as the structure of nature itself. The FO's synopsis states the requirement from nature's side: "Individual products have been posited in Nature, but Nature implies a universal organism" (FO, SW III [69]). And the two demands of this section are one demand: what arrests the regress is what makes products determinate, for a product just _is_ productivity arrested. What does both, the passage has already named: no external limit, but nature's own self-inhibition — which §3 will raise into self-consumption.

- [ ] **Step 4: Add the footnote** after §2's last paragraph:

> [^intuitive]: KU §77: the discursive understanding "goes from the parts to the whole"; the "synthetically universal" is the intuitive understanding's mode of cognition [@kant2000, 5:407]. Schelling flagged the passage himself: "Never, perhaps, have so many deep thoughts been pressed together in so few pages as … in section 76" (SW I:242; quoted in [@forster2012, p. 141]). Two fences: this intuitive understanding is not the intellectual intuition of the post-Kantian debates — the faculties are distinct [@forster2012, pp. 140–44] — so nothing here claims a special faculty for the philosopher; and Kant's own use of the concept is regulative, so Schelling's divergence is over that status, not the concept (§1's regulativity note).

- [ ] **Step 5: Verify.** wordcount: §2 ≤ ~480 incl. footnote (flex noted). `rg -c "no internal stopping point" draft.md` → 0. `rg -c "synthetic universal" draft.md` → §3c callback (line ~97) still resolves (it does; unchanged).
- [ ] **Step 6: Commit** `ReSem paper: rev-plan-3 T1 — §2 rebuild: two-step, potency ontology, Kant fence, hinge (<counts>)`.
- [ ] **Step 7: CHECKPOINT — user reviews the Kant passage** ("still sceptical; see what we figure out"). Decision recorded here before Task 2: keep clause / demote 5:407 to terminology-only / cut. If cut: reword §3c line ~97 ("whole-first unity enacted really — nature's own act, not a concept") and §5's "intuitive intellect's own 'reflexive reality'" sentence.

### Task 2: §3a rework (both comment rounds + subscripts + sensibility pedagogy)

**Files:** Modify `draft.md` §3a (lines ~67–77).

- [ ] **Step 1: New opening.** Replace "Nature does not merely generate an endless series of products; it _organizes_ itself. It does so by dividing" with:

> Nature's self-inhibition, §2 concluded, must be nature's own; and it cannot be a mere stopping, for a halted productivity is no productivity at all. It must be an _organizing_. Nature divides

- [ ] **Step 2: Finite organism intro + self-objectification gloss + sensibility pedagogy (no quote).** Replace "The dependence is clearest in the case Schelling's reader can most readily picture, the finite organism." with:

> The dependence is clearest in the individual organism — the living being Schelling defines by self-relation: an activity that has itself for its object, causing and maintaining itself, whose familiar face is sensibility, its being-affected by what it takes in.

- [ ] **Step 3: Threat gloss.** After the FO [118] assimilate/organize quote, insert one clause so the sentence reads: "…it must organize" (FO, SW III [118]) — the outer nature that would otherwise break it down and build it into other products being nothing but nature's own universal assimilative activity, turned against the individual.

- [ ] **Step 4: Intussusception parenthetical.** Replace "which Schelling names intussusception and §3c will examine" with "(Schelling's term is _intussusception_; §3c)".

- [ ] **Step 5: Relocate FO [69b] + subscripts at the reveal.** In the third paragraph, after "What answers the regress is instead nature's _self_-consumption" insert: `— the synopsis calls it "Nature's struggle against everything individual" (FO, SW III [69]) —`. Then replace "Here, then, are two senses of "organic": the finite organism, which… and the universal organism, which…" with:

> Here, then, are two senses of "organic" — organic~1~ and organic~2~ hereafter: the universal organism (organic~1~), which assimilates only itself, and the finite organism (organic~2~), which maintains itself against an outer nature it must consume

(keep the rest of the sentence and the contraction quote unchanged; answer to "should I name these organic_1/organic_2 here?" = yes, this is the site).

- [ ] **Step 6: Compress the potency stretch + term fix.** Replace "Organic and anorganic are thus not two kinds of thing but "products of different potency" (FO, SW III [126]) of one self-organizing nature. What differs by potency, though, are the _products_; the self-relating, assimilative structure itself is no late arrival." with:

> Organic and anorganic thus differ as "products of different potency" (FO, SW III [126]) — a difference falling, per §2, on the product side, in the degrees at which one productivity is held. The self-relating, assimilative structure is therefore no late arrival.

Keep the sensibility sentence with the p. 117 quote (this is its single, load-bearing occurrence). Replace the term-fixing clause ("to fix the terms once: …highest local potency") with:

> to fix the terms: the universal organism (organic~1~) is the whole with no outside; the finite organism (organic~2~) its greatest local contraction; the _organic self-relation_ the one structure both realize.

- [ ] **Step 7: Berger — articulate the contrast and the open question.** Replace from "This structural sense of "organic"…" to "…[@berger2024, p. 70]." with:

> This structural sense of "organic" — a formal self-relation, not a vital force diffused through matter — is common ground even with the recent anti-organicist reading [@berger2024, p. 85]. It differs from the traditional organicist reading in exactly one respect: where that reading takes nature for one living being, its lower levels latently alive, the claim here is only that the _form_ of reciprocal determination recurs at every potency (the living-matter reading is blocked on Kant's own grounds; §1's regulativity note). What stays in dispute is whether the pervasive structure has genuinely _organic form_ — the reciprocity of whole and part Kant made the mark of an organized being (KU §65) — for Berger grants the pervasive structure but names it _reason_, reserving that reciprocity for the highest potency alone. The reciprocity is supplied by §3b's chiasm, and conceded in Berger's own coin when he makes gravity what "binds [each body] to the whole" [@berger2024, p. 70] — though his counter-reading of that same binding is answered in the indifference note below.[^indifference]

- [ ] **Step 8: Cut the transition paragraph** (line ~77, "What this self-organization does not yet tell us… without remainder, transcendental.") to:

> How any of its products comes to be a determinate _this_ at all, this self-organization does not yet say; that is §3b's question.

- [ ] **Step 9: Verify.** wordcount §3a ≤ 470. `rg -c "property of the whole of Nature" draft.md` → 2 for now (drops to 1 in Task 3). All eight §3a comments carry HANDLED marks.
- [ ] **Step 10: Commit** `ReSem paper: rev-plan-3 T2 — §3a rework: opening, subscripts, Berger, FO[69] split (<counts>)`.

### Task 3: §3b — potency-pattern named, gravity paragraph compressed

**Files:** Modify `draft.md` §3b (lines ~79–89).

- [ ] **Step 1: Name the pattern at STI 341.** After "so nature's form and intuition's form differ in potency, not in kind." append: "Call this the potency-pattern; §3a's two organisms already instanced it, and §4 will use it once more."
- [ ] **Step 2: Compress the magnetism/gravity paragraph** (line ~89) to ~3 sentences: magnetism as nature's universal receptivity (FO [74]), back-reference the §3a sensibility quote instead of re-quoting p. 117 ("sensibility being, as §3a cited, a property of the whole of Nature"), gravity as the real pole (FO [141]), ground/appearance relation (FO [257]), pointer to §4. Target: −80 to −110 words.
- [ ] **Step 3: Do NOT touch:** the twofold derivation paragraph, the STI 467–68 chiasm quote, FO [78]n parallelism, the universality-by-entailment sentence (architecture decision 1).
- [ ] **Step 4: Verify.** wordcount §3b ≤ 640 (aim ~580–600). `rg -c "property of the whole of Nature" draft.md` → 1.
- [ ] **Step 5: Commit** `ReSem paper: rev-plan-3 T3 — §3b: potency-pattern named, gravity ¶ compressed (<counts>)`.

### Task 4: §3c — the Schweben has the consuming's form

**Files:** Modify `draft.md` §3c, the matter-duplicity paragraph (line ~97).

- [ ] **Step 1: Rework the paragraph's spine.** Open with: "Matter itself has the duplicity that makes this consuming possible — more: the duplicity already has the consuming's _form_." Keep the productivity/product sentences. After the whirlpool/[83]n quotes, insert:

> Neither side stands outside the other: the product is held within productivity — reproduced at each instant by the whole — and productivity exists only as inhibited into products. This mutual inherence is already the _Ineinander_, whole in part and part in whole; without it no product would become productive again, and there would be no _Stufenfolge_ at all (IO [307]).

Keep the mechanism and aggregation sentences; the closing "§2's synthetic universal as nature's own act, not a concept" stays (pending Task 1 checkpoint).
- [ ] **Step 2: Trim** the paragraph's existing recap clauses to pay for the insertion (cut-plan-2 already flags the _Schweben_ recap: "one clause suffices"). Net ≤ +10.
- [ ] **Step 3: Verify.** wordcount §3c ≤ 640. The claim stays structural — no vital-force or feeling vocabulary (`rg -n "feels|feeling" draft.md` → no new hits in §3c).
- [ ] **Step 4: Commit** `ReSem paper: rev-plan-3 T4 — §3c: Schweben-Ineinander, Stufenfolge necessity clause (<counts>)`.

### Task 5: §0 Berger clause · §4 folds · footnote surgery

**Files:** Modify `draft.md` §0 (line ~31), §4 (lines ~113–125), `[^regulative]` (line ~51), `[^indifference]` (line ~109).

- [ ] **Step 1: §0 adversary clause.** After "no negligible appendix [@berger2024, pp. 85–89]" append: "— and against the position argued here, he denies that the pervasive structure is organically formed at all; his is the reading §3 must answer."
- [ ] **Step 2: §4 pattern instance.** Replace "They are not two senses of a word but two powers of one function, so the distinction does not rest on an equivocation. What individuates the function is the forms it articulates and its self-relational structure, not any act of representation; operative and transparent differ only as potencies of one activity (§3b)." with:

> Operative and transparent are the potency-pattern once more (§3b): two potencies of one function — individuated by the forms it articulates and its self-relational structure, not by any act of representation — so the distinction rests on no equivocation.

- [ ] **Step 3: §4 senses-derived-not-recapped.** Rework the line-115 paragraph's opening so the two senses of "regional" are _derived_ from the modes in one move: place-regionality = the transparent mode's locality (conceded); authority-regionality = what the operative mode's universality refutes. Cut the standing-apparatus phrasing ("in the two senses §0 distinguished" → "and the exactness comes from the two modes"). Target −40.
- [ ] **Step 4: Modal shrink.** In the line-123 paragraph: keep "the organic self-relation is neither an actual _thing_ nor a potential one — its being is act, 'not an actual being but rather a continual being-reproduced' (FO, SW III [172–73])"; replace the trailing "while the possible/actual pair itself arises only with reflection and holds of products, not of their condition (see §1's regulativity note)" with "— and modal verdicts hold of products, not of their condition". In `[^regulative]`: delete the §76 corollary ("§76 indexes modality to reflection… 'merely subjectively valid' (5:402)") and the closing modal chain (from "Together these yield the modal argument §4 completes" to the end), keeping: the regulative verdict (5:375, §§75–77 discursivity), the §73 hylozoism block + "no living matter" clause, and Schelling's selective override (Beiser p. 488). **CHECKPOINT: user confirms the shrunk footnote + surviving §4 sentence.** (This sentence is the one surviving splinter of the v2 "dependence ≠ governance" defense — cut it only knowingly.)
- [ ] **Step 5: [^indifference] gravity-widening.** Append:

> The objection is in fact wider: gravity itself is for Berger a "universal striving toward indifference" [@berger2024, p. 70], reaching §3c's "first impulse to all intussusception" directly. The answer is the same at the wider scope: at the level of the whole, the striving toward indifference is productivity's reclaiming of the product, and it immediately re-determines itself — "a new body is formed as common product" — the dissolution of individuals, never of determinacy as such.

- [ ] **Step 6: General §4 compression** toward 1,010 per cut-plan-2 (the folds above contribute ~100; the remainder comes from the C8 per-paragraph targets in cut-plan-2 §2).
- [ ] **Step 7: Verify.** wordcount §0 ≤ 525, §4 ≤ 1,010. `rg -c "5:402" draft.md` → 0. `rg -n "possible/actual" draft.md` → only §5's Gardner open-question if any.
- [ ] **Step 8: Commit** `ReSem paper: rev-plan-3 T5 — §0 Berger, §4 folds, modal shrink, indifference widened (<counts>)`.

### Task 6: §5 alignment + consistency sweep + reconciliation

**Files:** Modify `draft.md` §5 (lines ~134–140); read-only sweep of whole draft.

- [ ] **Step 1: §5 subscripts + pattern.** Where the universal organism and the self-relation recur in §5's first paragraph, deploy organic~1~ / the self-relation consistently; one back-reference to the potency-pattern where "the same self-relation already at work in the forces" is named. §5's roadmap-facing recap must use only: the two modes, organic~1~/organic~2~, the pattern. Compression toward 430 per cut-plan-2.
- [ ] **Step 2: §0 roadmap re-review** (line ~35 carries the user's deferred NOTE): update the §1–§5 roadmap sentence to match the rebuilt §2 (two-step) and flag for the user's promised fresh-eyes pass.
- [ ] **Step 3: Consistency sweep.** Run and eyeball:
  - `rg -n "organic~[12]~|organic_[12]" draft.md` — subscript syntax uniform, no underscores.
  - `rg -n "two senses" draft.md` — only the organic senses (§3a) remain as apparatus.
  - `rg -c "potency-pattern" draft.md` — exactly 3 (named §3b; instanced §3a back-ref optional, §4).
  - `rg -c "property of the whole of Nature" draft.md` — 1.
  - Every backtick user comment contains `HANDLED` or `NOTE` — `rg -n '`\? [^H]' draft.md` spot-check.
- [ ] **Step 4: Full wordcount reconciliation** against the Global-constraints table; record per-section deltas at the top of this file; list what the remaining pure-compression passes (cut-plan-2 C8) still owe.
- [ ] **Step 5: Commit** `ReSem paper: rev-plan-3 T6 — §5 alignment, consistency sweep, reconciliation (<counts>)`.

---

## Self-review notes

- Spec coverage: every decision from the three review rounds has a task (checked against the session's running list; the only deliberately unimplemented idea is the species/genus material — parked in `staging/synthesis-the-universal-organism-is-a-whole-not-a-genus.md`).
- Open decision points are marked as CHECKPOINTS (Task 1 Step 7: Kant clause; Task 5 Step 4: modal splinter), not silently resolved.
- Quote discipline: all quotes trace to quote-report.md, berger-review.md, or this plan's verified-header; no other sources introduced.
