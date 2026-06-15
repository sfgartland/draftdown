# Plan/Feedback Cleanup Report — 2026-06-12

Cleanup pass over the planning/feedback docs in `feedback-on-drafts/` plus the two drafts-root planning files (`section-1-1-revision-plan-2026-06-05.md`, `quotes-for-2-3.md`). Ground truth used: §0 Intro; §1.1/§1.2; §2 (intro, §2.1, §2.2); §3 (§3.1 concretion, §3.2 distributed recursivity); §4 Hyper-Textuality; §5 Consequences-and-conclusion. Key structural history corrected for: **§2.3 merged into §3** (concretion → §3.1, DR → §3.2); **hyper-textuality moved §3 → §4**; **§5 + §6 (Consequences + Conclusion) merged into one §5 on 2026-06-12**. Some docs use an even older "revision 2" numbering (broadcast = §3, internet = §4, hyper-textual iterability = §5).

The hard constraints were observed: `working-draft-repaper.md` and `section-3-comment-resolution-plan-2026-06-12.md` were not touched; the five §3-plan companion docs were kept; verification/locator/edit-log/Wolff records were not rewritten in the body; deletion was limited to a tracked-and-committed, fully-superseded, unreferenced doc.

---

## 1. Per-file verdicts

| File | Verdict | Reason |
|---|---|---|
| `section-3-comment-resolution-plan-2026-06-12.md` | current (untouched) | Operative §3 plan — constraint-protected, not modified. |
| `wolff-feedback-revision-plan.md` | updated | Master plan; added dated old→new section-number map + status (revised §0–§2.2, §3 in active revision elsewhere, §4 drafted, §5 unwritten; 18-extra status). |
| `pre-drafting-structural-questions-2026-06-05.md` | updated | Added resolution status for Q1–Q11 (most resolved by later drafting) + section-number map. |
| `section-2-2-method-overhaul-plan-2026-06-10.md` | updated | Marked applied-2026-06-10-with-remainders (post-phenomenology ¶, Ricoeur, footnote inventory still deferred); §2.3-seam note. |
| `full-draft-review-batched-revision-plan-2026-06-11.md` | updated | Marked Batches A/B/C/D done (verified B1/B2/B3 in git log); §2.3→§3 note; whose-synthesis still open. |
| `full-draft... section-2-1-tertiary-retention-integration-plan.md` | updated | Marked executed (§2.1 rewritten/committed); kept because referenced by §3-plan-chain companions. |
| `section-3-1-and-draft-revision-plan.md` | updated (annotated as largely superseded) | Old "revision 2" numbering; its "write §3.1" recommendation executed as the §2.1 tertiary-retention integration. Kept — cited by 4 operative docs for TT3 anchors. |
| `section-2-3-object-system-collapse-2026-06-08.md` | updated | §3-plan companion (KEEP); header now flags §2.3→§3.1 merger (body already had a Batch C note). |
| `post-2003-stiegler-engagement.md` | updated | Added section-number map for its "Landing points" (§2.3→§3.1, §4/§5→§3.2/§4, etc.). |
| `other-traditions-positioning.md` | updated | Operative strategy doc; added footnote-landing section-number map. |
| `derridean-response-to-wolff-symbolic-gap.md` | updated | §3-plan companion-adjacent strategy doc; added deployment status (split-organon/restance deployed) + map. |
| `post-phenomenology-engagement.md` | updated | §3-plan companion (KEEP); added deployment status (Verbeek/Wellner footnote live in §3.2) + map. |
| `1-2-interlocutors-positioning-handoff-2026-06-06.md` | updated | Marked executed — Bratton/Galloway/Floridi deployed in §1.2 `[^not-lessig-layers]`. |
| `section-1-2-interlocutors-citable-material-2026-06-06.md` | updated | Marked triangulation deployed; kept as quote bank / terminus-note source. |
| `section-1-1-revision-plan-2026-06-05.md` (root) | updated | Added 2026-06-12 note: 06-06 rework done + 06-12 compression, but still live pending the planned internet-native-example rewrite (draft keepnote). |
| `refactoring-overloaded-paragraphs.md` | deleted | April doc; all paragraph-split items done/overtaken by the full §2.1 rewrite; references nonexistent `repaper-working-draft.md`; referenced by nothing; tracked+committed (recoverable from `7c685cb`). |
| `automatic-society-locators-2026-06-11.md` | current (record) | Locator record; its "§" refs are Stiegler's _book_ sections (§50–§69), not paper sections — no stale numbers, no note needed. Referenced by the draft. |
| `sec-limited-inc-verification-2026-06-11.md` | current (record) | Verification record, organised by page; no paper-section numbers. Referenced by the draft. |
| `og-sm1-locators-verification-2026-06-12.md` | current (record) | Today's locator verification; no stale numbers. |
| `russell-2006-skim-2026-06-11.md` | current (record) | Citation verification record; no stale paper-section numbers. |
| `simondon-meot-verification-2026-06-11.md` | current (record) | §3-plan companion + verification record; no stale paper-section numbers. Referenced by the draft. |
| `batch-b-edit-log-2026-06-11.md` | current (record) | Edit log; already accurately records the §2.3→§3 merge as a change it made — not stale. |
| `draftnote-changelog-2026-06-12.md` | current (record) | Dated today; already reflects current structure (§3.1 milieu, updated §0 roadmap). Referenced by the draft. |
| `remaining-cut-candidates-2026-06-12.md` | current | §3-plan companion (KEEP); dated today; already uses current section numbers. |
| `ricoeur-stiegler-derrida-textual-findings.md` | current (record) | Textual-findings record organised by source/page; single "§6" is internal to the doc. No action. |
| `the-how-question-philosophical-strategy.md` | current | Strategy doc; internal "§3/§5/§6" are this doc's own sections, not paper sections. No stale paper refs. |
| `tt1-quotes-for-section2-1.md` | current | Quote inventory for §2.1; section label still accurate; analogous to the out-of-scope `quotes-for-2-3.md`. |
| `tt1-quotes-for-section2-2.md` | current | Quote inventory for §2.2; section label still accurate. |
| `quotes-for-2-3.md` (root) | deferred (annotation declined) | Out-of-scope quote inventory, still referenced by the draft (L316) and the master plan. Rename question deferred (see §3). |
| `Severin Gartland -- ...from Wolff.docx` | current (record) | Wolff feedback record — not to be modified. |
| `Severin Gartland -- ...plain-text-comments.txt` | current (record) | Wolff feedback record — not to be modified. |
| `.~lock.Severin Gartland -- ...from Wolff.docx#` | deferred (anomaly) | Stale LibreOffice lock — see §4. |

