# Watcher crash-loop — root cause diagnosis (2026-08-19)

**Status:** fixed and verified 2026-08-20. Capture is live; the 17h window is attributed
to `Severin <human@attribution>` via ledger commit `91b2ce5 catchup: scope drift`.

**Impact:** no ledger capture between 01:43 and 19:14 (~17.5h). Authorship survived intact,
but the per-edit granularity inside that window is unrecoverable — it collapsed into one
catch-up commit.

> **Correction, 2026-08-20.** The first pass of this document blamed catch-up staging for
> exceeding `WatchdogSec`, and dated the suspend at 03:55 as incidental. Both were wrong,
> and the fixes were initially aimed at the wrong defect. The measured account is below.
> If you are reading this for the cause, read §Real cause, not §Defect A.

## Timeline, from journalctl

| time | event |
|---|---|
| 01:43 | last successful ledger commit (tip `20838d7`) |
| 01:43:17 | `xhci_hcd 0000:3a:00.0: Controller not ready at resume -19` / `PCI post-resume error -19!` |
| 01:53:22 | **first `systemd-logind: Suspending...`** — the thrash loop begins |
| 01:58:49 | `Watchdog timeout (limit 30s)!` → SIGABRT. Coredump shows **every thread idle** |
| 02:00:40 → 04:41 | restart attempts, each failing on `start operation timed out` |
| 04:04:15 | a SIGTERM lands mid-`git add`, orphaning `.attribution/ledger.git/index.lock` |
| 04:04 → 19:14 | every restart fails instantly on the stale lock. Counter reaches **5,927** |
| 19:14 | stale-lock recovery clears the lock; catch-up commits the drift as human |

## Real cause — suspend/resume thrash blew wall-clock deadlines

Between 01:53:22 and 04:41 the machine attempted suspend **79 times** and failed every
time with `Failed to put system to sleep. System resumed again: Device or resource busy`,
retrying roughly every 110 seconds. A suspending process is frozen while the wall clock
keeps running, so systemd's deadlines expired against a watcher that was doing nothing
wrong.

The evidence that this — and not slow staging — is the cause:

1. **The coredump taken at the SIGABRT** shows the main thread in `time_sleep` and the
   remaining threads in `poll`/futex waits. Nothing was inside a git operation.
2. **A full `_stage_scope` equivalent, timed against a scratch index, takes 1.1s** for 287
   in-scope files (0.8s vault walk + 0.3s git) — not the 30s the original diagnosis assumed.
3. **Each failed start consumed only 2–3s of CPU** while burning 111s of wall clock
   (`Consumed 3.074s CPU time` against a 45s `TimeoutStartSec`). The process was frozen,
   not busy.
4. **Every service failure timestamp coincides exactly with a `PM: suspend exit`** line.

The thrash itself was root-caused the following day — it is syncthing blocking on a FUSE
mount inside the vault, not a wakeup event. See §The suspend thrash itself below.

## Defect A (as originally diagnosed) — DISPROVEN

The claim was that `catchup()` before `sd_notify("READY=1")` staged 284 files slowly enough
to cross the watchdog. Measurement (2) above refutes it, and measurement (1) shows the
watcher was not staging when it was killed. `catchup()` was still moved after readiness,
but on the correct rationale: readiness should mean "watching", and holding it open for
recoverable work only widens the window in which a startup kill can land mid-`git add`.

## Defect B — the amplifier: a stale lock was unrecoverable — CONFIRMED

A SIGTERM mid-`git add` orphans `index.lock`. `ledger._stage_scope` then raised
`RuntimeError: ledger add failed: ... 'index.lock': File exists` on every subsequent start,
and the process exited 1 forever. `fuser` confirmed no process held the lock. This is the
part of the original diagnosis that was right, and it is what converted a transient power
event into a 17-hour outage.

## Why this matters beyond the outage

Spec §4.6's audit presumption — "any post-baseline in-scope change not claimed by an agent
hook is human" — holds **only when the watcher is running**. This window violated its
precondition. Had a hooked agent session touched those files before the drift was captured,
the hook would have snapshotted the accumulated diff and attributed the author's uncaptured
human work to the agent. That is the inverse of the paste gap: the author's own writing
credited to the model.

