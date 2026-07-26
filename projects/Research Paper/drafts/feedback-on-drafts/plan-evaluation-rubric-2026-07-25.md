# Evaluation rubric for the RePaper revision plan — and the plan scored against it (2026-07-25)

_Drafted by Claude (Opus 5). Read for this: `working-draft-repaper.md` (uncommitted working copy, 381 lines; 13,378 countable words on the corrected counter — 13,393 as first measured) in full; `rework-plan-2026-07-19.md`; `section-2-function-audit-2026-07-22.md`; `section-1-function-audit-2026-07-23.md`; `keystone-prep-2026-07-23.md`; `keystone-spec-2026-07-23.md`; `conclusion-respine-spec-2026-07-24.md`; `handover-2026-07-23.md`; `parked-prose.md` (headings); the Wolff triage. The plan corpus was largely written by earlier Claude sessions with your endorsements recorded in it; this is an outside read of it, not a continuation._

**What "the plan" is, for scoring purposes.** Seven documents in a supersession chain: `rework-plan` (governing: refocus + targets + working order) → the two function audits (evidence + verdicts) → `keystone-prep` (decision history + word ledger) → `keystone-spec` (working spec for §0/§5) → `conclusion-respine` (supersedes keystone-spec §3, amends §1/§4/§6). Plus `handover` as the session bridge.

---

## Part 1 — The rubric

Five axes, 27 criteria. Each criterion states a **test** (what you actually check) and a **failure signature** (what it looks like when it is not met). Scale: **Strong** · **Holds** · **Thin** · **Gap**.

The axes are ordered by what they diagnose: A–B ask whether the plan is *true and consistent*; C asks what it *cannot see*; D asks whether it can be *run*; E asks what protects the draft *from* it.

### Axis A — Coherence (does the corpus say one thing?)

| # | Criterion | Test | Failure signature |
|---|---|---|---|
| A1 | Thesis singularity | Is there one governing claim, stated in identical terms wherever it appears — in the plan *and* in the draft's thesis-bearing sentences? | Two live formulations; a plan-level thesis with no draft sentence stating it |
| A2 | Supersession legibility | Can you determine what is current from document headers alone, without reading history? | Two documents claiming authority over the same section; silent obsolescence |
| A3 | Anchor integrity | Do the plan's pointers (line numbers, quoted phrases, footnote names) resolve against the draft *as it now stands*? | Verdicts that must be re-located by search before they can be executed |
| A4 | Sequence singularity | Is there one working order, or are deviations declared and reconciled? | Three orders in three files; a step that is "next" across several sessions without moving |
| A5 | Vocabulary discipline | Do plan and draft use the load-bearing terms in the same sense, with collisions named? | A term retired in the plan still doing work in the draft (or a heading) |
| A6 | Scope stability | Is conceptual machinery being consolidated, or still being added? | New pillars introduced in the closing phase |

### Axis B — Validity (are the plan's claims about the draft true?)

| # | Criterion | Test | Failure signature |
|---|---|---|---|
| B1 | Evidence type per verdict | Is each keep/cut verdict backed by a *named* consumer, or by impression? | "Feels foundational"; cuts justified by word pressure alone |
| B2 | Spot-check accuracy | Sample the plan's factual claims about the draft and check them | Claims that do not survive a look at the text |
| B3 | Provenance discipline | Is user-decided separated from assistant-proposed and from un-reviewed? | A recommendation silently promoted to a premise |
| B4 | Self-correction propagation | When a proposal is refuted, is it retracted *and* its consequences chased through? | A retracted idea surviving inside an endorsed wording |
| B5 | Verification debts | Are textual/citation debts named, and either discharged or honestly carried? | Claims about what a source says with no locator check |
| B6 | Measurement validity | Is the instrument that produces the numbers sound, and are its outputs stable under irrelevant edits? | Totals that move when comments are cleaned |

### Axis C — Blindspots (what does the instrument structurally not see?)

| # | Criterion | Test | Failure signature |
|---|---|---|---|
| C1 | Whole-argument readability | Is there a test for whether the argument *reads*, distinct from whether units are consumed downstream? | A section passing every test and still drawing "hard time following this" |
| C2 | Claim-support | Is there a test asking whether the paper's central positive claim is *established*, not merely deployed? | A self-flagged hole deferred to an unscheduled "larger pass" |
| C3 | External constraints as facts | Are the constraints that define completion (word limit, deadline, reader availability) verified facts or standing assumptions? | A whole workstream justified by an unchecked assumption |
| C4 | Assembly | Is there a step where the independently-rewritten sections are read as one text? | A closeout consisting only of mechanical sweeps |
| C5 | Reader-evidence freshness | Is the reader evidence current with respect to the largest changes? | The W-test running on comments predating the refocus |

