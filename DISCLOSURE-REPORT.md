# `attr disclose` — making the statement legible

Branch `palimpsest-disclosure`. Purely additive to the text renderer of
`disclose.py`; no measurement changed.

## What was found on arrival

**Item 1 was already done on `master`.** The brief describes `disclose.py`
returning the empty string when `has_story=False`, pinned by
`test_disclose.py::test_disclosure_is_empty_for_a_file_with_no_story`. Neither
exists in this checkout. Commit `b7f79a3` ("final review fix wave — disclosure
honesty and prose-only minting") had already replaced the empty return with a
scoped statement, and renamed the pinned test to
`test_disclosure_with_no_story_still_states_the_scope_and_the_limits`. The
briefing was written against an earlier tree.

What was still missing in that branch is what items 2–5 add, so the no-story
case has been carried the rest of the way: it now renders the same body
sections the storied case does. That is item 1's remaining half — "plus
everything below that applies" — and the renamed pinned test was extended to
assert it.

## The five items

### 1. The `has_story=False` branch

`text` is now a single linear renderer. The no-story headline paragraph is
inserted after the header line; every section below it — capture start, token
composition, per artifact, origin coverage, the floor paragraph, sessions,
surviving wording, rewritten, capture gaps, limits — renders identically in
both branches. A section can no longer be silently absent from the case where
absence is most misreadable.

The headline paragraph's closing sentence was changed from "Read it against the
limits below" to "Read it against the composition, the coverage and the limits
below", since there is now more than the limits to read it against.

**Pins:** `test_disclosure_with_no_story_still_states_the_scope_and_the_limits`
(extended, four new assertions) and
`test_disclosure_with_no_story_still_reports_the_full_composition` (new).

**Before:** `AssertionError: assert 'TOKEN COMPOSITION' in 'DISCLOSURE:
drafts/a.md (ledger tip=tip)\n\nNo hooked-agent contribution is recorded…'`
and `assert ' total tokens in scope: 2' in [...]`. **After:** pass.

### 2. Every count has a denominator

New frozen `Composition` dataclass, built by `_composition()` from a single
`audit()` report. It re-sorts what `audit()` already counted into five columns —
known-agent, other agent identities, human, uncertain, unresolved — over one
stated total, which is `sum(report.totals.values())`: the count of tokens
`audit()` itself iterated. Each is printed as a count *and* a share.

The human total, previously omitted entirely, is now printed next to the machine
total. That omission was the flattering one: without it the machine figure has
nothing to be measured against.

`other_agent_tokens` is derived by subtraction, so the columns are exhaustive by
construction and always sum to the stated total. It catches an agent identity
present in the ledger but absent from the configured hooked-agent set — machine
text that `known_agent_tokens` does not count. It renders on its own line only
when non-zero, and it is never folded into the known-agent total, whose
definition it would change.

A `PER ARTIFACT` section gives each file in scope its own line with its own
denominator, via one `audit()` call per path. A project-wide statement over
several drafts otherwise averages them, and an examiner reads one artifact.

**Pins:** `test_disclosure_gives_the_scope_composition_a_denominator`,
`test_disclosure_gives_each_artifact_its_own_composition`.

**Before:** `assert ' total tokens in scope: 8' in ['DISCLOSURE: …', '', 'TOKEN
TOTALS (current, token layer, …']` — the section printed known-agent and
unknown only. **After:** pass.

### 3. Coverage stated, and stated as a floor

`ORIGIN COVERAGE` reports two fractions: established origin (known-agent +
human) against the scope total, and unestablished (unresolved + uncertain)
against the same total. Then, within the established part only, how the writing
divides — the line that makes the machine/human comparison visible.

`WHY THE MACHINE FIGURE IS A FLOOR` is a prose paragraph (`_FLOOR`) stating why
the recorded machine figure is a lower bound: every capture failure the system
knows about — the paste gap, a hook or watcher outage, a declined bash sweep,
pre-baseline text — moves machine text *out* of the known-agent column, and none
moves human text *into* it. It closes by saying that nothing in the output is an
estimate of total machine contribution and none of the percentages may be read
as one.

No headline "X% machine" figure is printed anywhere.

**Pins:** `test_disclosure_states_coverage_and_the_machine_share_within_it`,
`test_disclosure_states_that_the_machine_figure_is_a_floor`.

**Before:** `assert ' established origin (known-agent + human): 5 of 8 (62.5%)'
in [...]` and `assert 'FLOOR' in 'DISCLOSURE: … TOKEN TOTALS …'`. **After:**
pass.

### 4. Capture start date

`_capture_start()` returns `(commit, authored_at)` of the first
`capture == "baseline"` entry in `result.commits`. `ledger_reader` requires the
first content event to be the unknown baseline and refuses any later one, so
that entry is the date observation began. Read, not derived — it is a
`CommitInfo` already in the replayed result.

Rendered as the first line of the body, since the unestablished share cannot be
weighed without it. When no baseline commit appears in the replayed history the
line says so explicitly and states that the period covered cannot be named,
rather than printing a date the report does not have.

**Pins:** `test_disclosure_names_the_date_capture_started`,
`test_disclosure_says_when_the_capture_start_is_not_recorded`.

**Before:** `assert 'CAPTURE START: 2026-01-05T09:00:00Z (baseline commit base)'
in '…'` — the string appeared nowhere. **After:** pass.

### 5. The decline log under CAPTURE GAPS

`_read_declines()` reads `.attribution/bash-sweep-skips.log`, the same file
`cli.py`'s status command reads and `hook_snapshot._note` writes. The path
constant `SKIP_LOG_RELATIVE` now lives in `disclose.py` and `cmd_status` imports
it, so the CLI and the disclosure cannot drift onto different files.

Reported: how many declines, the period they span (first and last timestamp),
and — where an entry names a path inside the disclosed scope — that fact, with
per-path counts. Path matching is deliberately liberal (full relative path or
bare file name), matching `hook_snapshot.paths_named_in`: a false positive costs
the reader one look at a log line, a false negative leaves a decline over the
submitted draft unmentioned. The line also states that the log truncates command
text, so an entry naming no in-scope path may still have touched one.

Four states, each rendered distinctly, so "we did not look" can never be
mistaken for "we looked and found nothing":

| State | Rendering |
| --- | --- |
| log read, entries present | `declined bash sweeps: 3 recorded in …, first …, last …` |
| log read, empty | `declined bash sweeps: none recorded in …, which is present and empty.` |
| log absent | `declined bash sweeps: no log is present at … the three cannot be told apart from here, so no count is claimed.` |
| log unreadable | `declined bash sweeps: the log at … could not be read (<reason>), so no count is claimed.` |
| no vault supplied | `declined bash sweeps: not inspected … Read that as unknown, not as zero.` |

`cmd_disclose` passes `vault=cfg.vault`; a library caller that supplies none
gets "not inspected" rather than silence.

**Pins:** `test_disclosure_surfaces_declined_bash_sweeps_under_capture_gaps`,
`test_disclosure_never_renders_a_missing_decline_log_as_zero`,
`test_disclosure_does_not_claim_zero_declines_when_it_never_looked`,
`test_disclosure_reports_an_empty_decline_log_as_empty`, and end to end through
the CLI, `test_cli.py::test_disclose_reads_the_decline_log_from_the_vault`.

**Before:** three of these failed with `TypeError: disclose() got an unexpected
keyword argument 'vault'`; the others with `assert 'declined bash sweeps: not
inspected' in '…'` and `assert 'declined bash sweeps: 1 recorded' in '…'`.
**After:** pass.

## One unrequested change, and why

Adding the decline line under `CAPTURE GAPS:` produced this:

```
CAPTURE GAPS:
  none
  declined bash sweeps: 3 recorded in …
```

A bare `none` directly under the header, with a decline count on the very next
line, is the one arrangement a reader takes for "no capture gaps" while gaps are
named immediately below it — the exact failure mode this task exists to close.
The two sources are now labelled:

```
CAPTURE GAPS:
  ledger caveats (commits whose capture confidence is reduced): none
  declined bash sweeps: 3 recorded in …
```

`test_disclosure_capture_gaps_header_shows_none_when_absent` and
`test_disclosure_renders_capture_gaps_when_present` were updated to the labelled
form. Both tests' stated purpose — that a reader can tell "no gaps" from "this
statement doesn't check for gaps" — is served by the change, not weakened by it.

## JSON consistency

Percentages are rounded once, in `_share_value()`, and both renderings read that
one function, so a fraction asserted in prose is byte-recoverable from
`--json`. `to_dict()` gained `composition`, `per_artifact`, `coverage`,
`capture_start`, `declined_bash_sweeps`, and `limits.machine_figure_is_a_floor`.
Every pre-existing key keeps its name, position and value.

`coverage` is a property derived from `self.composition`; it measures nothing.

**Pin:** `test_disclosure_json_carries_the_same_numbers_the_text_asserts`.
**Before:** `KeyError: 'composition'`. **After:** pass.

## Confirmation that no measurement changed

**Files touched.** Two source files, two test files:

```
 scripts/attribution/cli.py                 |   8 +-
 scripts/attribution/disclose.py            | 548 +++++++++++++++++++++++++++--
 scripts/tests/attribution/test_cli.py      |  31 ++
 scripts/tests/attribution/test_disclose.py | 244 ++++++++++++-
 4 files changed, 795 insertions(+), 36 deletions(-)
```

`engine.py`, `lineage.py`, `span_match.py`, `tokenizer.py`, `store.py`,
`reports.py`, `ledger.py`, `ledger_reader.py`, `breakrule.py`, `descent.py`,
`claims.py`, `runs.py`, `models.py` — untouched. The replay path is untouched.
`ENGINE_VERSION` is still `"origin-v4"`; no cache invalidation.

`reports.py` is used read-only: `audit()`, `worklist()`, `_caveat_dicts`,
`_format_hull`, `_selected_paths`, `_known_agents`, `_compact_json`, and the
`AuditReport` type. Nothing in it was edited.

`cli.py`'s two changes are a keyword argument added to the `disclose()` call and
`cmd_status` reading its log path from the shared constant instead of an inline
literal. `cmd_audit` and its exit-code path (INV-2) are untouched; origin
assignment (INV-1) is untouched.

**Empirical check.** A worktree was created at `master` (`d24577c`). An
identical vault was built under each checkout — a baseline, an agent snapshot, a
human rewrite over the agent's sentence, a second human file — and every
measuring command run under both, with SHAs and timestamps normalised:

```
attr audit --all --json          attr worklist --all --json
attr audit --all                 attr worklist --all --broken --json
attr audit --all --submitted-only --json
attr runs --json                 attr stats --json
attr blame drafts/paper.md --json
attr report drafts/paper.md --format jsonl
```

`diff` of the two outputs: **empty**. The snapshot is substantive — 14
known-agent tokens, 9 pre-baseline unknown, an 8-token fragment note, a live
root with `max_signal` 0.769 and a real hull, and per-line blame states.

A second comparison ran `attr disclose --all --json`, `attr disclose
drafts/paper.md --json` and `attr disclose drafts/notes.md --json` under both
checkouts and diffed only the ten keys that existed before this change plus both
limit strings. **Identical.** The disclosure's pre-existing fields report exactly
what they reported on `master`.

**Test suite.** Baseline `463 passed, 1 xfailed`; now `476 passed, 1 xfailed` —
thirteen new tests, no test changed its verdict. `ruff check attribution/
tests/attribution/` clean. `tests/test_template_lib.py::
test_extract_field_raw_wikilink_with_hash` still fails on `master` too;
untouched, as instructed.

## Verbatim rendered output

Both statements below are real `attr disclose` output, produced by building a
temporary vault with a real ledger: pre-existing prose captured at the baseline,
one hooked `claude` snapshot, one human snapshot over it, a second purely human
file, and a three-line decline log two of whose entries name `drafts/paper.md`.

### Has-story case

```
$ attr disclose drafts/paper.md   (exit 0)
DISCLOSURE: drafts/paper.md (ledger tip=c88aa6b85602d60fb12a6a134e63e6891da7dde3)

CAPTURE START: 2026-08-21T19:56:38+02:00 (baseline commit e2231b5669923a9f20f7e79699ccac8607288d4f). Nothing written before that commit was observed: the prose already on disk entered the ledger as a single unresolved-origin baseline, so its unresolved status records when capture began and nothing about who wrote it.

TOKEN COMPOSITION (current, token layer, no threshold -- every surviving token in scope, by what capture established about it):
  total tokens in scope: 97
  known-agent: 34 (35.1%)
    claude: 34 (35.1%)
  human: 38 (39.2%)
  uncertain: 0 (0.0%) -- written during a capture-layer outage, so authorship was never established and cannot be claimed as the author's own
  unresolved origin: 25 (25.8%) -- pre-baseline or conflicting capture history, not evidence either way

PER ARTIFACT (the same composition, one line per file in scope):
  drafts/paper.md: 97 tokens -- known-agent 34 (35.1%), human 38 (39.2%), uncertain 0 (0.0%), unresolved origin 25 (25.8%); established origin 72 (74.2%)

ORIGIN COVERAGE (how much of the scope capture established an author for, and how that part divides):
  established origin (known-agent + human): 72 of 97 (74.2%)
  unestablished (unresolved origin + uncertain): 25 of 97 (25.8%)
  of the 72 tokens with an established origin: known-agent 34 (47.2%), human 38 (52.8%)

WHY THE MACHINE FIGURE IS A FLOOR:
The known-agent count is a floor, not an estimate. Every way this system is known to lose sight of a token hides machine text, and none of them hides human text: prose pasted from a chat window is recorded human, because no hook claims it; an edit made while a hook or the watcher was down is recorded human or uncertain under the same presumption; a declined bash sweep leaves an agent's Bash edit to that presumption; and text already present at the baseline is recorded unresolved for reasons that have nothing to do with who wrote it. Each of those moves machine text into the human, uncertain or unresolved columns; no failure moves human text into the known-agent column. The machine share of this scope can only be higher than the recorded figure, never lower. Nothing stated here is an estimate of total machine contribution, and none of the percentages above may be read as one.

AGENT SESSIONS (commits currently touching this scope -- agent, commit, when, how captured):
  claude	362d557ec5386cacaee02fd000e3673af8d03721	2026-08-21T19:56:38+02:00	hook

SURVIVING MACHINE WORDING NOT VISIBLE ABOVE (spans where no token itself reads as agent-authored, but a live root still measures identity against it -- in addition to, not instead of, the known-agent tokens counted above):
  none currently measured

REWRITTEN (every measured taint root broken; surviving agent tokens, where noted, are still counted above -- a break is a claim about WORDING, not a guarantee the span is token-clean; style check advised, see `attr worklist --broken`):
  none

CAPTURE GAPS:
  ledger caveats (commits whose capture confidence is reduced): none
  declined bash sweeps: 3 recorded in .attribution/bash-sweep-skips.log, first 2026-08-20T16:54:52, last 2026-08-21T16:24:20. Each is a window in which an agent's Bash edit was left unclaimed, so the audit presumption records that edit as the author's own writing. 2 name a path inside this disclosed scope: drafts/paper.md (2). The log truncates command text, so an entry that names no in-scope path here may still have touched one.

LIMITS OF THIS DISCLOSURE:
This system tracks machine text that entered through a hooked agent. Text pasted from a chat window is captured and recorded as human-authored -- not unknown -- because no hook claimed it, so no root is minted for it and nothing in this statement can surface it. The claim this disclosure supports is "machine text that entered through a hooked agent is tracked", not "this draft contains no undisclosed machine text." The only mechanical check against this gap would be a watermark scan over the human- and baseline-attributed spans; `attr runs` does not provide it -- it reports only spans already attributed to a hooked agent, not the human-labelled spans this gap lives in. Such a scan, if built, would carry the same weaknesses `attr runs` states for the agent side: a run of tens of tokens, the provider's own detection key, degraded reliability under heavy interleaved revision, and absence of a watermark is never evidence of human authorship.
The ideation boundary: if a model supplies an outline or a line of argument in conversation and the author types out every word, no token is agent-authored, so this ledger has nothing to see and nothing to disclose. That is by design, not a gap in capture -- ideas arriving from a model in conversation are not tracked; what is tracked is machine-written text that is still present.
```

### No-story case

```
$ attr disclose drafts/notes.md   (exit 0)
DISCLOSURE: drafts/notes.md (ledger tip=c88aa6b85602d60fb12a6a134e63e6891da7dde3)

No hooked-agent contribution is recorded for drafts/notes.md at ledger tip c88aa6b85602d60fb12a6a134e63e6891da7dde3: no known-agent token survives in this scope, and no taint root -- live or broken -- is measured in it. That is a statement about what capture saw, not a clean bill of health. Read it against the composition, the coverage and the limits below, which say what this silence can and cannot rule out.

CAPTURE START: 2026-08-21T19:56:38+02:00 (baseline commit e2231b5669923a9f20f7e79699ccac8607288d4f). Nothing written before that commit was observed: the prose already on disk entered the ledger as a single unresolved-origin baseline, so its unresolved status records when capture began and nothing about who wrote it.

TOKEN COMPOSITION (current, token layer, no threshold -- every surviving token in scope, by what capture established about it):
  total tokens in scope: 14
  known-agent: 0 (0.0%)
  human: 14 (100.0%)
  uncertain: 0 (0.0%) -- written during a capture-layer outage, so authorship was never established and cannot be claimed as the author's own
  unresolved origin: 0 (0.0%) -- pre-baseline or conflicting capture history, not evidence either way

PER ARTIFACT (the same composition, one line per file in scope):
  drafts/notes.md: 14 tokens -- known-agent 0 (0.0%), human 14 (100.0%), uncertain 0 (0.0%), unresolved origin 0 (0.0%); established origin 14 (100.0%)

ORIGIN COVERAGE (how much of the scope capture established an author for, and how that part divides):
  established origin (known-agent + human): 14 of 14 (100.0%)
  unestablished (unresolved origin + uncertain): 0 of 14 (0.0%)
  of the 14 tokens with an established origin: known-agent 0 (0.0%), human 14 (100.0%)

WHY THE MACHINE FIGURE IS A FLOOR:
The known-agent count is a floor, not an estimate. Every way this system is known to lose sight of a token hides machine text, and none of them hides human text: prose pasted from a chat window is recorded human, because no hook claims it; an edit made while a hook or the watcher was down is recorded human or uncertain under the same presumption; a declined bash sweep leaves an agent's Bash edit to that presumption; and text already present at the baseline is recorded unresolved for reasons that have nothing to do with who wrote it. Each of those moves machine text into the human, uncertain or unresolved columns; no failure moves human text into the known-agent column. The machine share of this scope can only be higher than the recorded figure, never lower. Nothing stated here is an estimate of total machine contribution, and none of the percentages above may be read as one.

AGENT SESSIONS (commits currently touching this scope -- agent, commit, when, how captured):
  none

SURVIVING MACHINE WORDING NOT VISIBLE ABOVE (spans where no token itself reads as agent-authored, but a live root still measures identity against it -- in addition to, not instead of, the known-agent tokens counted above):
  none currently measured

REWRITTEN (every measured taint root broken; surviving agent tokens, where noted, are still counted above -- a break is a claim about WORDING, not a guarantee the span is token-clean; style check advised, see `attr worklist --broken`):
  none

CAPTURE GAPS:
  ledger caveats (commits whose capture confidence is reduced): none
  declined bash sweeps: 3 recorded in .attribution/bash-sweep-skips.log, first 2026-08-20T16:54:52, last 2026-08-21T16:24:20. Each is a window in which an agent's Bash edit was left unclaimed, so the audit presumption records that edit as the author's own writing. None of them names a path inside this disclosed scope. The log truncates command text, so an entry that names no in-scope path here may still have touched one.

LIMITS OF THIS DISCLOSURE:
This system tracks machine text that entered through a hooked agent. Text pasted from a chat window is captured and recorded as human-authored -- not unknown -- because no hook claimed it, so no root is minted for it and nothing in this statement can surface it. The claim this disclosure supports is "machine text that entered through a hooked agent is tracked", not "this draft contains no undisclosed machine text." The only mechanical check against this gap would be a watermark scan over the human- and baseline-attributed spans; `attr runs` does not provide it -- it reports only spans already attributed to a hooked agent, not the human-labelled spans this gap lives in. Such a scan, if built, would carry the same weaknesses `attr runs` states for the agent side: a run of tens of tokens, the provider's own detection key, degraded reliability under heavy interleaved revision, and absence of a watermark is never evidence of human authorship.
The ideation boundary: if a model supplies an outline or a line of argument in conversation and the author types out every word, no token is agent-authored, so this ledger has nothing to see and nothing to disclose. That is by design, not a gap in capture -- ideas arriving from a model in conversation are not tracked; what is tracked is machine-written text that is still present.
```

## Concerns

**One, and it is about the briefing, not the code:** item 1 was already
implemented on `master`, and the test the brief names as the pin for it no
longer exists. Nothing was reverted or re-done; the existing implementation was
extended and its renamed pinned test strengthened.

**Nothing required changing a computation to render it.** Every figure in the
new output came off an `AuditReport`, off `result.commits`, or off the decline
log on disk. The one place that looked like it might have — the per-artifact
denominator — is served by calling `audit()` once per path, which is how every
other scoped report in the codebase gets a per-path answer.

**One judgement call worth a reviewer's eye:** `other_agent_tokens` is derived by
subtraction rather than by re-scanning tokens, so the columns cannot fail to sum
to the total. It is zero in every current deployment (`disclose()` infers the
agent set from surviving tokens when the caller supplies none, and `cfg.agents`
covers the configured set when it does). It exists so that an agent identity in
the ledger but absent from the configured hooked-agent set — machine text that
`known_agent_tokens` does not count — surfaces on its own line rather than
vanishing into an unexplained gap between the columns and the total.
