# Cleanup report — 2026-08-05

_Review of the whole planning layer (`feedback-on-drafts/` + loose files in `drafts/`) against the current draft at `ba695d9`. 87 items reviewed by four subagents; verdicts reconciled and spot-verified. Supersedes `plan-cleanup-report-2026-06-12.md`, which is itself on the delete list._

**Governing principle:** verdicts split by document _type_, not by date. Verified citation ledgers and quote harvests survive the repivot because the pages they verify are still the pages cited. Plans, edit logs, and word-budget triage do not, because the prose they plan has been rewritten two or three times since.

**Tally:** 30 keep · 14 archive · 43 delete. **Executed 2026-08-05** — see the execution record at the foot of this file for the three deviations from the list as first drafted.

---

## KEEP (24)

### Governing docs — what a new session reads

| File | Why |
|---|---|
| `handoff-2026-08-02.md` | Current entry point; `prompt-from-0208.md` sends every session here first |
| `section-2-job-description-2026-07-28.md` | Governing statement of what §2 is for |
| `section-3-job-description-2026-08-02.md` | Same for §3; explicitly supersedes all prior §3 planning |
| `parked-prose.md` | Live sidecar, appended through 2026-08-03; never delete per convention |

### Verified citation ledgers — still backing live citations

| File | Backs |
|---|---|
| `automatic-society-locators-2026-06-11.md` | AS p.39 → live `[^stiegler-IP-milieu]`; four further verified passages unused |
| `russell-2006-skim-2026-06-11.md` | pp.48/51/52 → live `[^OSI-model-imagination]` |
| `sec-limited-inc-verification-2026-06-11.md` | _Limited Inc_ p.7 "death of the addressee" |
| `simondon-meot-verification-2026-06-11.md` | MEOT pp.26/59/63/66–67 → live §3.1 |
| `simondon-meot-verification-2026-06-14.md` | Extends the above (pp.227–230); not a replacement |
| `derrida-iterability-presence-verification-2026-06-14.md` | `@derridalimited` pp.7/10/12, `@derridagramm` p.90 |
| `og-sm1-locators-verification-2026-06-12.md` | SM1 pp.70–71 → `[^stiegler-control]`. **Also records a p.90/p.91 drift in the _Of Grammatology_ "liberation of memory" cite — worth resolving** |
| `husserl-retention-citation-verification-2026-06-15.md` | Hua XI was a miscitation; Hua X §§11–16 is correct. Its own TODO (switch to the German Husserliana edition) is still open |
| `citation-verification-report-2026-06-17.md` | `[@tt1, p.77]`, `[@huiRecursivityContingency2019, p.211]` → live §4 |
| `tt1-quotes-for-section2-1.md` | Verified TT1 quote bank; called "extremely useful" as recently as 07-29 |
| `tt1-quotes-for-section2-2.md` | Companion bank |
| `tanenbaum_temp.txt` + `tanenbaum_pages.txt` | Covers pp.377–476; the `@tanenbaum2021networks` pp.378–380 cite is one of **5 open `? Verify citation` markers**. Keep until that task closes |

### Supervisor record — primary, irreplaceable

| File | Why |
|---|---|
| `Severin Gartland -- repaper-draft-721a23f -- from Wolff -- plain-text-comments.txt` | Round 1, with your own interleaved responses — that pairing exists nowhere else |
| `repaper-f92f770-feedback-from-Wolff.md` | Round 2, greppable pandoc conversion |
| `repaper-f92f770_Severin-Garland_170626-feedback from Wolff.docx` | Round 2 original with tracked comments. _One subagent called this redundant with the .md; I disagree — it is the primary artifact and costs 68 KB_ |
| `wolff-feedback-2026-06-25-comments-digest.md` | The working digest; cited by name in every July doc |

### Live open questions

