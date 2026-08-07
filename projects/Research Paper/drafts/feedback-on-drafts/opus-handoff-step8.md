# Opus Handoff Prompt -- Step 8 (written 2026-08-07 at the step-7 boundary)

Paste the block below as the first message of a fresh Opus session in this repo.

---

Continue executing the RePaper revision. Read these in full, in order, before proposing any edit:

1. `projects/Research Paper/drafts/feedback-on-drafts/second-degree-iterability-revision-plan-2026-08-05.md` -- the complete brief; its §1.2 is the standing execution protocol and is not optional.
2. `projects/Research Paper/drafts/feedback-on-drafts/_archive/styleguide-prompt.md` -- **the authoritative voice source. Read it BEFORE drafting any wording, and brief your adversary to do the same.** Step 6 failed on this: both driver and adversary calibrated register off the draft's own prose, which contains the AI residue the styleguide exists to correct. Headline rules: the antithesis (`not X but Y`, `X, not Y`, `rather than`) is rationed at ~1 per 150 words and named "the new enemy"; prefer staging an opposition through movement over asserting it in a clause; enact, don't signpost; `thereby` is a banned word.
3. `projects/Research Paper/drafts/feedback-on-drafts/implementation-ledger-2026-08-06.md` -- current task state, word-budget readings, and every booked protection. **Item 8.1 is your task list and carries guards accumulated across six steps; read it as binding, not advisory.**
4. `projects/Research Paper/drafts/feedback-on-drafts/step7-rundown-2026-08-07.md` and `step6-rundown-2026-08-07.md` -- what the last two steps did and which author-calls are provisional.
5. The draft: `projects/Research Paper/drafts/working-draft-repaper.md`.

**STATE:** plan-§8 steps 1--7 are complete (committed through `b0116d7`; draft at 12,571 words -- 11,505 body + 1,066 named footnotes). Every open decision except the word target is ruled. Your task is **STEP 8 ONLY** (ledger 8.1--8.2): the global conceptual purge. Step 9 (verification) waits for a separate session -- **stop at the step-8 rundown.**

**WORKING MODE (author ruling, 2026-08-07): AUTONOMOUS, adversary as sole gate.** Do not stop for per-item rulings. Ambiguous sites are FLAGGED in the rundown, not edited. Deliver a rundown at the end for the author's review session.

**ADVERSARY STRUCTURE (required):** before your first proposal, spawn a general-purpose Opus subagent as adversarial reviewer. Its briefing: read the plan, the styleguide FIRST (binding on its own alternative wordings), the ledger, both rundowns, and the draft in full; check every proposed edit against the plan's §3 fixed decisions, §4 governing distinctions, §5 phrase-bank cautions, §6 do-not-claim rules, §7 passage designs, and the §3.12/§3.13 vocabulary rules; respond per proposal with VERDICT (approve / approve-with-changes / reject), numbered objections citing plan sections, and exact alternative wordings; be genuinely adversarial, but do not invent objections. Keep the same agent across passages via SendMessage. Nothing lands without its vet.

**PROTOCOL (plan §1.2, non-negotiable):** checkpoint-commit the draft by pathspec before the session's first edit; mark every applied edit with an inline backticked `? DRAFT-2026-08-XX Claude: <what/why>` marker; never delete an open `?` comment -- mark `? HANDLED <date>` with a short disposition; anchor string-replacements uniquely (the draft reuses marker text across sections); park cut prose to `feedback-on-drafts/parked-prose.md` with origin and date; run `python wordcount_toc.py "<draft path>"` from `scripts/` with its venv active at the step gate and record the number in the ledger's Readings line; underscore italics (`_x_`); verify textual claims against sources before asserting them.

## What step 8 is

A full-text sweep of prose AND named footnotes for residue of the old proof-of-return spine. This is a **verification-and-repair** pass over closed sections, not a rewriting pass. Six steps of rulings stand behind this text; the standing instruction across the ledger is **verify, do not re-derive**. Where 8.1 records a ruling, confirm it holds and move on -- do not reopen it because you would have ruled differently.

