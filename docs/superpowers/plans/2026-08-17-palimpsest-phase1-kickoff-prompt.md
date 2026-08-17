# Palimpsest Phase 1 — Kickoff Prompt

Paste the block below verbatim as the first message to a fresh agent running in the vault root.

---

Implement Phase 1 of Palimpsest, the LLM-attribution capture layer for this
vault. Everything you need is in two committed documents — read both
fully before writing any code:

  1. Spec:  docs/superpowers/specs/2026-08-17-palimpsest-attribution-design.md
  2. Plan:  docs/superpowers/plans/2026-08-17-palimpsest-phase1-capture.md

Execute the plan with the superpowers:executing-plans skill (or
subagent-driven-development if you prefer), task by task, in order, checking
off steps as you go. The plan contains complete code and tests for every
task — follow it; do not redesign. Strict TDD: write the failing test, see
it fail, implement, see it pass, then commit exactly the pathspec listed in
the task's commit step.

Hard rules, non-negotiable:
- The main repo's working tree is dirty with my draft work, and some files
  may be pre-staged. NEVER run `git add -A`, `git add .`, or
  `git commit -a`. Stage only the explicit paths each task lists, and
  commit with an explicit pathspec (`git commit -m "..." -- <paths>`) so
  pre-staged files are never swept in. Never stage, commit, or modify
  anything under projects/ — the sole exception is Task 9's smoke test,
  which creates and deletes
  projects/Research Paper/drafts/palimpsest-smoke.md and touches nothing
  else there.
- scripts/attribution/hook_snapshot.py must stay stdlib-only (it runs
  outside the venv). The scripts project is uv-managed: add dependencies
  with `uv add`, never bare pip. Run tests as
  `cd scripts && .venv/bin/pytest tests/attribution/ -v`.
- Do not reformat, "improve", or edit any existing file except the two
  Modify targets the plan names (.claude/settings.json — merge, don't
  overwrite; it may not exist yet — and the root .gitignore — append only).
- If reality diverges from the plan (test directory layout, git message
  variants, watchdog API), make the minimal fix, note the deviation in your
  report, and keep the plan's interfaces exactly as written — later tasks
  and Phase 2 depend on those exact signatures.
- Task 9 steps 5–6 (verifying hook capture in a live Claude session;
  checking Codex hook support) need me — stop there and report; don't
  simulate them.

When done: full test suite green, watcher service running, and
`scripts/attr status` clean. Report any deviations and the Task 9 stop
point.