| File | Why |
|---|---|
| `post-meaning-first-intro-audit-2026-07-28.md` | **Upgraded from archive.** Three items verified still unresolved today: (1) §1's title still reads "Cyber-experience and the architecture of cyberspace" despite the audit flagging both coinages as unintroduced under a meaning-first §0; (2) "electromagnetic potentials" (§0, ×4) vs. "magnetization states / charge trapped in a cell" (§5 b1) — the flagged DECISION NEEDED; (3) §5 b1's "This paper set out from... the cybernetic inscription" is false — §0 opens on the café hook |
| `hui-positioning-research-2026-06-13.md` | Direct ancestor of `[^hui-roles]`; still cited as the vault's position |
| `font-comparison/` | Font packages in `templates/titlepage-kuleuven.tex` are still commented out — decision genuinely open |
| `stiegler-sources/` | Split TT1 chapter PDFs; the most-cited source, no other copy in the vault |
| `frontpage-bg.png` | Live `$else$` branch in `template_repaper-draft1.tex` |
| `templatetitlepageresearchpaper.docx` | **Untracked and unique.** The institutional form `titlepage-kuleuven.tex` recreates. `git add` this |

---

## ARCHIVE (18) — dead as plans, hold reference value

Proposal: move to `feedback-on-drafts/_archive/`.

**Unused research (never executed, not duplicated anywhere):**
- `other-traditions-positioning.md` — Latour/Borgmann/Kittler appear nowhere in the draft; diagnoses a missing determinist foil
- `post-2003-stiegler-engagement.md` — 7 of 8 book dossiers unused
- `post-phenomenology-engagement.md` — Verbeek footnote is live; the multistability derivation never deployed
- `ricoeur-stiegler-derrida-textual-findings.md` — verified findings, no Ricoeur cite in the draft
- `derridean-response-to-wolff-symbolic-gap.md` — conclusions live (`restance`, the grammè ring-closer); the reasoning chain may matter at defence
- `section-1-2-interlocutors-citable-material-2026-06-06.md` — Galloway/Floridi/Bratton quote bank; the footnote it fed was cut 08-02 but parked as "can return respun"

**Architecture of record for live sections:**
- `section-3-1-rebuild-draft-2026-06-16.md` — the beat-map the live §3.1 still follows
- `section-3-2-DR-rebuild-2026-06-16.md` — "process-stability", "mark and interval", "who-lessness" are still §3.2's vocabulary

**Spent July work with residue or evidence value:**
- `section-2-function-audit-2026-07-22.md` — the "evidence base" its own successor cites
- `section-1-function-audit-2026-07-23.md` — 56 KB dependency trace; §1 respine (08-04/05) appears to have re-derived independently
- `argument-soft-spots-2026-07-25.md` — item 5's "kind not degree → _Potenz_" is verbatim in §4; item 3's Simondon techno-geographic residue never resolved
- `conclusion-complex-decisions-2026-07-26.md` — item 4's Aristotle _Physics_ II.1 anchor still PENDING; the mnemotechnology locator work lives only here
- `simondon-tt1-keying-verification-2026-06-15.md` — all fixes executed; audit trail only

**Style:**
- `styleguide-prompt.md` — general voice guidance outlives the dead arbiter loop. _Caveat: calibrated to a June draft state; may mislead if reused uncritically_

---

## DELETE (45)

All tracked in git except where noted, so all recoverable by `git show`.

**June — superseded plans and edit logs (25):**
`the-how-question-philosophical-strategy.md` · `pre-drafting-structural-questions-2026-06-05.md` · `1-2-interlocutors-positioning-handoff-2026-06-06.md` · `section-2-3-object-system-collapse-2026-06-08.md` · `section-3-4-conceptual-deployment-and-methodology-enactment-2026-06-08.md` · `section-2-2-method-overhaul-plan-2026-06-10.md` · `batch-b-edit-log-2026-06-11.md` · `full-draft-review-batched-revision-plan-2026-06-11.md` · `draftnote-changelog-2026-06-12.md` · `remaining-cut-candidates-2026-06-12.md` · `plan-cleanup-report-2026-06-12.md` · `section-3-comment-resolution-plan-2026-06-12.md` · `section-2-1-tertiary-retention-integration-plan.md` · `section-3-1-and-draft-revision-plan.md` · `wolff-feedback-revision-plan.md` · `section-3-4-roadmap-2026-06-13.md` · `sign-paradigm-spine-integration-2026-06-13.md` · `section-3-comment-resolution-edit-log-2026-06-13.md` · `section-3-5-revision-plan-2026-06-14.md` · `ousia-gramme-research-brief-2026-06-15.md` · `section-0-2-revision-plan-2026-06-15.md` · `section-3-5-revision-report-2026-06-15.md` · `section-3-5-style-fix-plan-2026-06-15.md` · `full-draft-review-fixplan-2026-06-15.md` · `husserl-hua-citation-decision-2026-06-16.md`

