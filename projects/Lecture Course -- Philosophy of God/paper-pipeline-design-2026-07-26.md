---
id: 202607261451
title: "Paper Pipeline -- Design Spec (abstract to near-submission draft)"
created: 2026-07-26
author: "Claude (approved by Severin Gartland)"
---

# Paper Pipeline — Design Spec

**Status:** approved design, pre-implementation.
**First run:** the Philosophy of God term paper ([[term-paper-marion-kant-intensive-magnitude]], 3000–3500 words).

## Purpose

A reusable pipeline that takes a finished term-paper abstract + outline and carries
it through research, argument construction, and drafting to a near-submission
draft. Runs as a Claude Code skill (`paper-pipeline` in `~/.claude/skills/`)
driving a filesystem state machine: state lives in files, sessions are
disposable, and any fresh session resumes from `pipeline-state.md`.

## Decisions locked during design

- **Autonomy model:** checkpointed. Three user gates (reading list; paper plan +
  objection handling; final draft). Fully autonomous between gates.
- **Output target:** near-submission draft in the author's academic voice,
  calibrated on his existing papers. Not a scaffold, not a dossier.
- **Research scope:** real discovery pass — survey scholarship on the topic and
  run an explicit novelty check on the thesis, not just deep reading of a known
  corpus.
- **Substrate:** Claude Code skill + filesystem state machine. Reuses the
  existing stack: `read-source`, `find-source`, `annas-archive` (gated),
  `philograph`, the DraftDown dialect, and the `generate_draft.py`/
  `lint_draft.py` build cloned from the ReSem paper.

## Working directory layout

Created inside the course project folder at Stage 0:

```
<course project>/term-paper/
├── pipeline-state.md        # current stage, decision log, next action
├── research/
│   ├── reading-list.md      # Stage 1 output → Gate 1
│   ├── quote-bank.md        # verbatim, page-referenced quotes, keyed
│   ├── argument-map.md      # primary argument ↔ source texts ↔ thesis
│   └── objections.md        # referee attacks + rulings on each
├── drafting/
│   ├── paper-plan.md        # paragraph-level plan w/ word budgets → Gate 2
│   ├── style-profile.md     # voice calibration from the author's papers
│   ├── draft.md             # DraftDown; references.bib alongside
│   └── (generate_draft.py, lint_draft.py, templates/ cloned from ReSem)
└── work-reports/            # one report per stage session
```

## Stages

Each stage is one resumable unit: read `pipeline-state.md` → do the work
(fanning out to subagents where noted) → write outputs → update state → stop if
the next step is a gate. Every stage writes a work-report.

### Stage 0 — Intake (no gate)

Parse the abstract + outline. Scaffold `term-paper/`, clone the build pipeline
from the ReSem paper, derive per-section word budgets from the outline summing
to the assignment's word count. Initialize `pipeline-state.md`.

### Stage 1 — Corpus assembly + discovery → **Gate 1**

Two tracks:

- _Fixed track:_ the primary corpus named or implied by the abstract. For the
  first run: Marion on the saturated phenomenon (Being Given Book IV; the
  "Saturated Phenomenon" essay) and CPR B187–294 (Anticipations of Perception;
  the constitutive/regulative passage for the principles, A178–181/B221–224).
- _Discovery track:_ survey secondary literature (`philograph`, vault search,
  web search) with an explicit **novelty check**: has the thesis's objection
  already been made in print? Candidate leads are proposed, never asserted as
  relevant until read.

Output: `reading-list.md` — annotated, each entry tagged with a role
(primary / foil / support / background) and PDF availability via `find-source`.
Missing PDFs are listed for the user; `annas-archive` only with user approval,
per standing rules.

**Gate 1:** user trims/approves the list and supplies missing PDFs. Novelty
alerts (thesis already published) surface here with reframing options.

### Stage 2 — Verified deep reading (no gate)