## Fixes applied (2026-08-20)

1. **Stale-lock recovery** — `Ledger._git` splits into `_run_git` plus a retry: on a failure
   mentioning `index.lock`, `clear_stale_index_lock()` removes a lock older than 300s and
   retries once. Placed in `_git` so every write path is covered. Age-gated deliberately: a
   younger lock may belong to a live git process, and deleting that would corrupt a real write.
2. **`WatchdogSec` removed from the unit.** The watcher idles in a 0.5s sleep loop, so a
   missed ping never indicated a hang — it indicated a frozen process. The watchdog's only
   remedy is to kill, and one such kill caused the outage. `TimeoutStartSec` raised to 300s.
3. **`StartLimitIntervalSec=1h` / `StartLimitBurst=20`** so a pathological loop reaches a
   visible `failed` state instead of retrying 5,927 times unnoticed.
4. **Desktop notifications and a panel indicator** — `palimpsest-tray.service` shows
   green/amber/red in the GNOME panel and raises a notification on every state *transition*
   (critical, persistent, when capture stops). This is the direct answer to "the service said
   `active` for 17 hours and nothing said otherwise". Its dropdown also carries the last five
   snapshots via a new `attr recent` command — age, author, word delta, file.
   Sizes are **word**-level, not line-level, on purpose: this vault wraps a paragraph onto one
   line, so `--numstat` reports a full paragraph rewrite as `+1/-1`. One real snapshot reads
   `+1 -126` where lines would have said `+1 -1`.
5. **Liveness decoupled from capture work** — the tick loop now takes `capture_lock`
   non-blockingly (`watcher._tick`), so a long catch-up can no longer stall the heartbeat and
   make `attr status` report a healthy watcher as dead.
6. **Catch-up moved after `READY=1`**, on the rationale in §Defect A, and made non-fatal:
   watching without a catch-up still captures new edits; exiting captures nothing.

## The suspend thrash itself — root-caused 2026-08-20

The `xhci_hcd` line in the timeline was a red herring. The kernel log for any failed cycle
says plainly what happened:

```
Freezing user space processes failed after 20.009 seconds (1 tasks refusing to freeze):
task:syncthing  state:D
  fuse_dentry_revalidate <- __fuse_simple_request <- request_wait_answer
```

Syncthing syncs `~/Study/_Zettlekasten`, and `.git/versions` inside it is a **GitVersionsFS
FUSE mount** — a read-only synthetic view of git history served by a Python daemon. Scanning
it blocks syncthing in uninterruptible sleep, the kernel cannot freeze an unfreezable task,
and suspend aborts `EBUSY` after the 20s freeze timeout. logind then retries ~110s later,
forever.

**All 182 freeze failures in the week to 2026-08-20 name `syncthing`. Not one names anything
else.** A plain `du -sh .git` reproduces the hang by hand.

**Fix:** `/.git/versions` added to the vault's `.stignore`, so syncthing never descends into
the mount. `.stignore` is local-only config and is not itself synced, so this changes nothing
on other devices. After a syncthing restart the folder's initial scan completed in 4s.

Ignoring all of `.git` would be the broader move, but this vault has **no git remote** — the
only cross-device path for its history is syncthing itself, so that is the author's call, not
a silent default.

## Still open

- **The 17h window's per-edit granularity** is unrecoverable. Authorship is correct.
- **Whether to ignore all of `.git`** in syncthing — see above; syncing a live `.git` between
  machines is a known corruption risk, but here it is also the only history transport.
- **The Bash sweep has a narrow race.** Fixed 2026-08-20: the matcher now includes `Bash`,
  and `run_bash_sweep` claims in-scope files dirtied by a write-shaped Bash command. It relies
  on the watcher holding drift at ~zero, and declines — logging to
  `.attribution/bash-sweep-skips.log`, surfaced by `attr status` — when the heartbeat is stale
  or more than 10 files are dirty. Both guards fail toward `human`. What remains: the author
  typing in a draft during the exact window of an agent Bash call is credited to the agent.