### Axis D — Executability (can it be run to the end?)

| # | Criterion | Test | Failure signature |
|---|---|---|---|
| D1 | Budget realism | Does the arithmetic close, and in which direction has it drifted across sessions? | Every session net-adds; a growing menu absorbs the drift |
| D2 | Critical path | Is the bottleneck identified, and is it budgeted for what it must carry? | One section blocking two others while carrying more jobs than words |
| D3 | Decision debt | How many open decisions remain, where do they live, and which ones gate work? | Gates on the largest work item, unresolved for days |
| D4 | Closeout sizing | Is the mechanical remainder counted, or named in a phrase? | "inline `?` sweep" standing for a three-figure item count |
| D5 | Time budget | Does any document contain an estimate against the deadline? | Sequenced work with no schedule |
| D6 | Degradation order | Is it decided in advance what gets dropped if time runs out? | Improvised cutting under deadline pressure |

### Axis E — Robustness (what protects the draft from the plan?)

| # | Criterion | Test | Failure signature |
|---|---|---|---|
| E1 | Load protection | Is there an explicit do-not-cut list that can override the author's own cut instincts? | Seeds cut that a later section demands |
| E2 | Tested-prose protection | Is prose a real reader did not stumble on treated as expensive to change? | Rewriting §1 out of restlessness |
| E3 | Reversibility | Is cut material recoverable? | Deletions live only in git |
| E4 | Error guardrails | Are the specific philosophical errors the framework forbids named as wording rules? | Hylomorphism, hidden-substrate, pre-given subject slipping back in |

---

## Part 2 — The plan scored

### Axis A — Coherence

| # | Verdict | Evidence |
|---|---|---|
| A1 | **Gap** | The refocus was adopted 2026-07-14. Eleven days and ~110 KB of planning later, no sentence of the countable draft states it. §0 ¶7 (L55) still reads "the internet can function as memory despite its distributed recursivity"; the §5 close (L368) states the survival-of-signification version that `conclusion-respine` calls stale one day after it was drafted. `keystone-prep` Part D says this in as many words — so the plan *knows*, which is why this is a gap in execution rather than in analysis. But it is the gap: the refocus is currently a planning-layer object only. |
| A2 | **Strong** | Every document carries a supersession header, and `keystone-prep` was explicitly demoted to decision-history when `keystone-spec` took over as working spec ("Do not draft from it; do not re-litigate what it settles"). The five-deep chain is navigable from headers alone. This is better hygiene than most multi-session revision efforts achieve. |
| A3 | **Gap** | Both function audits and both keystone documents are anchored to line numbers of the *pre-de-noising* draft. The uncommitted 2026-07-24 pass removed ~229 lines; the draft is now 381 lines, so every reference above ~381 is dead (§5's L513/L521–529/L556/L562–564; §4's L477) and everything below is shifted (§3.2 beat 3 "L406" → L277; §4 ¶3 "L466" → L315; §1.1 "L111" → L84). The audits' entire value is their line-level precision, and it has been silently invalidated. Compounded by the known duplicate-anchor problem in the draft. |
| A4 | **Thin** | Three working orders: `rework-plan` §7, `keystone-spec` §6, `conclusion-respine` §6. Each deviation is declared and argued, which is the right practice. The cost shows in one place: §0, designated "the keystone; every downstream cut decision is made against it," has been displaced twice and now sits fifth of six. The stated justification (the five anchors decouple §0 from §5) is sound, and §2's cuts still follow §0 in all three orders — so the original rationale survives. But §0 has been "next" for six days. |
| A5 | **Thin** | Good discipline in the plan (recursive/recurrent reserved correctly per your margin note; "electromagnetic potential" retired; "ipseity" put on hold with the Husserl/Ricoeur collision documented). Two leaks into the draft: §3's heading still reads "to the self-temporalizing **system**" while `conclusion-respine` §4 rules "self-temporalizing individual" and "recurrent-causal individual" out as violations of the quasi-object finding; and the paper's **title** — "Self-Writing Memory" — announces the pre-refocus thesis. D3 (title decision) is listed "live" in `rework-plan` §8 and appears in none of the three working orders. |
| A6 | **Thin** | `conclusion-respine` §2 adds two pillars (P1 enacted syntax, P2 tendential unity) plus the quasi-object grounding and transductive stratification, requiring +270–300 words of *new upstream body edits* at four sites. The diagnosis behind it is right — a conclusion that introduces machinery is a defective conclusion, so development moves upstream — and P1 discharges three of your long-standing margin notes, so it earns its keep. But the direction of travel four weeks out is expansion of the conceptual base, not consolidation. |

