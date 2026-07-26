# Paper Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the `paper-pipeline` skill (abstract → near-submission draft, staged with three user gates), its quote-bank citation linter, and run Stage 0 for the Marion/Kant term paper.

**Architecture:** A Claude Code skill in `~/.claude/skills/paper-pipeline/` encodes a filesystem state machine: `pipeline-state.md` in the paper's workspace holds the current stage and decision log; any session resumes from it. Stage instructions live in two reference docs (research phase 0–3, drafting phase 4–6). A stdlib-only Python linter in the vault's `scripts/` enforces the quote-bank-as-sole-citation-source rule.

**Tech Stack:** Markdown skill files; Python 3 stdlib (`re`, `sys`) for the linter; pytest via `scripts/.venv`; the existing ReSem DraftDown build (`generate_draft.py`, `lint_draft.py`, shared `draftdown` module).

**Spec:** `projects/Lecture Course -- Philosophy of God/paper-pipeline-design-2026-07-26.md` (approved 2026-07-26).

## Global Constraints

- Vault root: `/home/severingartland/windows/Users/sfgar/Documents/Study/_Zettlekasten` — call it `$VAULT` below.
- Course folder: `$VAULT/projects/Lecture Course -- Philosophy of God` — call it `$COURSE`. Always quote paths (spaces).
- `~/.claude` is a git repo — skill files are committed there. Vault files are committed in the vault repo. Never mix the two in one commit.
- Vault commit style: `Phil of God: <change>` for course-folder files, `scripts: <change>` for `scripts/` files. End every commit message with the standard trailers:
  `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>` and `Claude-Session: https://claude.ai/code/session_01PSNhNsj1u5JBfZ3YcFMLQK`.
- In all prose docs written for the user, use underscore `_italics_`, never asterisks (standing user preference).
- The linter is stdlib-only (no new dependencies). Tests run with `cd "$VAULT/scripts" && source .venv/bin/activate && python -m pytest tests/test_quotebank_lint.py -v`.
- Do not modify anything under the ReSem folder, the Research Paper folder, or `main/`/`sources/` — this build touches only `scripts/`, `~/.claude/skills/paper-pipeline/`, and `$COURSE`.
- The ReSem build scripts locate the shared `draftdown` module via `os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'scripts')` — cloned copies must sit exactly 4 directory levels below `$VAULT`. `$COURSE/term-paper/drafting/` satisfies this.
- Word band for the first-run paper: 3000–3500, target 3250.

---

### Task 1: Quote-bank citation linter

**Files:**
- Create: `$VAULT/scripts/quotebank_lint.py`
- Test: `$VAULT/scripts/tests/test_quotebank_lint.py`

**Interfaces:**
- Consumes: nothing (stdlib only).
- Produces: module `quotebank_lint` with `parse_quote_bank(text) -> dict[str, list[tuple[int, int]]]` (key without `@` → inclusive page ranges), `parse_citations(text) -> list[tuple[int, str, tuple[int, int] | None]]` (line number, key, cited page range or None), `check(draft_text, bank_text) -> tuple[list[str], list[str]]` (errors, warnings), and CLI `python3 quotebank_lint.py <draft.md> <quote-bank.md>` exiting 1 on errors, 0 otherwise. Tasks 3 and 4 reference this CLI and this quote-bank grammar verbatim — **the grammar defined by the tests below is authoritative for the whole pipeline**:
  - Bank source heading: `## @<key>` where `<key>` matches `[A-Za-z][A-Za-z0-9_:.\-]*`.
  - Bank entry heading: `### p. N` or `### pp. N-M` (en-dash also accepted), under the current source.
  - Any other lines (source notes, `>` quote blocks, comments) are ignored by the parser.

- [ ] **Step 1: Write the failing tests**

Write `$VAULT/scripts/tests/test_quotebank_lint.py` (the existing `tests/conftest.py` already puts `scripts/` on the import path for sibling tests — same pattern):