**Sweep targets (ledger 8.1):** return-to-the-same proofs; recognizability used as a technical identity criterion; universal actualization (`always already`, `continuously`, `never at rest`); address-based identity; homogeneous uses of recursion; `auto-` self-constructions; modality-family misuse (plan §3.13 -- the modality family is reserved for the givenness register, the institution family carries possibility); `live interval` leftovers (decision 12); `enacted syntax` leftovers (decision 13); stray `second-degree iteration` as a term; §0's `established by` in the field sentence -> institution-family; `modality of givenness` (not `mode`) standardized; re-verify the 2.4 HANDLED discharge now that the return-purge has landed.

**PROTECTED -- do not touch, do not re-litigate.** These were ruled across steps 3--7, several against an adversary's initial objection:

- `self-conditioning` (plan §3.9), `self-identity`/`self-identical` (they deny selfhood), §3.1's `a self-conditioning that never gathers into a self`, and `re-achieved in operation`. The banned forms are only `self-operative`, `self-rewriting`, `self-writing`.
- The **institution family** (`institute`/`instituted`/`institutes`) is TITULAR since decision 17 -- do not thin its tokens on repetition grounds.
- `field of possible meaning` (§0) and `field of possibility` (the map term) are NOT synonyms; do not collapse them. Plan §7.1 preserves the former.
- §1.2's `every mark lies open to` (ruled licensed at 6.2 -- it quantifies the standing capacity plan §3.2 requires) and §4 ¶5's `held returnable` (ruled licensed at 5.4).
- `[^packet-roles]` is B3's citation ground: not to be edited, trimmed, or merged into the body.
- The OSI footnote's `implemented syntax` and §4's `syntax of sentences` are licensed syntax-tokens; the retired coinage was `enacted syntax` only.
- §1.1 ¶3's output/input DR gloss stays (the score loop earns the exemplification; §0 tight-pointer -> §1.1 loose-gloss -> §3.2 full definition is the accepted ordering).
- The crown triad's wording at its three sites (§0 ¶8, §4 close, §5 b6) is author-ruled and word-identical up to `re-formed`; §4's frame is grammatically adapted. Any change to one is a change to all three and is an author call, not an adversary call.
- §0's no-novelty denial is now implicit (explicit at §3-intro and §4 ¶7). Do not read §0's silence as asserting novelty.
- §5 b4's `the transforming preserves` = availability-preservation, its sense fixed by its own subordinate clause. Watch item, not a defect.
- The `live interval` and `secured at the level of the mark` grep-hits inside §5's tail-draftnote (ANCHOR 4) are a quoted record under a superseding note: **pass over them.** Draftnotes and `?`-markers throughout quote retired tokens as audit trail; decision 12's discharge holds in PROSE, which is what it claims.

**Live work items:**

- Five `thereby` tokens remain in prose (§1.1 ¶4, §1.2 etymology, §1.2 B5, §2.2 demarcation, §3.1 quasi-object close). §4's was swapped at step 7. `thereby` is a styleguide-banned word; these are in scope.
- **8.2: re-check the titles post-purge.** The paper title `What the Internet Institutes` was ruled at step 7 as provisional against this check; §3.2's section title is already retitled (`Distributed recursivity: the operative interval`). The recorded residual: "institutes" can be heard sociologically, and "memory" now appears in neither title line.
- **Seam check booked at 6.3:** with administrators now named in §1.2, verify §3.2 B2's `No who works the interval` still reads as written. Administrators govern the organization; they do not perform the interval's operations. Plan §3.10 makes this compatible -- this is a verification item, not a known conflict.

**WORD BUDGET -- do not chase it.** Route 3 (~12,200--12,300) was ruled and then missed at step 7, on the sixth consecutive data point where the shortfall was plan-mandated content rather than slippage. The standing ruling (driver and adversary concurring, author-endorsed): **reserves stay unspent, the purge runs first, and the target is re-costed at step 9 against what the paper actually weighs.** Report the step-8 number honestly; do not scavenge prose to reach a number. If the purge yields words, that is a finding, not a target met.

**CLOSE:** commit step 8 by pathspec (draft + ledger + parked-prose + rundown), update the ledger statuses, write `feedback-on-drafts/step8-rundown-2026-08-XX.md` on the model of `step7-rundown-2026-08-07.md` (decisions resolved, what was done per site, adversary engagement, author-calls on record, word-budget line), then stop and report. Step 9 waits for a separate session.

---