### Axis B — Validity

| # | Verdict | Evidence |
|---|---|---|
| B1 | **Strong** | The six-test rubric (L/T/R/W/S/E, **L before E**) requires a *named* downstream consumer before a unit counts as load-bearing, and explicitly disqualifies "feels foundational." The dependency traces were actually run, backwards from consumers, at line level (§2 audit §3; §1 audit §2). The S-test (setup obligations override cut instincts) catches the failure mode that ruins most cut passes. This is the best artifact in the corpus. |
| B2 | **Strong** | Sampled and confirmed. The §1 audit's highest-priority finding is real: §1.1 (L84) says hyper-textuality "describes the **synthesis** of the experiential manifold," and §0 (L53) says "the transcendental **synthesis** these dynamics condition," while §2.1 (L167) and §4 (L321) both say "**not** consciousness's act of synthesis **but the field**." Two sites hand a sceptic the strong claim two later sites disown. _Added after audit: there is a **fifth** site, and it is the worst-placed one — §4's own subtitle, "§4 Hyper-Textuality: **distributed temporal synthesis**" (L309), asserts in a heading precisely what §4's body disowns twelve lines later. Flagged nowhere in the plan corpus; the §1 audit's "two sites" repair is therefore under-scoped._ Spot-checked dependency claims (§3.2's three-features re-read; §4's phonograph back-reference; `[^productive-epoche]`'s suspension/appropriation split) all hold. |
| B3 | **Strong** | Per-round endorsement ledgers distinguishing **user-endorsed** / **my proposal** / **NOT reviewed** (§1 audit §§11.0, 12.0, 13.0; `handover` §2). The handover opens by telling the next agent not to treat un-reviewed items as settled. This is the discipline that prevents an assistant's suggestion becoming a silent premise, and it is applied consistently. |
| B4 | **Strong** | Retractions are recorded with their reasons and chased: the three-grade withdrawal gradient dropped after your rock-in-the-road objection, replaced by the two-term dead/live interval; the après-coup mapping conceded and repaired as *tensed* givenness rather than hiddenness (§1 audit §12.4); the platter/positional-identity conflation split correctly (§10.1). §14 note 4 then diagnoses the *shape* shared by all three errors — proposals not checked against your existing corrections — and turns it into a constraint on proposal generation. |
| B5 | **Strong** | TT2 p. 241 verified against the PDF and the spliced quote repaired; Husserl "ipseity" checked in Steinbock with index locators; Ricoeur actually read (Introduction + Fifth/Sixth Studies) and the route **closed** on the evidence rather than kept as an attractive lead. Carried debts are named and counted: 8 "verify manually" citations, with the priority pair (Tanenbaum p. 449, pp. 378–380) identified because §3.2 consumes them verbatim. |
| B6 | **Gap** | `wordcount_toc.py` mis-attributes draftnote text as body prose when a fenced draftnote contains backticks: the inline-code pass runs before fence extraction, so backtick parity can break the fence match. Measured against the committed baseline (`0063281`, the plan's 12,708): **420 words of leakage, localized entirely in two rows** — §3 intro (194) and §5 (226). Everything else measured correctly. Consequences below (Part 3, finding 1). Fix is one line: strip `draftnote`/`keepnote` fences line-wise *before* the inline-code pass. |

### Axis C — Blindspots

| # | Verdict | Evidence |
|---|---|---|
| C1 | **Gap** | All six rubric tests are internal-consumption tests. A unit can pass L/T/R/W/S/E and still be unreadable, because "consumed downstream" is not "intelligible on first pass." Wolff #26 ("hard time following the whole section") is a whole-argument complaint, and the plan answers it with compression plus one motivation sentence — which addresses cost, not comprehensibility. Tellingly, the audits' single best finding (B2 above) came from a consistency check *outside* the rubric, not from any of its six tests. |
| C2 | **Gap** | The §3-intro draftnote flags the paper's central convergence claim as unearned: §3.2 "asserts 'concretion at the register of signs' … but doesn't yet demonstrate _that_ concretion-as-such becomes mnemonic rather than merely being recurrent causality applied to marks. Flag for the larger argumentative pass." No plan document schedules that pass. `conclusion-respine` b4 handles the convergence by *restating* it in §5 ("the network's material becoming and its manner of retaining are one operation") — a harvest of a claim the body has not established. Your own §5 margin note makes the same point about the après-coup resolution ("needs a lot more work if it is to hold water"), and the respine answers it with a level-distinction and "no §3/§4 surgery needed." That may well be the right call, but it resolves a substantive worry by clarification. |
| C3 | **Gap** | Whether the word limit counts footnotes has been an open question since 2026-06-12 and is still carried as an assumption ("assume they do", `rework-plan` §1). It decides ~1,400 words of work: body prose alone is **11,968** — at the limit; body plus named footnotes is **13,393** — 1,393 over. The entire closure menu exists to close a gap that exists only under the inclusive reading. This is checkable in minutes against the ReMa handbook or one email, and it is the highest-leverage unresolved item in the project. The August deadline appears in no plan document at all. |
| C4 | **Gap** | All three working orders end at mechanical closeout (locators, `?` sweep, wordcount, lint). There is no whole-draft continuous read. By the plan's own dependency traces the paper carries 30+ named cross-section couplings, and §0, §2 intro, §2.1, §2.2, §4, §5 and §1.1 will all be new or restructured prose written in different sessions against successive specs. A read-through is not polish here; it is where the seams are found. |
| C5 | **Thin** | Wolff's comments date from 2026-06-25 on `f92f770` — before the refocus, before §5 existed, before the respine. He does not supervise over the summer. So the W-test runs on evidence that predates every major decision, and no reader will see the refocused paper before the examiner does. The plan uses the W evidence well (§1 audit's asymmetric-risk argument is a good inference from it) but never books the staleness as a risk. |

