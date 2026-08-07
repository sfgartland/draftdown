# Step 8 Rundown -- global conceptual purge (2026-08-07)

**Scope:** plan §8 step 8 (ledger 8.1--8.2). Step 9 (verification) remains and waits for a separate session.
**Mode (author ruling at session start): AUTONOMOUS**, adversary sole gate, ambiguous sites flagged rather than edited, rundown at the end.
**Checkpoint:** `d0ff5db` (draft clean at session start; HEAD = checkpoint, no pre-edit commit needed).
**Driver:** Fable for the read-through and handoff authoring, Opus from the sweep onward (author switched mid-session).
**Wordcount:** 12,571 -> **12,577** (+6, all of it §1's author-ruled retitle; the purge proper netted zero).
**Voice:** the styleguide file was read FIRST, before any wording was drafted, and the adversary's briefing named the step-6 failure and made the styleguide binding on its own alternatives.

---

## Headline

**The paper was already substantially clean.** Of the eleven token families ledger 8.1 lists, nine returned **zero** hits in prose. The purge found four genuine defects, one of which neither the ledger nor the driver had booked and which the adversary caught. Step 8 is therefore a *repair* pass, not the large purge the plan anticipated. **The purge itself nets zero words**; the step's only delta is the +6 of §1's retitle, which the author ruled at the review.

A methodological finding that governs any future sweep: the draft's `?`-markers and fenced draftnotes quote retired tokens as an audit trail, so a grep of the raw file reports the paper still says things it deliberately stopped saying. Both driver and adversary swept a prose-only view built by stripping fenced blocks **before** inline `?`-spans. That order matters: reversed, a draftnote's own backticks mispair with an inline span and swallow the fence -- the driver's first attempt did exactly this and falsely reported `live interval` surviving in §5.

## VERIFIED CLEAN -- no action (independently counted by driver and adversary)

| Family | Prose + named-fn count | Disposition |
|---|---|---|
| `continuous*` | 0 | clean |
| `live` / `liveness` / `goes live` | 0 | **decision 12 confirmed discharged** |
| `enacted` | 0 | **decision 13 confirmed discharged** |
| `never at rest`, `metastable`, `second-degree iteration` | 0 each | clean |
| `auto-` self-constructions | 0 (5 x `automatic`, §3.11-protected) | clean |
| banned `self-` forms | 0 (`self-conditioning` x3, `self-relation` x2, `self-inertness`, `self-stabilization` in a Hui quote) | clean |
| universal actualization | 0; §0 ¶5 actively denies it ("Not every inscription is touched") | clean |
| address-based identity | §3.2 B4 carries the landed negation | clean |
| `prove`/`proof`/`guarantee` | 1 (`a bracketing proves itself`) | clean |
| `syntax` | 3, all licensed (OSI fn x2, §4's `syntax of sentences`) | clean |
| field-naming split | `field of possible meaning` 1 / `field of possibility` 2 | correctly kept distinct |

**`always already` -- one hit, disposition recorded rather than passed over.** It sits inside the @tt2 p.42 quotation in `[^stiegler-tr-epiphylogenesis-identity]` ("tertiary memory always already inhabits my secondary memories"). It is Stiegler on tertiary retention conditioning consciousness, not the banned claim about network marks. Because it is a *named* footnote it counts as prose under plan §1.2, so it is logged here explicitly: quoted source, licensed, do not purge.

## TWO ITEMS DISCHARGED, NOT DONE

1. **8.1's `established by` -> institution-family.** Already discharged at step 7: zero occurrences of `established by` survive anywhere, and §0 ¶6 reads `that activity institutes`. Recorded closed.
2. **Ledger 2.4's conditional discharge -- VERIFIED and now unconditional.** The trace/return note was discharged on 2026-08-06 "conditional on the return-purge at steps 3/5/7". `return to the same` survives at exactly two sites, §0 ¶7 and §2.1 ¶1, both the Stiegler/Derrida background plan §3.5 protects; neither promises an identity proof. §2.1's three `securing` tokens are protected by plan §7.4's protective note, whose own condition (that the downstream cash-out be changed) is met at §0, §3-intro, §4 ¶1 and §5 b6. Condition satisfied.

## LICENCES CONFIRMED (verified, not re-derived)

Sites a naive sweep would flag and which were checked and left standing: §0 ¶3's conflated package (author-ruled at decision 2 -- the expected position granted room by design); §0 ¶7's `hold returnable` and §4 ¶5's `held returnable` (same construction, ruled at 5.4 -- neither may be purged while the other stands); §3.2 B1's classical-account voice; §4 ¶6's `That field arrives already worked over` (field-side, not mark-side, and guarded by the paragraph's own `Yet no pre-emption saturates the iterability of the marks themselves` -- **that guard sentence is now load-bearing for this licence and must not be offered as a word reserve at step 9**); §4 ¶6's runner `already iterated` (case-licensed); §4 ¶5's `held so by the process-stability of §3.2` (scoped to byte-token, which plan §7.4 permits as one of two named senses); §5 b4's `the transforming preserves` and b5's `kept through the transformations` (author calls, deliberately left unmarked at 7.6); §1.2's `every mark lies open to`; `[^packet-roles]`; the crown triad at all three sites, verified word-identical by string match.

**§3.2 B4 was NOT touched.** The driver proposed de-singularizing `the recursion runs on the conditions`; the adversary **rejected** it and the driver withdrew. Grounds: ledger 3.11 had already licensed the string; the definite singular is anaphoric to distributed recursivity, which decision 12 fixed as *the organization*, one thing, so the proposed fix would have denied by grammar what decision 12 ruled; and the sentence differentiates the three operations by role immediately before making a *level* claim, which is the anti-homogeneity move rather than the banned one. Recorded as licence-confirmed.

## WHAT WAS CHANGED -- eight edits, four conceptual and four mechanical

**Conceptual (the actual purge findings):**

1. **§4 ¶5, unscoped recognizability** (driver find). `never the same twice yet recognizable across its recompositions` -> `recognizable **for a reading** across its recompositions`. The token was predicated of the page with no who in view, in a paragraph about what the network does to units; plan §2.4 licenses `recognizability re-achieved` only "as a phenomenological description of how a composed unit is taken up", and §3.12's pair 4 reserves recognition for the who. Genuinely unswept: decision 7 was half-resolved at 3.8 (network-side retired at B4) and re-checked at 7.6 for §5's sites only. `for a reading` is the paper's own phrase for this job at §5 b2, so b2's recall of this site is now verbatim rather than approximate. +3.

2. **`[^www-hypertext]`, a mis-assigned degree** (**adversary find -- the driver's sweep missed it**). `a hypertext document held off the network would be as first-degree as a page` -> `as a **printed** page`. On the paper's own terms this said an offline document is as first-degree as the paradigm *second*-degree unit: throughout the anchoring §4 ¶5, "the page" is the assembled web page (`The page I open is not that file`). The 5.4 rewrite created it -- the old predicate `as inert between readings as a page` disambiguated the noun and `first-degree` does not. `printed` is the paper's own disambiguator at this contrast (§4 ¶5's `fixed at printing`, §0 ¶6's `its printed counterpart`, §0 ¶5's author-ruled `printed letter`). +1.

3. **§2.2, set-phrase standardization** -- `the modality of givenness it establishes` -> `the **mode** of givenness it establishes`. The draft read "mode of givenness" at §0's roadmap, §4 ¶1 and §4 ¶2, and "modality" only here. **This corrects a transcription slip in the ledger, not in the plan:** 8.1 books standardization toward `modality`, but plan §3.3's map sentence and §3.13's own gloss both write **mode**, and ledger 2.2's marker claims the §2.2 wording is "per plan §3.3 map" when it is not. Correcting toward the plan is one edit into the outlier; the ledger's direction would have required three edits into author-approved (7.5) and adversary-vetted (5.1, 5.2) prose. Bare `modality` elsewhere is untouched -- §3.13 reserves the family *for* the givenness register. 0.

4. **`establishes` CONFIRMED correct and left standing** in the same sentence: §3.13 assigns the institution-family to the possibility side, which that sentence already carries (`the field of real possibility it institutes`), and §3.3 makes givenness *corresponding*, not instituted. The pairing is a deliberate differentiation.

**Mechanical -- four of the five booked `thereby` tokens cleared** (styleguide §1 banned word). `thus` was ruled unavailable as a replacement throughout: the draft already carries 15 in prose, and 7.9 cut one from the OSI footnote as "banned-adjacent register". All four were solved by **deletion rather than substitution**, which is why the pass costs nothing.

- §1.2 etymology: bare deletion. The comma-plus-participle is itself the joint, so `*inter*linking` still takes the consolidation clause as subject; the B1 marker's "re-subjected via thereby" device is retired while the function it served survives in the syntax. −1.
- §1.2 B5: bare deletion. The three-question tour supplies "by the foregoing" positionally, this being its third beat. −1.
- §2.2 demarcation: bare deletion. **My proposed `changes status accordingly` was rejected** -- `The analysis divides accordingly` already stands four sentences up in the same paragraph, and the word is at 5 paper-wide with §2 intro and §4 ¶5 repeating the construction. Deletion is also the better sentence: the preceding `instituted, never *found*` already echoes the gloss's `natural *joint*`, so a connective would narrate a transition the words are making. −1.
- §3.1 quasi-object close: bare deletion, **author's comma kept**. **My proposed recast to an active opener (`That answers Stiegler's first question`) was rejected** -- its nearest antecedent would have been the preceding sentence's protected `a self-conditioning that never gathers into a self`, whereas what answers the question is the tendential satisfaction of the criterion two sentences back. An open `? Flagged for review` comment sits immediately above, so the most conservative touch was taken. −1.

**One `thereby` was deliberately NOT applied** -- §1.1 ¶4's, which sits in author-written wording. See the author-calls below.

**A defect the driver introduced and caught at the gate.** The first version of the §2.2 marker quoted `mode` in backticks. The wordcount script's inline-note regex tolerates only a balanced inner pair, so the note closed early and roughly a dozen words of marker text were being counted as body prose -- which is also why the first gate reading did not reconcile with the edit arithmetic. Fixed by moving to the draft's actual convention (double quotes inside markers, never backticks). **Standing note for later sessions: never put a backtick inside a `?`-marker.** The reading below is post-fix and reconciles exactly.

## AUTHOR-CALLS

### 1. Item 8.2: RESOLVED at the review session, same day.

**§1 retitled** to `The internet as lived and its technical architecture: two descriptions and their limits`. The author ruled the retitle on seeing the finding and rejected the "as built" phrasing in the first candidate; "what carries it" replaced it -- §1's own opening verbatim ("traversed without a thought for what carries them"). Both halves are now the section's own vocabulary, the subtitle names the movement the bridge ¶ actually performs, and §1 is no longer the only top-level section without a colon. `cyberspace` is now zero paper-wide. Cost +6 words, which is the entirety of step 8's net delta.

The author also asked whether the cyberspace decision had cost the paper its *materiality* and spatial rhetoric. Checked, and it had not: `matter` 27, `inorganic` 13, `electromagnetic` 5, with §0 ¶2's hard-drives/cables/radio and §5 b1's "magnetization states on a platter, charge trapped in a cell" intact, and the spatial register surviving unbranded as §1.2's "addressable space" x3 and "a single space rather than a patchwork". The two-worlds framing was dropped deliberately in July on the author's own prompting. **One genuine residue surfaced and is now booked as ledger 9.4** -- the parked "space itself out"/anticipation clause, whose earmarked home (§4 ¶6's protention passage) now exists though the material was never carried there. Author ruled: flag, decide at step 9.

*The original finding, retained for the record:*

`cyberspace` occurs **exactly once in the entire paper**, in the §1 heading `Cyber-experience and the architecture of cyberspace`. The body retired it at step 3 -- a §1.2 marker records `addressable cyberspace` -> `addressable space` -- and the heading was never synced. So the paper's one use of the word is in a title for a term it does not use.

This was not applied autonomously for two reasons. Titles are author property (decision 17 was yours, and 7.10 superseded the recorded candidates on your own instruction). And you have a live stake here that resolved silently without your seeing it: your `?`-comment on §1.2's routing paragraph says "I could need some feedback here", and the ruling recorded against it was **conditional** -- "if the respine is declined, re-mint _cyberspace_ at the stack-summary ¶ instead." The respine landed, so the condition lapsed on its own and the fallback was never put to you.

Options, no recommendation forced:

- **(a) Sync the title to the body.** `§1 Cyber-experience and the architecture that carries it` -- earned verbatim by §1's own opening ("without a thought for what carries them. What carries them is built"), and it avoids duplicating §1.2's subtitle `the singular network`.
- **(b) Re-mint `cyberspace` in the body instead**, at §1.2's stack-summary paragraph -- your own recorded fallback. This keeps the title and gives the term one real use. It is the only option that treats `cyberspace` as a term you want.
- **(c) Leave it.** A heading may legitimately name a topic in the reader's vocabulary rather than the paper's.

**§1.2's `Cyber-architectonics` does NOT travel with this.** It is a coinage doing heading work, not a retired term the body abandoned; `cyber-experience` is live in the body (§1.1 close, §5 b3) and `cybernetic inscription` is the paper's core term, so the `cyber-` prefix is earned across the heading set. Only the one orphan is defective.

### 2. §1.1 ¶4's `thereby` sits in wording you wrote.

The clause `-- and thereby what I feel as well` was added on your ruling (DRAFT-2026-08-02, "minimal edit per user") and is what §4 ¶6 later redeems ("the inflection §1.1 met as reaching what is felt"). `thereby` is a styleguide-banned word and ledger 8.1 booked the site, so it was treated as in scope -- but the wording is yours, and the swap is reported here for your review rather than buried in the batch. Reverse it if the replacement reads wrong.

### 3. Two same-through-change phrasings were left untouched by design.

§5 b4's `the transforming preserves` and b5's `kept through the transformations it has undergone` are the paper's strongest surviving identity-across-change claims in prose. Both were checked and both hold -- b4's sense is fixed by its own subordinate clause, b5's by the protected warrant sentence that follows it. 7.6 deliberately left b4 unmarked to avoid a sixth keeping-token in one paragraph. Flagging so the decision is visible, not because either reads as a defect.

## WORD BUDGET -- the streak breaks

**12,571 -> 12,577 (+6), all of it one author-ruled heading. The purge proper netted zero.** Body prose 11,505 -> 11,504 (−1); named footnotes 1,066 -> 1,067 (+1). Verified per-section against HEAD: §1.2 −2, §2.2 −1, §3.1 −1, §4 +4 -- then §1's heading +6 when the author ruled the retitle at the review. Final: 11,510 body + 1,067 named fn = 12,577. The arithmetic reconciles exactly, which it did not before the marker defect described above was found and fixed at the gate.

This is the first step since the baseline that is **not** another data point for route 3. The six preceding steps all overshot because the plan mandated content the draft lacked; step 8 mandated no new content, and both rejected wordings moved to bare deletion, which is what bought the neutrality. Four banned-word tokens cleared and four conceptual sites repaired, at no cost.

Nothing was scavenged. The named reserves remain unspent per the standing ruling: 3.7's traffic-exhibit and convergence-restatement (~40), the three declined §4 cuts (~55), §1.2's transport clause (−9), §2.1's close, and §5 b3's elaboration. The `[^differance-materiality]` tail that the author's own comment marks as a ~45-word saving is still on the table and still outside every reserve list.

The target re-cost stays booked to step 9, and should now be done against a conceptually settled draft. Standing position unchanged: 12,571 against route 3's 12,200--12,300 is a 271--371 gap, and the question the ledger has never answered -- whether ~12,015 was ever ceiling-derived or is an estimate that hardened into a number -- is what actually decides whether that gap matters.

## NEW BOOKINGS FOR STEP 9

- **§3.2 B4's antithesis density** -- three antithesis constructions in close succession (`not on their sense`, `not a stored identity`, `not the capacity but the manner`), over the styleguide's ~1-per-150-words ration. Not previously booked at 9.2. Note that two of the three are plan §5.2 / §3.10 wordings, so this is a **re-staging** job, not a deletion job.
- **`[^www-hypertext]`** -- two negations in three sentences inside a 60-word footnote (`The format does not decide it` / `not the format but the organization`). Left alone during the P6 repair.
- **§1.1's heading reads `Cyber-Experience`** (capital E) against `cyber-experience` in §1's heading and twice in the body. Mechanical; deliberately kept out of any title proposal the author is ruling on.
- **P2 thickens §5 b2's margin.** 9.2 booked b2's recognizability scoping as "the thinnest licensed margin in §5"; now that §4 ¶5 carries `for a reading` too, b2's recall is verbatim rather than approximate and the margin is wider than 9.2 assumes.
- **Protected against being spent as a reserve:** §4 ¶6's `Yet no pre-emption saturates the iterability of the marks themselves`. It is now load-bearing for the licence on that paragraph's `arrives already worked over`.
- The 8 inline `^[Verify citation against source manually.]` flags (all §1.2) and the two bibliography TODOs (Husserliana X edition; no Aristotle key) remain 9.2's real work.