---

## 2. In-place updates made (file + what changed)

All updates are a single dated note added at the top of the file; no bodies were rewritten.

1. `wolff-feedback-revision-plan.md` — added `_Updated 2026-06-12_` block: full old→new section-number map (§2.3→§3.1, old §3→§3.2, old §4→§4, old §5+§6→§5) and status (which sections are drafted/revised/unwritten; 18-extra status; Q6 resolved).
2. `pre-drafting-structural-questions-2026-06-05.md` — added `_Updated 2026-06-12_` block resolving Q1–Q11 (Q1/Q2/Q3/Q4/Q5/Q6/Q8/Q9 resolved; Q7/Q10/Q11 still open) + section-number map.
3. `section-2-2-method-overhaul-plan-2026-06-10.md` — added applied-with-remainders note (overhaul applied 2026-06-10 across the §2.2 commit chain; post-phenomenology ¶, Ricoeur, footnote inventory deferred).
4. `full-draft-review-batched-revision-plan-2026-06-11.md` — added batch-status note (A/B/C/D done; B1/B2/B3 verified against git; whose-synthesis open) + §2.3→§3 note.
5. `section-2-1-tertiary-retention-integration-plan.md` — added executed note (§2.1 rewritten/committed; cites the relevant commits) and kept-because-referenced rationale.
6. `section-3-1-and-draft-revision-plan.md` — added largely-superseded note clarifying its "§3.1" is the old "revision 2" numbering, the "write §3.1" recommendation was executed as the §2.1 integration, and it is kept for TT3 anchors and its 4 inbound references.
7. `section-2-3-object-system-collapse-2026-06-08.md` — added header correction note (§2.3→§3.1; the five moves are §3's opening movement) while keeping the body intact.
8. `post-2003-stiegler-engagement.md` — added landing-points section-number map.
9. `other-traditions-positioning.md` — added footnote-landing section-number map.
10. `derridean-response-to-wolff-symbolic-gap.md` — added deployment-status + section-number note (split-organon/restance/grammè deployed in §3.2/§4; §§8–9 are the §5 plan).
11. `post-phenomenology-engagement.md` — added deployment-status + map (Verbeek/Wellner footnote live in §3.2; in-body §2.2 ¶ deferred/possibly dropped).
12. `1-2-interlocutors-positioning-handoff-2026-06-06.md` — added executed note (interlocutor footnote deployed in §1.2).
13. `section-1-2-interlocutors-citable-material-2026-06-06.md` — added deployed note (triangulation in §1.2; kept as quote bank).
14. `section-1-1-revision-plan-2026-06-05.md` (root) — added 2026-06-12 note: 06-06 rework + 06-12 compression done, but still live pending the planned internet-native-example rewrite flagged by the draft keepnote.

**Deletion:** `refactoring-overloaded-paragraphs.md` removed (tracked + committed at `7c685cb`, fully superseded, unreferenced).

---

## 3. Deferred questions for the user

1. **`quotes-for-2-3.md` rename.** §2.3 no longer exists; this quote inventory's TT1 quotes were absorbed into §3.1 (concretion) and §4 (third milieu). It is still referenced by name in the working draft (L316) and `wolff-feedback-revision-plan.md`, and it is on the out-of-scope list. _Recommendation:_ do **not** rename yet — renaming would break the draftnote reference at draft L316 (which I must not edit) and the master-plan references. If you want it renamed (e.g. `quotes-for-simondon-concretion.md`), do it together with updating those two pointers in one pass. I left it as-is.

2. **`refactoring-overloaded-paragraphs.md` deletion confirmation.** I deleted it (committed/recoverable, fully superseded by the §2.1 rewrite, references a nonexistent filename, referenced by nothing). If you would rather have kept it as a paragraph-split history record, restore with `git checkout 7c685cb -- "projects/Research Paper/drafts/feedback-on-drafts/refactoring-overloaded-paragraphs.md"`.

3. **`tt1-quotes-for-section2-1.md` / `tt1-quotes-for-section2-2.md`.** These April quote banks underpin §2.1/§2.2, which are now drafted and committed. They are referenced by nothing and their value is now mostly as citation-checking backstops. _Recommendation:_ keep for now (cheap insurance for the remaining word-limit/citation passes); archive or delete only once §2 is finalised. I left them current.

4. **`section-2-2` deferred post-phenomenology paragraph.** Two docs (`section-2-2-method-overhaul-plan`, `post-phenomenology-engagement`) still plan an in-body §2.2 post-phenomenology paragraph, but the 2026-06-12 cut-candidates pass made the §3.2 Verbeek/Wellner footnote the single post-phenomenology positioning site. _Recommendation:_ confirm the §2.2 paragraph is dropped (not merely deferred) so these two plans can be closed on that item. I annotated both as "deferred / possibly dropped" rather than deciding for you.

5. **Wolff "Technology as Critical Theory" 18-extra.** The second-order-iterability 18-extra is deployed in §4, but the Wolff-article engagement 18-extra appears unplaced. _Recommendation:_ decide whether it lands in §2.2 or §5 before final revision; until then I left it marked "open" in the master plan.

---

## 4. Anomalies noticed

- **Stale LibreOffice lock file** `feedback-on-drafts/.~lock.Severin Gartland -- repaper-draft-721a23f-- from Wolff.docx#` — dated 2026-06-07 12:59 (5 days old), pointing at your local LibreOffice profile. The Wolff `.docx` is almost certainly not actually open anymore; the lock is stale. Safe to delete if LibreOffice is closed (`rm` the dotfile). Left untouched per scope.
- **Dangling filename reference:** `refactoring-overloaded-paragraphs.md` (now deleted) referenced `repaper-working-draft.md`, which does not exist — the draft is `working-draft-repaper.md` (transposed). No live doc carries this typo.
- **Two distinct stale numbering generations** exist in the corpus: the "revision 2" numbering (broadcast=§3 / internet=§4 / hyper-textual=§5) in `section-3-1-and-draft-revision-plan.md`, and the more recent pre-merger numbering (§2.3 Simondon / §3 DR / §4 HT / §5 Consequences / §6 Conclusion) in the master plan and most strategy docs. Both are now mapped in their respective top-notes.
- **`wolff-feedback-revision-plan.md` references `llm-handoff-state.md`** (L343) as the doc to update to point at the operative plan; that file does not exist in `feedback-on-drafts/` or the drafts root. The operative-plan pointer is effectively now `section-3-comment-resolution-plan-2026-06-12.md`. Noted, not acted on.