```python
import quotebank_lint as ql

BANK = """# Quote Bank — Test Paper

## @marionBG
source: Marion, Being Given (Kosky trans.)

### pp. 199-203
> The saturated phenomenon exceeds...

### p. 225
> A second quotation...

## @kantCPR

### pp. 207-218
> In all appearances, the real...
"""


def test_parse_quote_bank():
    bank = ql.parse_quote_bank(BANK)
    assert bank == {
        "marionBG": [(199, 203), (225, 225)],
        "kantCPR": [(207, 218)],
    }


def test_ok_citation_passes():
    errors, warnings = ql.check("Text [@marionBG, p. 200].", BANK)
    assert errors == [] and warnings == []


def test_range_citation_within_bank_range_passes():
    errors, _ = ql.check("Text [@kantCPR, pp. 210-212].", BANK)
    assert errors == []


def test_unknown_key_errors():
    errors, _ = ql.check("Text [@nietzsche1887, p. 12].", BANK)
    assert len(errors) == 1 and "@nietzsche1887" in errors[0]


def test_uncovered_page_errors():
    errors, _ = ql.check("Text [@marionBG, p. 300].", BANK)
    assert len(errors) == 1 and "p. 300" in errors[0]


def test_pageless_citation_warns_not_errors():
    errors, warnings = ql.check("Text [@marionBG].", BANK)
    assert errors == [] and len(warnings) == 1


def test_multi_citation_bracket():
    errors, _ = ql.check("Text [@marionBG, p. 200; @kantCPR, p. 208].", BANK)
    assert errors == []


def test_code_spans_fences_and_footnote_refs_ignored():
    draft = (
        "Real [@marionBG, p. 200].\n"
        "`? draft note citing [@fake1999, p. 1]`\n"
        "```draftnote\nmentions [@fake2000, p. 2]\n```\n"
        "A footnote ref[^n1].\n"
        "\n"
        "[^n1]: note text [@kantCPR, p. 208].\n"
    )
    errors, warnings = ql.check(draft, BANK)
    assert errors == [] and warnings == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd "$VAULT/scripts" && source .venv/bin/activate && python -m pytest tests/test_quotebank_lint.py -v`
Expected: collection error — `ModuleNotFoundError: No module named 'quotebank_lint'`.

- [ ] **Step 3: Write the implementation**

Write `$VAULT/scripts/quotebank_lint.py`:

```python
#!/usr/bin/env python3
"""Check draft citations against a quote bank.

Part of the paper-pipeline skill: research/quote-bank.md is the only
permitted citation source for pipeline-authored drafts. Every bracketed
pandoc citation [@key, p. N] in the draft must name a bank key, and its
pages must fall inside pages the bank covers for that key.

Bank grammar:  "## @key" opens a source; "### p. N" / "### pp. N-M"
opens a quote entry under it; all other lines are ignored.

Known limit: a citation listing discrete pages ("pp. 219, 221") is
checked only against its first page/range.

Usage: python3 quotebank_lint.py <draft.md> <quote-bank.md>
Exit 1 if any errors (unknown key / uncovered page); warnings don't fail.
"""
import re
import sys

RE_BANK_KEY = re.compile(r'^## @([A-Za-z][A-Za-z0-9_:.\-]*)\s*$')
RE_BANK_PAGES = re.compile(r'^### pp?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?\s*$')
RE_FENCE = re.compile(r'^(```|~~~)')
RE_INLINE_CODE = re.compile(r'`[^`]*`')
RE_BRACKET = re.compile(r'\[([^\[\]]*)\]')
RE_CITE_KEY = re.compile(r'@([A-Za-z][A-Za-z0-9_:.\-]*)')
RE_CITE_PAGES = re.compile(r'pp?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?')


def parse_quote_bank(text):
    """Map bank keys (without @) to inclusive (start, end) page ranges."""
    bank = {}
    current = None
    for line in text.splitlines():
        m = RE_BANK_KEY.match(line)
        if m:
            current = m.group(1)
            bank.setdefault(current, [])
            continue
        m = RE_BANK_PAGES.match(line)
        if m and current is not None:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else start
            bank[current].append((start, end))
    return bank


def parse_citations(text):
    """Yield (line_no, key, pages) for bracketed citations in the draft.

    pages is (start, end) or None. Fenced blocks, inline code spans, and
    footnote refs like [^n1] are skipped — draft notes live there.
    """
    cites = []
    in_fence = False
    for line_no, line in enumerate(text.splitlines(), 1):
        if RE_FENCE.match(line.strip()):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = RE_INLINE_CODE.sub('', line)
        for bracket in RE_BRACKET.finditer(line):
            content = bracket.group(1)
            if content.startswith('^') or '@' not in content:
                continue
            for item in content.split(';'):
                mk = RE_CITE_KEY.search(item)
                if not mk:
                    continue
                mp = RE_CITE_PAGES.search(item)
                pages = None
                if mp:
                    start = int(mp.group(1))
                    end = int(mp.group(2)) if mp.group(2) else start
                    pages = (start, end)
                cites.append((line_no, mk.group(1), pages))
    return cites


