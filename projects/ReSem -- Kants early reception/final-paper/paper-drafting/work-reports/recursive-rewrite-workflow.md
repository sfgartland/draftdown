---
id: 202607101430
title: "Recursive Rewrite Workflow: human-agent collaboration"
created: 2026-07-10
updated: 2026-07-10
tags: ["#ReMA/coursework/resem-early-reception-of-kant"]
upstream:
  - "[[draft.md]] the paper being rebuilt"
  - "[[work-reports/binaries-map.md]] conceptual distinctions to simplify and test"
  - "[[work-reports/revision-plan-3.md]] source of proposed edits and verified quotations, not the governing sequence"
---

# Recursive Rewrite Workflow

## Purpose

This is an adaptive workflow for revising the paper without locking its final
architecture before the central argument has been tested. It replaces a
task-by-task global rewrite plan with a sequence of local rewrites, each checked
against a small live record of the paper's argument.

The workflow is recursive, not improvised. A later section may cause an earlier
section to be revisited, but only when it changes an established dependency.

## Operating principles

1. Revise from proof to prose. No sentence-level polish substitutes for an
   explicit argument, textual warrant, and defined term.
2. Keep a distinction between established claims, promising possibilities, and
   material deferred from the paper. A promising possibility cannot carry an
   inference.
3. Treat `revision-plan-3.md` as a repository of proposals, quotations, and
   compression ideas. Do not treat its locked architecture or task order as
   binding.
4. Keep the paper's conceptual apparatus smaller than the drafting apparatus.
   Internal diagrams and labels may aid revision without appearing in the final
   prose.
5. Revisit completed text only when a higher-level decision invalidates its
   function, evidence, terminology, or interface with an adjacent section.

## Live argument record

Maintain the following short record at the top of this document or in a linked
state note. Update it after every completed section cycle.

### Current thesis

Schelling's account of nature's form-producing activity makes the conditions of
a natural product's spatiotemporal determinacy internal to nature. That activity
becomes transparent only in self-consciousness; its authority is therefore not
regional in the sense Grant requires.

This is a working thesis, not an unalterable conclusion. The core form argument
must establish it or require it to be narrowed.

### Argument status

| Status | Meaning | Treatment |
|---|---|---|
| Established | Textually warranted and needed by the current argument. | May support later inferences. |
| Provisional | Plausible but needs textual or conceptual verification. | State as a question or qualify it; do not build on it. |
| Deferred | Worth preserving but not needed for this paper. | Move to a research note or footnote only when necessary. |
| Cut | Does not advance the current proof or cannot be warranted within scope. | Remove from the paper while preserving the idea elsewhere if useful. |

### Terms currently in force

- `form-producing activity`: the working name for nature's activity insofar as
  it yields determinate products. Its exact relation to the forms of intuition
  remains a central proof obligation.
- `operative`: the proposed nature-wide exercise of the formative function.
- `transparent`: the proposed self-conscious realization of that function in the
  subject.
- `universal organism`: nature as a self-containing whole, not a giant living
  individual.
- `finite organism`: a living individual maintaining itself against an outside.
- `organic self-relation`: the formal structure whose scope across the potencies
  remains at issue.

Do not introduce further standing labels without retiring or sharply delimiting
an existing one.

### Current open questions

1. Do Schelling's texts establish identity, a potency relation, or only a
   parallelism between nature's constructed forms and forms of intuition?
2. Can the operative/transparent distinction be derived from the texts rather
   than introduced as a solution to Grant?
3. Does chemical intussusception have a limited illustrative role, or can it
   establish a warranted relation to finite and universal organism?
4. Does the universal-organic claim require strong Kantian whole-part
   reciprocity, or only a non-vitalist formal self-relation?
5. What precisely makes the two sciences mutually necessary without claiming
   circular metaphysical grounding?

## Recursive section cycle

Every section is revised through the following cycle.

### 1. Diagnose

Write a short section brief before editing:

- its one required function in the whole paper;
- claims it must establish, and claims it must not assume;
- primary texts and secondary positions it must use;
- dependencies inherited from the preceding section;
- consequences it creates for the next section;
- target length.

### 2. Decide