**June — comment-triage plans keyed to the dead §3.1–§3.5 scheme (3):**
`sections-0-1-revision-plan-2026-06-16.md` · `section-2-revision-plan-2026-06-16.md` (successor states verbatim: "stays superseded") · `section-3-revision-plan-2026-06-16.md`

**July — self-superseded specs (8):**
`rework-plan-2026-07-19.md` · `handover-2026-07-23.md` · `keystone-prep-2026-07-23.md` (its own successor: "do not draft from it") · `keystone-spec-2026-07-23.md` · `conclusion-respine-spec-2026-07-24.md` · `plan-evaluation-rubric-2026-07-25.md` · `section-2-cut-execution-plan-2026-07-28.md` (ledger fully RULED/APPLIED) · `handoff-2026-07-29-section-2-1.md` (**downgraded from archive** — its one residue item, the Aristotle bib TODO, lives in the draft itself at line 137)

**Loose files in `drafts/` (7):**
`pre-deepseek-revision.md` (June snapshot, git holds it) · `prompt-from-0208.md` (session prompt, spent) · `revision_starting_prompt.md` (superseded same day) · `quotes-for-2-3.md` (dead §2.3; superseded by the tt1 banks) · `section-1-1-revision-plan-2026-06-05.md` (self-flagged "keep until the rewrite lands" — it landed at `a24a4fd`) · `style-edit-workflow.md` (drives `style_arbiter.py`, one commit, never invoked since) · `__pycache__/`

**Untracked — deletion is permanent (2):**
`repaper_ai_score_59c7588.json` (140 KB, dead section scheme) · `repaper_ai_score_7657dee_intro.json` (§0 superseded 4× since)

**Build artifact (1):**
`repaper-ba695d9-uncommited-clean.md` — gitignored export at current HEAD; delete once it has served its purpose, same as the three you already removed.

---

## Three things needing your decision

1. ~~**`templatetitlepageresearchpaper.docx` is untracked and irreplaceable.**~~ Resolved — now tracked.
2. ~~**The two `.json` AI-score files are untracked.**~~ Resolved — left in place, untracked, per instruction.
3. **`post-meaning-first-intro-audit-2026-07-28.md` holds three live decisions** (§1 title, potentials-vs-magnetization vocabulary, §5 b1's false retrospective). These are open questions, not cleanup items. Still outstanding.

---

## Execution record — 2026-08-05

Carried out as listed, with three deviations:

1. **`prompt-from-0208.md` kept, not deleted.** It is untracked (so deletion is one-way) and it is the session-starter for the read-through that `handoff-2026-08-02.md` still lists as **open item #1**. The §1.1/§1.2 work done on 08-04/05 discharged open item #5, not #1. Its protocol paragraph also doubles as a reusable session template.
2. **Both Wolff `.docx` originals kept** — round 1 (`721a23f`) and round 2 (`f92f770`). A subagent proposed dropping the round-2 `.docx` as redundant with its pandoc conversion; overruled, it is the primary artifact with tracked comments. The round-1 `.docx` was not assigned to any reviewer and is kept on the same principle.
3. **Archive count corrected from 18 to 14** — the first tally double-counted the two Wolff files (promoted to keep) and `post-meaning-first-intro-audit` / `handoff-2026-07-29` (promoted and demoted respectively).

Also done: staged the three `repaper-<hash>` export deletions already made in the working tree; removed `__pycache__/` and the `repaper-ba695d9-uncommited-clean.md` export (regenerate with `python generate_draft.py` if wanted).

**Loose end:** `style_arbiter.py` survives in `drafts/` though `style-edit-workflow.md`, the doc that drove it, was deleted and `styleguide-prompt.md` archived. The script has one commit and no invocation since June 15. Delete it too if the adversarial style loop is not coming back.
