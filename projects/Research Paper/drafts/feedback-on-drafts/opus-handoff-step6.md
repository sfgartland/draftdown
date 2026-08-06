# Opus Handoff Prompt -- Step 6 (written 2026-08-06 at the step-5 boundary)

Paste the block below as the first message of a fresh Opus session in this repo.

---

Continue executing the RePaper revision. Read these in full, in order, before proposing any edit:

1. `projects/Research Paper/drafts/feedback-on-drafts/second-degree-iterability-revision-plan-2026-08-05.md` -- the complete brief; its §1.2 is the standing execution protocol and is not optional.
2. `projects/Research Paper/drafts/feedback-on-drafts/implementation-ledger-2026-08-06.md` -- current task state, word-budget readings, and all booked cross-reference dependencies.
3. `projects/Research Paper/drafts/feedback-on-drafts/batch-rundown-2026-08-06.md` -- what the 6 Aug batch did and which author-calls are provisional.
4. The draft: `projects/Research Paper/drafts/working-draft-repaper.md`.

STATE: plan-§8 steps 1-3 and 5 are complete (committed through 8ebb128; draft at 12,555 words). Your task is STEP 6 ONLY (ledger 6.1-6.6): §1.2 corrections and §1.1 alignment. Do NOT begin step 7 (§0/§5/thesis -- reserved for a Fable session). Do NOT revisit §3/§4 content: the author's batch review and the route-3 word-budget ruling are both pending.

ADVERSARY STRUCTURE (required): before your first proposal, spawn a general-purpose Opus subagent as adversarial reviewer. Its briefing: read the plan, draft, and ledger in full; check every proposed edit against the plan's §3 fixed decisions, §4 governing distinctions, §5 phrase-bank cautions, §6 do-not-claim rules, §7 passage designs, and the §3.12/§3.13 vocabulary rules; respond per proposal with VERDICT (approve / approve-with-changes / reject), numbered objections citing plan sections, and exact alternative wordings; be genuinely adversarial, but do not invent objections. Keep the same agent across passages via SendMessage. Nothing lands without its vet.

WORKING MODE: ask the author at session start whether step 6 runs per-item (propose -> author ruling -> apply) or autonomously (adversary as sole gate, rundown at the end).

PROTOCOL (plan §1.2, non-negotiable): checkpoint-commit the draft by pathspec before the session's first edit; mark every applied edit with an inline backticked `? DRAFT-<date> Claude: <what/why>` marker; never delete an open `?` comment -- mark `? HANDLED <date>` with a short disposition; anchor string-replacements uniquely (the draft reuses marker text across sections); park cut prose to `feedback-on-drafts/parked-prose.md` with origin and date; run `python wordcount_toc.py "<draft path>"` from `scripts/` with its venv active at the step gate and record the number in the ledger's Readings line; match the author's plain academic voice (exemplars: the archived Hegel/rabble and Husserl final papers in `projects/_Archive`, NOT the working drafts); underscore italics (`_x_`); verify textual claims against sources before asserting them.

STEP-6 SPECIFICS already booked in the ledger:
- 6.1: §1.1's closing question must lose the implication that every potential is continuously worked upon.
- 6.2: in `every mark lies open to rewriting from any address`, the defect is `from any address` (universal reachability), NOT `open to` -- repair the modifier, keep the frame (§3.1's licensed `holds them open to recomposition` shares it). Also qualify the end-to-end description; keep the carrier/application distinction functional and per-operation ([^packet-roles]).
- 6.3: distinguish the architecture-wide absence of a central coordinator from local coordinating processes; bound routing's role per open decision 5 (enabling, not the compositional payoff).
- 6.4: the IP paragraph KEEPS its positive formulation (plan §7.3 placement correction) -- the negation already lives in §3.2's B4. Optional author-call: reserve `topology` for §3.2's slogan by re-wording §1.2's `located by the network's own topology alone`.
- 6.5: sync §3.2's surviving `(§1.2)` back-references against whatever changes here.
- 6.6: gate -- wordcount, recorded in the ledger.

CLOSE: commit step 6 by pathspec (draft + ledger + parked-prose), update the ledger statuses, then stop and report. Step 7 waits for Fable.

---