def _covered(page, ranges):
    return any(a <= page <= b for a, b in ranges)


def check(draft_text, bank_text):
    """Return (errors, warnings) as lists of message strings."""
    bank = parse_quote_bank(bank_text)
    errors, warnings = [], []
    for line_no, key, pages in parse_citations(draft_text):
        if key not in bank:
            errors.append(f"line {line_no}: @{key} not in quote bank")
            continue
        if pages is None:
            warnings.append(f"line {line_no}: @{key} cited without page number")
            continue
        for page in sorted({pages[0], pages[1]}):
            if not _covered(page, bank[key]):
                errors.append(
                    f"line {line_no}: @{key} p. {page} not covered by quote bank")
    return errors, warnings


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    with open(argv[1], encoding='utf-8') as f:
        draft = f.read()
    with open(argv[2], encoding='utf-8') as f:
        bank = f.read()
    errors, warnings = check(draft, bank)
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd "$VAULT/scripts" && source .venv/bin/activate && python -m pytest tests/test_quotebank_lint.py -v`
Expected: 8 passed.

- [ ] **Step 5: Run the full scripts test suite to check nothing broke**

Run: `cd "$VAULT/scripts" && source .venv/bin/activate && python -m pytest`
Expected: all tests pass (pre-existing failures, if any, must be pre-existing — verify with `git stash && pytest` only if something unexpected fails).

- [ ] **Step 6: Commit (vault repo)**

```bash
cd "$VAULT"
git add scripts/quotebank_lint.py scripts/tests/test_quotebank_lint.py
git commit -m "scripts: add quotebank_lint (paper-pipeline citation check)"
```
(Include the standard trailers from Global Constraints.)

---

### Task 2: Skill core — SKILL.md

**Files:**
- Create: `~/.claude/skills/paper-pipeline/SKILL.md`

**Interfaces:**
- Consumes: `scripts/quotebank_lint.py` CLI (Task 1).
- Produces: the skill entry point. It names `references/stages-research.md` and `references/stages-drafting.md` (Tasks 3–4) and the workspace filenames every later task uses: `pipeline-state.md`, `research/reading-list.md`, `research/quote-bank.md`, `research/argument-map.md`, `research/objections.md`, `drafting/paper-plan.md`, `drafting/style-profile.md`, `drafting/draft.md`, `work-reports/`.

- [ ] **Step 1: Write SKILL.md**

Write `~/.claude/skills/paper-pipeline/SKILL.md` with exactly this content:

````markdown
---
name: paper-pipeline
description: Use when the user wants to research and draft a term paper from a finished abstract via the staged pipeline — trigger on /paper-pipeline, "run the paper pipeline", "resume the paper pipeline", or when the user asks to continue a paper whose course folder contains term-paper/pipeline-state.md. Takes an abstract + outline through corpus discovery, verified reading, argument stress-testing, and voice-calibrated drafting, stopping at three user gates.
---

# Paper Pipeline — abstract to near-submission draft

A filesystem state machine: state lives in `term-paper/pipeline-state.md`
inside the course project folder; sessions are disposable. Every invocation
runs ONE stage (or finishes the current one), updates state, and stops at
the next gate. Design rationale: `projects/Lecture Course -- Philosophy of
God/paper-pipeline-design-2026-07-26.md` in the vault.

## Core loop (every invocation)

1. Locate the course project folder and the abstract note (`ask` if
   ambiguous — never guess between courses).
2. If `<course>/term-paper/pipeline-state.md` does not exist → run Stage 0
   per `references/stages-research.md`.
3. Otherwise read it. If the previous session stopped at a gate and the
   user has now ruled, append the ruling to the Decision log, update
   `stage`/`next action`, then continue.
4. Execute the stage named in `next action`:
   - Stages 0–3: follow `references/stages-research.md`.
   - Stages 4–6: follow `references/stages-drafting.md`.
5. On finishing a stage: write a work-report (see below), update
   `pipeline-state.md` (stage, status, next action, `updated:` date),
   commit, and either continue to the next stage or STOP if the next
   step is a gate.

## Workspace layout (created by Stage 0)

```
<course>/term-paper/
├── pipeline-state.md        # stage, decision log, next action
├── research/
│   ├── reading-list.md      # Stage 1 → Gate 1
│   ├── quote-bank.md        # verbatim, page-referenced quotes
│   ├── argument-map.md      # Stage 3
│   └── objections.md        # Stage 3 referee results
├── drafting/
│   ├── paper-plan.md        # Stage 3 → Gate 2
│   ├── style-profile.md     # Stage 4
│   ├── draft.md             # DraftDown; references.bib alongside
│   └── (generate_draft.py, lint_draft.py, templates/ — cloned build)
└── work-reports/
```

## Invariants (all stages)

- **Citation hard rule.** From Stage 2 on, the draft may cite only what
  `research/quote-bank.md` contains, always with page numbers. Verify
  mechanically after every drafting/revision pass:
  `python3 "$VAULT/scripts/quotebank_lint.py" drafting/draft.md research/quote-bank.md`
  (errors block; warnings are listed in the work-report).
- **Gate protocol.** At a gate: write `work-reports/gate-<n>-<date>.md`
  (compact — what was produced, the open questions, a recommendation per
  question), present a short summary to the user, and STOP the pipeline.
  No drafting past an unanswered gate. Rulings go in the Decision log
  verbatim, dated.
- **Uncertainty protocol.** Anything not fully supported by the quote
  bank becomes a `` `? ...` `` inline draftnote, never a confident
  sentence. Never delete an OPEN `?` note; mark `? HANDLED: ...` when
  resolved (standing vault rule).
- **Commit protocol.** Checkpoint-commit `drafting/draft.md` BEFORE any
  pass that modifies it (`Phil of God: pipeline checkpoint before
  <pass>`); commit stage outputs after each stage (`Phil of God:
  pipeline stage <n> — <summary>`). Vault repo only.
- **Work-reports.** One per session: what was done, decisions taken,
  anything the next session must know. Filename
  `work-reports/stage-<n>-<date>.md`.
- **Style.** The author's academic voice per `drafting/style-profile.md`
  (Stage 4). Underscore `_italics_` in all prose. No autonomous source
  downloads — `find-source` first, missing PDFs are a Gate 1 matter.
- **Scope.** Write only inside `term-paper/` (plus vault literature
  notes if the user opted in at Gate 1). Never edit the user's other
  drafts or notes.

## Stage index

| Stage | Does | Gate after? |
|---|---|---|
| 0 | Intake: scaffold workspace, clone build, word budgets | no |
| 1 | Corpus assembly + discovery, novelty check | **Gate 1: reading list** |
| 2 | Verified deep reading → quote bank | no |
| 3 | Argument map, referee stress-test, paragraph plan | **Gate 2: plan + objections** |
| 4 | Voice calibration → style profile | no |
| 5 | Section-by-section drafting | no |
| 6 | Bounded global revision, spot-check, builds | **Gate 3: final draft** |
````

- [ ] **Step 2: Verify the skill loads**

Run: `head -5 ~/.claude/skills/paper-pipeline/SKILL.md` and confirm the frontmatter opens/closes with `---` and `name: paper-pipeline` is present. Then check the description is a single line under 1024 characters: `awk '/^description:/{print length($0)}' ~/.claude/skills/paper-pipeline/SKILL.md` — expected < 1024.

- [ ] **Step 3: Commit (~/.claude repo)**

```bash
cd ~/.claude
git add skills/paper-pipeline/SKILL.md
git commit -m "paper-pipeline: add skill core (state machine loop, gates, invariants)"
```
(Include the standard trailers.)

---

### Task 3: Research-phase reference (Stages 0–3)

**Files:**
- Create: `~/.claude/skills/paper-pipeline/references/stages-research.md`

**Interfaces:**
- Consumes: workspace filenames from Task 2; quote-bank grammar + CLI from Task 1 (repeated verbatim here — the two must never drift).
- Produces: the Stage 0 procedure Task 5 executes literally; artifact formats (`pipeline-state.md` template, reading-list entry format, quote-bank grammar, argument-map/objections/paper-plan formats) that Stage sessions and Task 4 rely on.

- [ ] **Step 1: Write stages-research.md**

Write `~/.claude/skills/paper-pipeline/references/stages-research.md` with exactly this content:

````markdown
# Paper Pipeline — Stages 0–3 (research phase)

Execute ONLY the stage named in `pipeline-state.md` → `next action`.
`$VAULT` = the Zettelkasten root; `$COURSE` = the course project folder.

## Stage 0 — Intake (no gate)

Preconditions: the user has named (or the invocation folder contains) an
abstract note with a working title, thesis, and section outline.

1. Read the abstract note. Extract: title, thesis sentence(s), section
   outline, word band (from the user/assignment; ask if absent).
2. Scaffold: `mkdir -p "$COURSE/term-paper/research" "$COURSE/term-paper/drafting" "$COURSE/term-paper/work-reports"`.
3. Clone the build from the ReSem paper (4 levels below `$VAULT` is
   required for the shared `draftdown` import):
   ```bash
   SRC="$VAULT/projects/ReSem -- Kants early reception/final-paper/paper-drafting"
   DST="$COURSE/term-paper/drafting"
   cp "$SRC/generate_draft.py" "$SRC/lint_draft.py" "$DST/"
   cp -r "$SRC/templates" "$DST/templates"
   ```
   Then grep the copies for the string `resem` and update only
   output-filename prefixes to a course-appropriate prefix (e.g.
   `philgod-`); leave template filenames untouched (the scripts
   reference them by name).
4. Seed `drafting/draft.md`: vault-style frontmatter (id = timestamp,
   `title: "Draft: <working title>"`, course tag, `upstream:` links to
   the abstract and `paper-plan.md`, `bibliography: references.bib`,
   `author:` the user), then one `## §n -- <name>` heading per outline
   section. Seed `drafting/references.bib` with a comment line only.
   Seed `research/quote-bank.md` with `# Quote Bank — <title>` only.
