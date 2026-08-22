---
title: "Handoff — Scarred Recollection pipeline run (complete), 2026-08-22"
created: 2026-08-22
---

# Handoff — Pipeline Run Complete

One-day run, Stages 0–6, all three gates passed with user rulings. Draft delivered at 4,902 body words. Commits: `b3b7b6e` (pre-run) → `a452810` (final, with self-cite). **The pipeline is closed; everything from here is normal collaborative editing under the rules below.**

## File map

- `pipeline-state.md` — full decision log (every user ruling verbatim, dated). The single source of truth for what was ruled.
- `abstract-and-plan.md` — abstract v6 FINAL; **thesis v3** with its three bound drafting-guards in the Thesis block.
- `research/quote-bank.md` — 28 sources, verbatim, page/¶-verified; **per-source annotations carry the verification traps** (see ledger below). Hard rule stands post-pipeline: **the draft cites only what the bank contains.** New sources → new bank entries first.
- `research/reading-list.md`, `research/argument-map.md` (plan is authoritative over map), `research/objections.md` (the referee digest).
- `drafting/paper-plan.md` — paragraph-level plan the draft implements; `drafting/style-profile.md` — the voice contract; `drafting/parked-prose.md` — cut prose, never delete.
- `drafting/draft.md` + `references.bib`; builds `caminada-a452810-{annotated,clean}.pdf`, `-clean.docx`.
- Work reports: stage-0/2/4/5, gate-1/2/3 (gate-3 has the rubric trajectory and the 11/11 spot-check table).

## Rules that bind post-pipeline editing

1. Checkpoint-commit `draft.md` before any LLM editing pass; commit only when told.
2. One-by-one protocol: propose → discuss → apply per item; never batch-execute a critique list.
3. Surgical minimal diffs; no inline edit markers; open `?` notes never deleted (none currently exist).
4. Style: `drafting/style-profile.md` + arbiter at `projects/Research Paper/drafts/style_arbiter.py` (**not** in scripts/). Underscore italics. No Greek. Antithesis ration — the thesis's "of the loss, not of the lost" spends it where it appears.
5. After any edit: `python3 lint_draft.py draft.md` and `python3 $VAULT/scripts/quotebank_lint.py drafting/draft.md research/quote-bank.md`. The 18 standing warnings are all by-design ¶/n.p./ch. cites — do not "fix" them.
6. Word counting: `scripts/wordcount_toc.py`; inline `^[...]` footnotes do NOT count.

## Verification-facts ledger (traps for future citation work)

- **Adorno ND:** the paper's "ND 356" = Suhrkamp **1966** pagination; GS 6 = 358; this corpus's Redmond translation = pp. 330–331. Redmond's own p. 356 is unrelated material — never mix. Redmond renders _Frevel_ "heinous," _leibhaft_ "bodily," pressen "squeeze" — quote only his wording.
- **Der Paragraph:** docx has no pagination; the **GS 4 Anhang locus is still unfixed in the bib** (open item). Adorno misnames the UDHR as the codifying instrument — handled by the §1 footnote (ruled).
- **PhG (Pinkard epub):** ¶669/¶79/¶808 verified; "Golgotha," never "Calvary." Print pages (360/57/433–434) are derived from embedded markers — spot-check against paper before adding page-cites. ¶79 has a digital-edition typo ("it is emerges") — the draft avoids the clause.
- **PR (Nisbet/Wood):** OCR scan; §151's section number is dropped by the OCR; **eyeball the five PR quotes against print before submission** (open item). §5R fury = p. 38 (Remark, not Addition).
- **Akayesu:** NO subjective/stigmatization group-definition doctrine and no "crime of crimes" anywhere in the judgment — the ascription fn rests on ¶¶511/516/702 only. ¶516 = revision-datum, ¶731 = application-datum (referee-ruled distinction).
- **Boghossian:** "genocidalism" does not appear in the 2010 article; his stipulationism is qualified by the constitutive-purposes clause (p. 73) — the draft targets the qualified position.
- **Bojanić:** p. 70's anti-conversion line is a concessive clause — never quote as flat assertion (draft uses p. 9). Printed = PDF pages (offset 0).
- **Editions:** Malabou _FoH_ = Routledge 2005 [Fr. 1996] (bibkey year is the e-library date); _OA_ Fr. original 2009; Comay © 2011; Diagne _Universaliser_ = **2024** (bibkey says 2025 — key kept, bib year corrected); Derrida scan = 1978 Hays printing (pagination conventionally = Nebraska 1989).
- **Corpus fix already made:** the file once labeled "Hegel - Philosophy of Right (1821).pdf" was actually Carré 2017 (renamed in literature/); real Nisbet/Wood copied in. **Ruda's PDF has an unusable OCR layer** — bank stub only; the descent fn cites the user's own rabble paper instead (added post-Gate-3 at user's direction, bibkey `gartlandBadHabits2026`).

## The referee record

A fresh-context referee produced a 36-item report (Stage 3); **its full verbatim text exists only in this session's transcript** — `research/objections.md` is the durable digest and is authoritative. The three viva-presses it ranked, all now answered in the draft: (1) the normativity gap in perpetrator form → §5's as-negated criterion; (2) the Nachstiftung-conflation charge → §5's three-moments execution; (3) Akayesu ¶516 vs. the blocking premise → §3's instituting-evidence/juridical-record narrowing + the 1933→1944 differential.

## Load-bearing joints — do not break in revision

1. **§3's differential datum** (1933 vs. 1944–48): the whole elimination now runs through it; weakening the chronology weakens everything.
2. **§4's explicit-modification sentence** ("here I modify Hegel's concept rather than apply it"): the pre-agreed answer to "an inassimilable habit is not a habit."
3. **§5's as-negated qualifier**: the pre-agreed answer to "then the perpetrator institution is valid too." Also: guard-1's sentence in §4 P1 (sense sediments / origin's evidence never laid down) is bound to thesis v3 — if either moves, both move.
4. Thesis v3's wording is **user-ruled** (Gate 2 discussion recorded in the decision log, including the rejected gloss); don't re-word without a new ruling. Abstract v6 is final and already consistent with v3.

## Novelty record (for viva or later publication)

No prior "scarred recollection"; no Nachstiftung × determinate-negation combination; no phenomenology-of-institution treatment of catastrophe-instituted concepts besides Bojanić IV.3 (the foil). Nearest neighbours, all differentiated in the draft with bank-backed quotes: Magrì 2021 (retention stays self-indexed), Niel 2017 (always-reactivatable guarantee — cited as the inherited position's best statement), Comay 2010/2013 (erasure, universalized trauma; "force without significance" answered in §5).

## Open items (user)

1. Read the draft; edits one-by-one.
2. PR quotes vs. print; Der Paragraph GS 4 locus in bib; optional Pinkard print-page check.
3. Vault: track `drafting/literature/` (~95 MB) or leave untracked; push (branch is ~30 commits ahead of origin).
4. Optional: a provenance field in `draft.md` frontmatter (vault convention, as in abstract-and-plan.md) — deliberately NOT added, pending a check that the build strips frontmatter fields from the submission docx.
5. Finished-paper tag when submitted: `ReMA/coursework/continental-philosophy/final-paper` (vault convention).

## Provenance

Drafted via the paper-pipeline with Claude (Fable), 2026-08-22, from the user's abstract v6 and Stage 1–4 planning corpus; every gate ruling, the thesis wording, and all keep/cut decisions are the user's (decision log). Palimpsest attribution was paused for this work (on master) per the 2026-08-22 ruling; git history is the change record.