`read-source` per approved text, each run given an extraction brief keyed to
the thesis (e.g. "what does this text claim about intensive magnitude / the
constitutive–regulative distinction / saturation"). Outputs: `quote-bank.md`
(verbatim quotes, page numbers, stable keys) and per-text argument
reconstructions appended to the bank. Whether to also file vault literature
notes (`nlit` convention) so the research outlives the paper is asked once, at
Gate 1, and logged as a decision.

Establishes the pipeline's central hard rule: **downstream stages may cite only
what is in the quote bank.**

### Stage 3 — Argument construction + stress test → **Gate 2**

1. Synthesize `argument-map.md`: the interlocutor's argument steps, the source
   passages each rests on, and where the thesis bites.
2. **Referee pass:** a fresh-context subagent with no investment in the thesis
   attacks it from the quote bank. Results go to `objections.md`, each with a
   drafted response or an honestly flagged weakness.
3. Expand the outline into `paper-plan.md`: paragraph-level; each paragraph
   carries a function tag (per the function-audit vocabulary), the quote-bank
   keys it will use, and a word budget.

**Gate 2:** user approves the plan and rules on each referee objection. This is
the highest-leverage gate — the paper's philosophical quality is decided here,
not at drafting.

### Stage 4 — Voice calibration (no gate)

Distill `style-profile.md` from the author's own writing (current run: the
ReSem and RePaper drafts, plus the two reflection notes in the course folder —
same course, same register): sentence rhythm, hedging habits, connectives,
footnote practice, citation style, and a blocklist of LLM tells (per standing
style feedback). Select few-shot excerpts to embed in drafting prompts.

### Stage 5 — Section drafting (no gate)

One section per run. Inputs: that section's slice of `paper-plan.md`, the
relevant quote-bank entries, `style-profile.md`, and previously drafted
sections for continuity. Rules:

- Citations only from the quote bank, with page numbers.
- Anything uncertain becomes a `` `? ...` `` draftnote, never a confident
  sentence.
- Lint after each section; per-section self-audit against the plan's function
  tags.

### Stage 6 — Global revision loop → **Gate 3**

Bounded, max 3 iterations:

- Continuity/transitions pass over the whole paper.
- Trim to budget (draftdown word counter; NB its known backtick/fence bug).
- Rubric scoring: thesis clarity, textual grounding, objection handling, voice
  fidelity (adapting the plan-evaluation-rubric pattern).
- **Citation spot-check subagent:** re-opens the PDFs and verifies ~10 random
  quotes verbatim.

Stop when the rubric plateaus or the cap hits. Build annotated + clean PDFs.

**Gate 3:** deliver draft, builds, and a final work-report: rubric trajectory,
unresolved draftnotes, the referee's remaining worries, spot-check results.

## Cross-cutting mechanics

- **State file:** `pipeline-state.md` holds current stage, a dated decision log
  (including gate rulings), and a "next action" line. The skill's core loop is:
  read state → execute → update → stop at gate.
- **Hallucination control, two layers:** (1) the quote bank is the only
  citation source — mechanically checkable: every `[@key, p. N]` in the draft
  must match a bank entry (lint extension); (2) the Stage 6 verbatim spot-check
  against the PDFs.
- **Git protocol:** checkpoint-commit before every drafting/revision pass
  (adapting the standing draft-edit protocol). Inline `? DRAFT-<date> Claude:`
  markers are *not* used here — the whole document is pipeline-authored, so
  provenance lives in work-reports and the quote bank instead; the marker rule
  continues to apply when editing the author's own hand-written drafts.
- **Cost tiering:** extraction on cheaper models (as `read-source` already
  does); argument construction, drafting, and revision on the strongest model.
- **Failure modes:** missing PDF → parks at Gate 1. Thesis already published →
  novelty alert at Gate 1 (or Gate 3 if found late), with reframing options.
  Rubric non-convergence → deliver with honest report, never loop past cap.

## Skill interface

- Invocation: `/paper-pipeline` in a session whose working directory is (or
  names) the course project folder containing the abstract.
- First invocation runs Stage 0; every later invocation resumes from
  `pipeline-state.md`.
- At a gate the session stops with a compact gate report; the user's ruling
  (typed in reply, or on next invocation) is logged to the decision log before
  work continues.

## Known limits (accepted)

- **Voice** is the weakest link: near-submission fidelity is where LLM drafts
  most often fail. Mitigation is structural — the tighter the Gate 2 paragraph
  plan, the less argumentative work the prose has to invent — plus the style
  profile. Residual risk accepted.
- The referee pass bounds the paper's philosophical depth; user attention at
  Gate 2 is the main input to quality, by design.
- The rubric is a plateau detector, not a grade predictor.

## Out of scope

- No automatic submission/export beyond the existing build pipeline.
- No autonomous downloading of sources (standing find-source rules apply).
- No editing of the author's other drafts or vault notes outside `term-paper/`
  (vault literature notes in Stage 2 are additive only).