### Axis D — Executability

| # | Verdict | Evidence |
|---|---|---|
| D1 | **Thin** | The projection is roughly sound because it is *target*-driven rather than baseline-driven: targets 11,700 + identified footnote overshoots 605–735 − closure defaults 470–520 + respine adds 270–300 ≈ **12,100–12,300**, with reserves (menu 3/4/6, ≈ −230) available. So it closes, barely. The drift, however, is monotonic: `keystone-prep` A.3 books nineteen items at net +180 (+80 optional); §5 drafted 62 words over corridor; the respine adds +270–300. Each time the response is to enlarge the closure menu rather than reduce ambition. And the menu's largest item (−250–300 from a footnote-scale pass) asks ~28% compression across ten footnotes that are mostly doing defensive work against named objections — the least safe place to find words under time pressure. |
| D2 | **Gap** | §4 is the bottleneck and is underbudgeted. `conclusion-respine` §6 flipped the order so §4's reprise precedes §5 (correct — §5 consumes its vocabulary), which makes §4 block the conclusion. Into 130–160 words plus a ~70-word unfenced footnote, §4 must take: syntax proper (DOM-per-request worked case), the enacted-syntax definition with OSI cross-ref, the quasi-object clause, the positive redescription (digital "objects" as types of signification), the two-tier sharpening, plus the §2-audit transfer items (pre-composed field as TT3 radicalized; "pre-addressed" named as transductivity; un-bracket `[^epoche-method]`), plus feature-marking by name, plus the conditional restance half-clause. That is eight to ten jobs. `keystone-spec` §3.4 note 5 also admits §4's closing prose "was not in this review's windows" — the blocking section is the least-read one. |
| D3 | **Thin** | ~30 open decisions across four documents (`conclusion-respine` §8: 6; `keystone-spec` §5: 9; §2 audit §12: 4; §1 audit §8: 6; plus `handover` §2's five un-reviewed groups). They *are* consolidated into named lists, which is the right structure. But the §2-audit un-reviewed group **gates** both §0 ¶6 and all of §2 execution — i.e. the largest single work item (~1,575 words of cutting plus a skeleton restructure) has been blocked behind a review since 2026-07-23. |
| D4 | **Gap** | The current draft holds **176 open inline `?`-comments**, 20 fenced draftnotes, 13 TODO/VERIFY flags, 8 unverified citations, 23 named footnotes. "Inline `?` sweep" is one line in the closeout and stands for 176 decisions. Add four cross-site consistency passes the plans identify but do not size: the DR gloss (4 sites), "fabric" (4 sites), mark/token disambiguation, and person (§1.1's "I" vs. downstream "the runner … her", 4 sites). |
| D5 | **Gap** | Not one document contains a date, a session estimate, or a reference to the deadline. Remaining: §0 rebuild (half new), §2 intro rework + ADD ¶, §2.1 TR-first *skeleton* restructure, §2.2 at ~50% cut with restructure, three §3 seeds, §3 intro hinge, §3.1 −276 trim, the §4 reprise, §5 redraft, §1.1 D1 rewrite, §1.2 repairs, a footnote-scale workstream, ~30 decisions, and the closeout above. Sequenced, not scheduled. |
| D6 | **Thin** | Partially present and better than average: the closure menu's reserve tiers (3/4/6 held back) are a de facto degradation order for *words*. There is no equivalent for *scope* — nothing says which of P1, the §4 reprise's ten jobs, the §2.1 restructure, or the D1 rewrite is dropped first if time runs short. Given that §2.1's restructure and §1.1's rewrite are the two items whose value is structural rather than corrective, they are the natural candidates, and saying so in advance would be worth a line. |

### Axis E — Robustness

| # | Verdict | Evidence |
|---|---|---|
| E1 | **Strong** | §2 audit §8 is a do-not-cut list built specifically where *your own* inline flags proposed cutting load-bearing material — the mark/interval sentences (the seed §3.2's TODO names), the field-not-synthesis sentence (§4's payoff), the phonograph sentence (explicitly back-referenced), `[^inorganic-matter]`'s deadness core, the consistency handoff. It also states which of your flagged cuts *were* correct. Exactly the right asymmetry. |
| E2 | **Strong** | §1 audit §7: Wolff made zero comments on §1, therefore changes there spend reader-tested prose and need a traced dependency or a refocus requirement, "not restlessness." It then declines the full example replacement (D1) in favour of rebalancing, on the ground that §1.1 is the most-consumed-per-word prose in the paper (576 words feeding seven named sites). Unusually good reasoning. |
| E3 | **Strong** | `parked-prose.md` as sidecar, with the convention that cuts are relocated rather than deleted, and the rule that un-fencing a parked footnote counts as an add. Makes cutting cheap and reversible. |
| E4 | **Strong** | Guardrails are specific and negative, which is what makes them usable: no hidden-substrate; no "indirect interaction"; syntax enacted not imposed, so "differentiate within" and never "emerge out of", "compose/yield" and never "author"; the dative constraint (added *to the inscriptions*, never a tier added to reality); who-as-effect wording, never a pre-given we relocated; recognition-not-deduction for every method employment; modesty. Each names a specific error the framework forbids. |

**Tally (corrected 2026-07-25 after audit — the original count was wrong):** Strong 10 · Holds 0 · Thin 7 · **Gap 10**, over **27** criteria (A:6 B:6 C:5 D:6 E:4). The Gaps are A1, A3, B6, C1, C2, C3, C4, D2, D4, D5. The Strongs cluster in B and E (validity and protection); the Gaps cluster in C and D (blindspots and execution). _The first version of this line said "24 criteria, 11/0/7/8" and Part 5 then enumerated only eight Gaps, dropping **C1** (whole-argument readability) and **D2** (the §4 bottleneck) — the two this document elsewhere calls the costliest blindspot and the critical-path risk. The plan is worse off by this instrument than the original summary reported._

---

## Part 3 — Findings from applying the rubric

**1. The counting instrument was unsound, and two ledger rows are wrong.** `wordcount_toc.py` counted 420 words of draftnote text as body prose in the committed baseline, all of it in §3 intro (194) and §5 (226). _[FIXED 2026-07-25, same session: fence extraction now runs line-wise before the inline-code pass. A second, worse bug was found and fixed in `scripts/draftdown.py`, which `generate_draft.py` uses for the commit-history counts — it counted footnote **ids** instead of bodies (48 words instead of 1,392), so every generated PDF's word figure was ~1,300 low. Both counters now reconcile exactly, and `lint_draft.py` gained three rules against the formatting practice that caused it. **Corrected figures: baseline `0063281` = 12,275, not 12,708; working draft = 13,378 (11,968 body + 1,410 named footnotes).** All numbers below are the pre-fix measurements; the conclusions are unchanged.]_ Two live consequences:

- **§3 intro is 196 words, not 390.** `rework-plan` §6 sets its target at ~350 as a −40 trim; `keystone-prep` A.2 books it at zero delta. In fact it is ~150 words *below* target. Either the target should drop to ~200 and the 150 be booked as headroom, or hitting ~350 is a +154 unbooked add. A decision is owed before the §3-hinge rewrite.
- **§5's growth was under-booked by ~224 words.** The statement of intent was ~159 words, not 383, so the plan's "§5 383 → 1,200 = +817" was really +1,041. The drafted §5 (1,262) measures cleanly.
- **Any future reconciliation against 12,708 will read ~420 words of savings that were never made.** The A.2 table is the ledger's fixed point; correct it before the next reconciliation, and re-run `wordcount_toc.py` only after fixing the fence-stripping order.

**Decomposition of the 433-word baseline correction (added after audit — do not treat 12,275 as a pure bug fix).** 12,708 → 12,275 is three effects, not one: **−420** the fence-leak bug; **+83** heading text now counted; **−96** footnote reference markers no longer counted. The latter two are *definition* changes, and they move every per-section row by up to ±18 words (§1.1 576→583, §2.2 2063→2050, §3.2 2218→2200). Consequence: comparing new-tool numbers against the rework-plan / keystone-prep targets mixes a bug correction with a changed accounting basis. When rebuilding A.2, record the per-row heading delta so the two effects stay separable — and note that §3 intro is **196 body words / 206 as the tool now prints it**; the ~350 target was set on the old no-heading basis, so the +154-expansion point stands but the comparator must be stated.

Corrected picture (post-fix figures): baseline was **12,275**, current is **13,378**, so the draft has grown ~1,100 words (all of it §5) and no body cuts have yet been executed. The projection still closes because it is target-driven — but the plan's self-assessment ("roughly no net reduction") was, if anything, generous.

**2. The refocus has not touched the draft.** Verified: §0 ¶7 and the §5 close are the only two sentences that state a thesis, and both state a superseded one. Everything the refocus has produced so far is planning-layer. This is the single highest-value execution item, and it is cheap: `keystone-spec` §1's five-anchor settling session is designed exactly for it and is not blocked by the §2 gate.

**3. The audits are anchored to a draft that no longer exists.** Line references across four documents point into the pre-de-noising text. Before the §2 execution session, spend twenty minutes re-anchoring the §2-audit verdict table to quoted phrases rather than line numbers — the verdicts are sound, but they are currently not directly actionable, and the draft's known duplicate anchors make search-and-edit risky.

**4. The paper's central positive claim carries a self-flagged hole that nothing schedules.** That concretion *becomes mnemonic* rather than merely being recurrent causality applied to marks (§3-intro draftnote) is the convergence the whole architecture turns on. The plan's only treatment of it is `conclusion-respine` b4, which harvests it in the conclusion. If that flag is right, §5 will be cashing a cheque §3 has not written; if it is wrong, the flag should be retired with a reason. Either way it belongs on the working order, not in a draftnote.

**5. §4 is the bottleneck, underbudgeted, and least read.** Eight to ten jobs in ~150 body words plus a ~70-word footnote, blocking §5. Either raise §4's budget (the target is ~1,000 against a current 903; the reprise as specified needs closer to 250 than 150) or split the reprise: syntax + positive redescription now, the §2-transfer items as one-clause markings, Hui-at-depth left to §5's horizon clause where it already lives.

**6. Three completion constraints are unverified or absent.** Whether footnotes count (decides ~1,400 words of work); the deadline (absent from every document); the title (announces the pre-refocus thesis, listed live in `rework-plan` §8, scheduled nowhere).

---

## Part 4 — What is genuinely strong and should be protected

Stated separately because the Gaps above are all in the operational layer, and it would be easy to read the scorecard as harder on the plan than it deserves.

1. **The L-before-E rubric with named consumers.** Falsifiable keep/cut criteria. It is the reason the cut plan does not read as vandalism, and it is reusable — it is what I used as the base for Axis B here.
2. **Dependency traces run backwards from consumers, at line level.** Thirty-plus couplings documented. This is the work that makes a 1,575-word cut in the most heavily-referenced section survivable.
3. **The do-not-cut list, built against the author's own instincts.** Rare and correct.
4. **Endorsement ledgers and the un-reviewed category.** The mechanism that keeps assistant proposals from becoming premises.
5. **Recorded, propagated self-correction — including the meta-diagnosis.** The retracted gradient, the après-coup repair, the platter conflation, the Ricoeur route closed on evidence after actual reading. And §14 note 4 identifying the common shape of the three errors and converting it into a constraint. That is the corpus at its best.
6. **Verification actually performed.** TT2 repaired against the PDF; Husserl's "ipseity" checked in Steinbock with page locators; Ricoeur read and the attractive route *declined*. Carried debts named and prioritized by what downstream consumes verbatim.
7. **Negative guardrails naming specific forbidden errors** (E4) — and the terminology hygiene that answers your own recurrent/recursive margin note.
8. **The respine's self-criticism.** Recognizing one day after drafting §5 that a conclusion introducing machinery is defective, and paying for a respine rather than defending the draft.
9. **Parked-prose as convention**, with un-fencing counted as an add.

---

## Part 5 — Verdict: how well suited is the plan to bringing the draft to completion?

**As a diagnosis of what the draft needs: very well suited.** I checked its claims against the text and they hold, including the one that matters most (the synthesis/field contradiction at §0 L53 and §1.1 L84 against §2.1 L167 and §4 L321). It knows what each section owes the others, which of your own proposed cuts would break something, and where the refocus has and has not landed. The analysis is done, and it is good.

**As a content specification: well suited with one overload.** §0, §5, and the §2 cuts are specified to the sentence, with budgets, guards, and open items marked. §4 is the exception — specified as densely as the others but funded at a fraction of what it must carry, and now on the critical path.

**As a plan for reaching a submitted paper: under-specified, and the shortfall is operational rather than analytical.** The **ten** Gaps are: the thesis still unwritten in the draft (A1); the audits' anchors stale (A3); the counting instrument unsound (B6); no test for whether the argument *reads* (C1); the central convergence claim unscheduled (C2); the word-limit question unverified (C3); no read-through (C4); §4 overloaded on the critical path (D2); the closeout under-sized by two orders of magnitude (D4); no schedule (D5). None of these requires more analysis. All of them are the kind of thing that gets discovered in the last week.

**Two structural risks worth naming.** First, the planning layer has outgrown the drafting layer: ~110 KB of specification against one section drafted (and immediately respined) since the refocus. The corpus is high-quality, but each session has added more decisions than it has closed, and the closure menu has absorbed the drift each time rather than the ambition being cut. Second, everything since 2026-06-25 is unreviewed by anyone but you, and no reader will see the refocused paper before the examiner — which makes C1 (whole-argument readability) the blindspot that costs most, since it is the one a reader would have caught.

**The minimal amendment set** — six items, in this order, none of them large:

1. **Verify whether footnotes count.** Minutes of work; decides whether ~1,400 words of cutting is required at all. If they do not count, the draft is already at the limit and the closure menu can be stood down, which changes the shape of everything below.
2. ~~**Fix the fence-stripping order in `wordcount_toc.py`**~~ — **DONE 2026-07-25** (plus the `draftdown.py` footnote-id bug and three new lint rules). Still owed, and now cheap: **correct A.2's §3-intro and §5 rows against the new baseline of 12,275, and settle the §3-intro target** (196 actual vs. ~350 planned).
3. **Run the five-anchor settling session and write the thesis pair into §0 ¶7 and §5's close.** Not blocked by the §2 gate. It makes the refocus real in the draft for the first time and is the precondition for judging every remaining cut.
4. **Clear the §2-audit un-reviewed group.** It gates §0 ¶6 and the largest work item in the project.
5. **Put two missing items on the working order:** the §3 convergence flag (demonstrate, or retire with a reason), and the title decision. Re-anchor the §2-audit verdicts to quoted phrases while you are there.
6. **Add a schedule and a read-through, and decide the degradation order in advance.** Date the remaining steps against the August deadline; reserve a whole-draft continuous read *before* the mechanical closeout, not after; and name now which items are dropped if the schedule slips — §2.1's TR-first restructure and §1.1's D1 rewrite are the two whose value is structural rather than corrective, and therefore the honest candidates.

With those six, the plan is well suited to finishing the paper. Without 1, 2, and 6 in particular, the risk is not that the paper comes out badly argued — the analysis is too good for that — but that it arrives at the deadline with the strongest sections rewritten, the seams unread, and words cut from the footnotes that were defending it.