5. Derive per-section word budgets: target = midpoint of the band;
   weights ≈ intro 10%, conclusion 13%, remainder split over the middle
   sections proportional to their argumentative load (the section doing
   the paper's own arguing gets the largest share). Round to 50s; must
   sum to the target. Record the table in `pipeline-state.md`.
6. Write `pipeline-state.md` from the template below.
7. Build check: `python3 lint_draft.py draft.md` (expect pass), then
   `python3 generate_draft.py --format md --clean` (expect an output
   file). Delete the build artifact after checking.
8. Work-report + commit (`Phil of God: pipeline stage 0 — scaffold`).
   Proceed directly to Stage 1 in the same session if context allows;
   otherwise stop with status `stage 1 pending`.

### pipeline-state.md template

```markdown
---
title: "Pipeline State — <short paper name>"
updated: <date>
---

# Pipeline State

**Paper:** <working title>
**Abstract:** <relative path to abstract note>
**Word band:** <low>–<high> (target <mid>)

## Current
- stage: <n> (<stage name>)
- status: <not started | in progress | at gate <n>>
- next action: <one line>

## Section word budgets
| § | Section | Budget |
|---|---------|--------|
| ... | ... | ... |

## Decision log
- <date> — <decision, verbatim user rulings included>
```

## Stage 1 — Corpus assembly + discovery → Gate 1

1. **Fixed track.** List the primary texts the abstract names or
   presupposes, with the exact parts (chapters/sections/page spans)
   the thesis needs.
2. **Discovery track.** Survey secondary literature via, in order:
   the vault (`zk-navigate`, `philograph` if the corpus is ingested),
   then web search. Goal: (a) the 3–6 secondary works an examiner
   would expect the paper to know; (b) a **novelty check** — search
   explicitly for prior statements of the paper's own objection
   (query the thesis's key terms in combination). Never assert a
   candidate is relevant until read; list it as a candidate with the
   evidence for its relevance (title, abstract, citation trail).
3. PDF availability per entry via the `find-source` skill. Missing →
   `pdf: MISSING` (Gate 1 matter; no autonomous downloads).
4. Write `research/reading-list.md`; every entry:
   ```markdown
   ### <Author, short title (year)>
   - bibkey: @<proposed key>
   - role: primary | foil | support | background
   - why: <one sentence tied to the thesis>
   - parts: <sections/pages to read>
   - pdf: <path | MISSING>
   ```
5. **Gate 1.** Write `work-reports/gate-1-<date>.md`: the list with a
   one-line recommendation per entry (keep/cut), novelty-check result,
   missing PDFs, and the standing question: _file Stage 2 readings as
   vault literature notes (nlit convention), yes or no?_ Present the
   summary, STOP.

## Stage 2 — Verified deep reading (no gate)

1. For each approved entry, run the `read-source` skill with an
   extraction brief: _"Extract, with exact page numbers, every passage
   bearing on: <the thesis's 3–5 load-bearing topics, from the
   abstract>. Verbatim quotes only; note the argumentative context of
   each in one sentence."_
2. Append results to `research/quote-bank.md` in the authoritative
   grammar (checked by `scripts/quotebank_lint.py`):
   ```markdown
   ## @<bibkey>
   source: <full citation>

   ### p. <N>        (or: ### pp. <N>-<M>)
   > <verbatim quote>

   context: <one sentence>
   ```
   Only `## @key` and `### p./pp.` lines are parsed; everything else is
   free annotation. Add each source to `drafting/references.bib` with
   the same key.
3. Per-text argument reconstruction (numbered steps, each step citing
   bank entries) appended under the source's section.
4. If the user opted in at Gate 1: file a vault literature note per
   source (`nlit` convention), additive only.
5. **Hard rule now active:** downstream stages cite only bank entries.
6. Work-report + commit. Continue to Stage 3.

## Stage 3 — Argument construction + stress test → Gate 2

1. Write `research/argument-map.md`: the interlocutor's argument as
   numbered steps, each with the bank keys it rests on; then the
   thesis's intervention — which step it attacks, with which passages.
2. **Referee pass.** Dispatch a fresh-context subagent with no stake in
   the thesis. Prompt (fill the brackets):
   > You are refereeing an MA paper plan before drafting; you have no
   > investment in its thesis. Read `research/quote-bank.md` and
   > `research/argument-map.md` at <paths>. The thesis: <thesis from
   > the abstract>. Attack it: (1) misreadings — does each step
   > attribute to the texts only what the quoted passages support?
   > (2) validity — do the steps follow? (3) the strongest reply
   > available to <interlocutor> from the quoted material; (4) the
   > objection a hostile examiner raises first. Report a numbered
   > list; per item: the objection, the bank keys it rests on, and a
   > severity — fatal / needs-answer / cosmetic. Do not soften.
3. Write `research/objections.md`: each objection + either a drafted
   response (citing bank keys) or an honest `UNRESOLVED` flag.
4. Expand the outline into `drafting/paper-plan.md`, paragraph level:
   ```markdown
   ## §<n> -- <section> (<budget> words)
   - P<n> (<words>) [<function>] <what the paragraph does> — evidence: <bank keys | none>
   ```
   Function vocabulary: claim / evidence / explication / objection /
   reply / transition / signpost / motivation. Budgets sum to the
   section budget; sections sum to target.
5. **Gate 2.** `work-reports/gate-2-<date>.md`: the plan, every
   objection with its response or `UNRESOLVED` flag and a
   recommendation each. Present summary, STOP. Rulings → Decision log.
````

- [ ] **Step 2: Verify grammar consistency with the linter**

Run: `grep -n "## @" ~/.claude/skills/paper-pipeline/references/stages-research.md` and `grep -n "RE_BANK" "$VAULT/scripts/quotebank_lint.py"`.
Expected: the documented grammar (`## @key`, `### p. N`, `### pp. N-M`) matches `RE_BANK_KEY` / `RE_BANK_PAGES` exactly.

- [ ] **Step 3: Commit (~/.claude repo)**

```bash
cd ~/.claude
git add skills/paper-pipeline/references/stages-research.md
git commit -m "paper-pipeline: research-phase stages (0-3) reference"
```
(Include the standard trailers.)

---

### Task 4: Drafting-phase reference (Stages 4–6)

**Files:**
- Create: `~/.claude/skills/paper-pipeline/references/stages-drafting.md`

**Interfaces:**
- Consumes: workspace filenames (Task 2); `paper-plan.md` paragraph format and quote-bank grammar (Task 3); `quotebank_lint.py` CLI (Task 1).
- Produces: Stage 4–6 procedures; the rubric and gate-3 report format.

- [ ] **Step 1: Write stages-drafting.md**

Write `~/.claude/skills/paper-pipeline/references/stages-drafting.md` with exactly this content:

````markdown
# Paper Pipeline — Stages 4–6 (drafting phase)

Execute ONLY the stage named in `pipeline-state.md` → `next action`.
Precondition for all three: Gate 2 passed (rulings in the Decision log).

## Stage 4 — Voice calibration (no gate)

1. Read the author's own recent papers (current run: the ReSem
   `draft.md`, the RePaper `working-draft-repaper.md`, and the two
   reflection notes in the course folder — same course, same register).
   Read for form, not content.
2. Write `drafting/style-profile.md`:
   - **Sentence habits:** typical length range and rhythm; how clauses
     stack; use of `--` dashes; hedging verbs actually used.
   - **Argument moves:** how claims are introduced, how objections are
     handled, how transitions are made (quote 2–3 real transition
     sentences).
   - **Citation practice:** how quotes are woven in vs. block-quoted;
     footnote usage.
   - **Terms of art:** italicization practice; German/Latin usage.
   - **Blocklist (LLM tells to avoid):** dramatic openings; triadic
     flourishes; the "not X but Y" antithesis drone; rhetorical
     questions; "crucially/importantly" inflation; italics for
     emphasis beyond terms of art; any register the samples never use.
   - **Few-shot exemplars:** paste three verbatim paragraphs from the
     samples — one expository, one argumentative, one transition.
3. Work-report + commit. Continue to Stage 5.

## Stage 5 — Section drafting (no gate)

For each section of `drafting/paper-plan.md`, in order:

1. Checkpoint-commit `draft.md` before touching it.
2. Inputs for the run: the section's plan rows; the bank entries those
   rows name; `style-profile.md` (obey the blocklist; imitate the
   exemplars); the previously drafted sections (continuity).
3. Draft the section into `draft.md` under its heading. Rules:
   - One paragraph per plan row, doing that row's function, within
     ±20% of its word budget.
   - Citations only as `[@key, p. N]` backed by the bank.
   - Uncertainty → `` `? ...` `` inline draftnote, never confident prose.
4. Verify: `python3 lint_draft.py draft.md` AND
   `python3 "$VAULT/scripts/quotebank_lint.py" drafting/draft.md research/quote-bank.md`
   — fix errors before proceeding.
5. Self-audit against the plan: for each paragraph, does it do its
   row's function? Note deviations as `? PLAN-DEVIATION: ...` notes.
6. Commit (`Phil of God: pipeline stage 5 — draft §<n>`).

After the last section: work-report; continue to Stage 6.

## Stage 6 — Global revision loop → Gate 3

Bounded: MAX 3 iterations. Each iteration, in order (checkpoint-commit
before each pass that edits `draft.md`):

1. **Continuity pass.** Read the whole draft; fix transitions,
   duplicated exposition, and signposting against the plan.
2. **Budget pass.** Word count via the draftdown counter
   (`python3 "$VAULT/scripts/wordcount_toc.py"` on the draft — NB its
   known backtick/fence bug inflates counts; sanity-check any
   surprising number). Trim to the band; move cut prose to
   `drafting/parked-prose.md`, never delete it.
3. **Rubric scoring.** Score 1–5 each, with one line of evidence:
   - _Thesis clarity_ (5 = one-sentence statable from the draft alone;
     3 = present but diffuse; 1 = not findable).
   - _Textual grounding_ (5 = every load-bearing claim page-cited from
     the bank; 3 = scattered gaps; 1 = assertions carry the argument).
   - _Objection handling_ (5 = strongest referee objection answered in
     the text; 3 = acknowledged; 1 = ignored).
   - _Voice fidelity_ (5 = blind test would pass as the author's; 3 =
     mixed; 1 = obviously machine).
4. **Stop check.** If no criterion improved vs. the previous iteration,
   or this was iteration 3: stop iterating.

Then:

5. **Citation spot-check.** Dispatch a subagent:
   > Verify quotations. Inputs: `drafting/draft.md`,
   > `research/quote-bank.md`, PDF paths in `research/reading-list.md`.
   > Sample 10 citations at random from the draft (list their line
   > numbers). For each, open the source PDF at the cited page and
   > confirm the quoted words appear verbatim (or the paraphrase is
   > fairly supported). Report per citation: OK / MISMATCH /
   > UNVERIFIABLE + one line. Do not fix anything.
   Any MISMATCH → fix from the PDF, re-run quotebank_lint, and note it.
6. **Builds.** `python3 generate_draft.py --format pdf` (annotated) and
   `python3 generate_draft.py --format pdf --clean`; also
   `--format docx --clean` for sharing.
7. **Gate 3.** `work-reports/gate-3-<date>.md`: rubric trajectory per
   iteration, spot-check results, unresolved `?` notes, `UNRESOLVED`
   referee objections, final word count. Present summary with the
   build paths, STOP. The pipeline ends here; further revision is
   normal collaborative editing, outside the pipeline.
````

- [ ] **Step 2: Cross-check names against Tasks 1–3**

Verify: `quotebank_lint.py` invocation matches Task 1's CLI; `paper-plan.md`, `style-profile.md`, `parked-prose.md` paths match Task 2's layout; function vocabulary matches Task 3's list. Run: `grep -o 'quotebank_lint.py[^`]*' ~/.claude/skills/paper-pipeline/references/*.md` — both files must show the identical two-argument form.

- [ ] **Step 3: Commit (~/.claude repo)**

```bash
cd ~/.claude
git add skills/paper-pipeline/references/stages-drafting.md
git commit -m "paper-pipeline: drafting-phase stages (4-6) reference"
```
(Include the standard trailers.)

---

### Task 5: Run Stage 0 for the Marion/Kant paper

This task executes `references/stages-research.md` → Stage 0 literally; it is the end-to-end test of those instructions. Deviations mean the instructions are wrong — fix the reference doc, then redo the step.

**Files:**
- Create: `$COURSE/term-paper/` workspace (per Stage 0), including `pipeline-state.md`, `drafting/draft.md`, `drafting/references.bib`, `research/quote-bank.md`, `work-reports/stage-0-2026-07-26.md`
- Create (copies): `drafting/generate_draft.py`, `drafting/lint_draft.py`, `drafting/templates/`

**Interfaces:**
- Consumes: Stage 0 procedure (Task 3); the abstract at `$COURSE/term-paper-marion-kant-intensive-magnitude.md`.
- Produces: a workspace in state `stage: 1, status: not started` — the next `/paper-pipeline` invocation runs Stage 1.

- [ ] **Step 1: Scaffold and clone per Stage 0 (steps 1–3 of the reference)**

Run the mkdir and cp commands from the reference doc with `$COURSE="$VAULT/projects/Lecture Course -- Philosophy of God"`. Then `grep -n "resem" drafting/generate_draft.py drafting/lint_draft.py` and change only output-filename prefixes to `philgod-` (template filename references stay).

- [ ] **Step 2: Seed the workspace files (steps 4–6 of the reference)**

`drafting/draft.md` frontmatter: id from `date +%Y%m%d%H%M`, title `"Draft: The Matter of Appearance: Intensive Magnitude and the Limits of Marion's Non-Metaphysical Phenomenology"`, tag `"#lecture-course-philosophy-of-god"`, upstream links to the abstract and `paper-plan.md`, `bibliography: references.bib`, author `"Severin Gartland"`; then the five section headings from the abstract's outline. Budgets (band 3000–3500, target 3250, per the Stage 0 weights — §4 carries the paper's own argument):

| § | Section | Budget |
|---|---------|--------|
| 1 | Introduction | 350 |
| 2 | Marion on intensive magnitude and the categories | 750 |
| 3 | The System of Principles and the constitutive/regulative distinction | 800 |
| 4 | Subjective capacity vs. transcendental conditions | 900 |
| 5 | Conclusion | 450 |

`pipeline-state.md` from the template, `stage: 1`, `status: not started`, `next action: run Stage 1 (corpus assembly + discovery) per references/stages-research.md; ends at Gate 1`, Decision log seeded with the Stage 0 entry and the gate definitions.

- [ ] **Step 3: Build check (step 7 of the reference)**

Run: `cd "$COURSE/term-paper/drafting" && python3 lint_draft.py draft.md && python3 generate_draft.py --format md --clean`
Expected: lint passes; an output `.md` appears. Also run the citation linter on the empty bank: `python3 "$VAULT/scripts/quotebank_lint.py" draft.md ../research/quote-bank.md` — expected `0 error(s), 0 warning(s)`. Delete the build artifact.

- [ ] **Step 4: Work-report**

Write `work-reports/stage-0-2026-07-26.md`: what was scaffolded, the budget table, the `philgod-` prefix change, build-check results, and that Stage 1 is next (ends at Gate 1).

- [ ] **Step 5: Commit (vault repo)**

```bash
cd "$VAULT"
git add "projects/Lecture Course -- Philosophy of God/term-paper"
git commit -m "Phil of God: pipeline stage 0 — scaffold term-paper workspace"
```
(Include the standard trailers.)

---

## Self-review record

- **Spec coverage:** state machine + skill (Task 2); stage instructions incl. gates, referee, spot-check, rubric, novelty check (Tasks 3–4); citation hard rule mechanised (Task 1); Stage 0 first run (Task 5). Spec items deliberately NOT built now: Stages 1–6 execution (they run via the skill after this build), vault-literature-note filing (a Gate 1 decision at run time).
- **Placeholders:** none — all file contents are verbatim in the tasks.
- **Type consistency:** `quotebank_lint.py` CLI two-arg form identical in Tasks 1, 2, 4, 5; quote-bank grammar identical in Tasks 1 and 3; workspace filenames identical in Tasks 2–5.