Classify the section or its paragraphs as keep, compress, rebuild, split, merge,
defer, or cut. Record why. No large edit begins until this decision is explicit.

### 3. Rewrite

Write clean prose for the agreed function. Preserve user comments in the working
source until their content has been addressed, but do not allow comment handling
to determine the paper's structure.

### 4. Verify locally

Check:

1. Argument: is the principal inference explicit and non-circular?
2. Evidence: does each central claim have appropriate textual support?
3. Terms: do key terms match the live argument record?
4. Scope: does the section stay within its own task and budget?
5. Prose: do quotations receive explanation rather than perform the argument by
   themselves?

### 5. Integrate

Read the revised section with the preceding and following sections. Update the
live record with any changed terms, newly established claims, failed claims, or
new dependencies. Choose the next section only after this check.

## Human-in-the-loop design

The human role changes with the level of revision. The agent should not seek
approval for routine wording, citation formatting, or compression; it should ask
for human judgment where interpretation, ambition, or disciplinary risk is at
stake.

### Stage A: Architecture and stakes

**Human decides:**

- the paper's ambition and strongest defensible thesis;
- which scholarly disagreement is worth entering;
- what is outside the paper's scope;
- whether a key interpretive risk is worth taking.

**Agent does:**

- map argumentative possibilities and their costs;
- distinguish what the sources establish from what would be a reconstruction;
- propose a short section brief, not a full immutable plan.

**Gate:** approve the section's function and the standard of proof before a
substantial rewrite.

### Stage B: Core proof construction

**Human decides:**

- whether evidence supports a strong claim, a narrowed claim, or a retreat;
- how much interpretive reconstruction is acceptable;
- which counterargument deserves direct treatment.

**Agent does:**

- build and test the inferential chain;
- identify equivocations, unsupported transitions, and textual counterevidence;
- draft alternative formulations at different levels of ambition.

**Gate:** approve the core inference before edits propagate across the paper. For
this paper, the form-producing activity / forms-of-intuition relation is the
decisive gate.

### Stage C: Sectional argument and interfaces

**Human decides:**

- whether a section's emphasis and scholarly voice serve the intended paper;
- whether optional material (for example, intussusception) earns its word cost;
- whether a new connection changes the paper's intellectual character.

**Agent does:**

- rewrite sections within the agreed brief;
- audit transitions and avoid duplicated argument;
- update the live record after each integration check.

**Gate:** review a concise before/after summary only when a section changes the
thesis, a central term, or the treatment of a major interlocutor.

### Stage D: Compression, prose, and citation completion

**Human decides:**

- final stylistic preferences and any remaining high-stakes phrasing;
- whether a qualification weakens the desired contribution too far.

**Agent does:**

- compress repetition, clarify transitions, standardize terminology, and verify
  citations and bibliography metadata;
- make routine paragraph-level edits autonomously.

**Gate:** final read for argument, length, and voice, rather than approval of
every sentence.

## Checkpoints for this paper

1. **After Section 0:** Does the introduction state one governing problem,
   Grant's challenge, the thesis, and the route of proof without assuming the
   result?
2. **After the central form section:** Does the evidence support a nature-wide
   operative transcendental, or must the thesis be narrowed?
3. **After the organic section:** Does universal/finite organism material advance
   the central proof without vitalism, circularity, or an unearned homology?
4. **After the two-sciences section:** Does the conclusion specify reciprocal
   explanatory necessity without asserting mutual metaphysical grounding?
5. **Final pass:** Are any claims still supported only by a draftnote, a
   speculative analogy, or an unverified citation?

## Stop rule

A section is provisionally complete when it has one identifiable function, an
explicit and supported principal inference, stable terms, a workable transition
to adjacent sections, and a length consistent with the total budget. Reopen it
only if a later checkpoint changes one of those conditions.

## First application: Section 0

Before editing Section 0, prepare a section brief that identifies:

1. the single problem it poses: how a self-explaining nature can account for
   determinate products without making the relevant formative conditions a merely
   local feature of subjectivity;
2. Grant as the immediate opponent; Beiser as the inverse pressure; Berger and
   Barton only insofar as they sharpen later questions;
3. the working thesis and its stated, not assumed, route of proof;
4. material to move, defer, or cut from the current opening;
5. the target word budget after revision.
