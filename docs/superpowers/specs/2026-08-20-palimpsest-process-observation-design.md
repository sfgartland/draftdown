# Palimpsest — process observation as the attribution authority

**Status:** approved design
**Date:** 2026-08-20
**Supersedes:** the capture-authority half of `2026-08-17-palimpsest-attribution-design.md` §2

## 1. Why

The 2026-08-17 design states that the system "records which process caused bytes to
change" (§2) and that "attribution must not depend on agents self-reporting" (R6).
The implementation never did either. It inferred the writer from a Claude Code
hook, which is harness self-reporting by another name, and fell back to an audit
presumption when no hook fired.

On 2026-08-20 that gap produced a silent, systematic falsehood. A session started
in the paper's own subdirectory gets its own project scope, so the vault-root
`.claude/settings.json` never applied to it and the hook never fired. Every agent
edit from 2026-08-19 onward was recorded as the author's own writing: 262 commits,
206 of them in `draft.md`. Nothing reported a problem, because a missing hook and a
human edit are indistinguishable by construction.

A second failure the same day came from the same root: with no way to see who wrote
a file, a Bash sweep guessed from "what is dirty" and claimed 130 words of one
session's edit for another.

Both are instances of one defect: **the capture layer cannot see who wrote.**

## 2. Decisions

1. **The observer decides; the hook enriches.** For agent-versus-human the observer
   is authoritative, because it watched the write. The hook supplies what the kernel
   cannot see — session id, which agent, which tool. A hook claim with no matching
   observation is a discrepancy to report, never an attribution.
2. **Every event records its evidence level.** `observed`, `hook`, or `presumed`.
   Degradation is recorded rather than hidden, so a daemon outage is visible in the
   data instead of only in a log. Commits predating this change read as `presumed`.
3. **Root systemd system unit, fanotify, native filesystem.** The vault moves off
   fuseblk/NTFS-3G to ext4. inotify cannot report a PID; every mechanism that can
   needs `CAP_SYS_ADMIN`.
4. **Three buckets, config-driven.** Agent ancestry to the configured agent; an
   allowlisted interactive editor to `human`; anything else to `uncertain`. A
   syncthing write is an edit made on another machine, possibly by an agent there,
   and recording it as local human authorship is the same false claim as before.
5. **Concurrent writers within one debounce window yield `uncertain`.** The 08-17
   design assumed "editing is strictly sequential (author or agent, never
   concurrently)". Two agent sessions and the author overlapped in `draft.md` on
   08-20. Where the observation shows more than one distinct writer for one event,
   the honest answer is that authorship of that event is not established.

## 3. Architecture

```
OBSERVE   palimpsest-observerd (root, fanotify)
            │ append-only records: path, pid, comm, ancestry, mtime_ns, at
            ▼
SPOOL     .attribution/observed/*.jsonl     ← root writes, user reads
            │
CAPTURE   watcher (user) at flush time:
            correlate spool ∩ (path, since-last-flush)
            classify → agent | human | uncertain, evidence=observed
            no records → hook claim (evidence=hook) → presumption (presumed)
            ▼
LEDGER    shadow git, one commit per event, now carrying
          Attribution-Evidence: observed | hook | presumed
```

The privilege boundary is the spool. Root writes a directory it owns; the ledger
stays user-owned. Approach B (daemon commits directly) was rejected: it introduces a
second writer competing for `index.lock`, and an abandoned `index.lock` already cost
17 hours of capture on 2026-08-19. Approach C (run the watcher as root) was rejected:
it escalates a long-running process that shells out to git, for a capability needed
only to read events.

## 4. Components

- **`observer/classify.py`** — pure. `(comm, ancestry) → agent key | None`. Config
  driven, no I/O, exhaustively testable.
- **`observer/spool.py`** — pure. Append and read observation records; prune consumed
  ones. Defines the on-disk contract between root and user.
- **`observer/daemon.py`** — the only privileged part, and deliberately thin: fanotify
  → resolve pidfd → read `/proc` ancestry → append to spool. It makes no attribution
  decision, so a bug in it cannot mislabel anything, only fail to record.
- **`watcher_core`** — gains correlation: consult the spool for the path, else hook
  claim, else presumption. Emits the evidence level.
- **`ledger` / `ledger_reader`** — carry and validate `Attribution-Evidence`; absent
  means `presumed` for backward compatibility.

## 5. Failure modes

| condition | result |
|---|---|
| daemon not running | `evidence=hook` or `presumed`; nothing silently becomes `human` |
| daemon running, no record for the path | falls through to hook/presumption |
| two distinct writers in one window | `uncertain`, evidence `observed` |
| spool unreadable / malformed line | that line skipped and counted; capture continues |
| spool grows unbounded | pruned on consumption; size reported by `attr status` |

`attr status` reports daemon liveness and the count of events captured below
`observed` since the last check. The failure this subsystem exists to prevent is a
quiet one, so degradation is surfaced without being asked.

## 6. Testing

The privileged edge is thin by design; everything behind the spool is pure and runs
without root. Tests inject synthetic observation records, so correlation,
classification, evidence levels, concurrency and degradation are all covered in
ordinary pytest. `daemon.py` gets a fanotify-decode unit test over captured bytes;
its integration with the kernel is verified by hand once, at install.

Regression tests carried from 2026-08-20: an unnamed dirty file is never claimed;
`unknown` in place of `uncertain` breaks the reader.

## 7. Out of scope

Idea-level provenance, non-Linux support, per-write content diffing (the ledger
already holds content), and retroactive attribution of the 262 `uncertain` commits —
that information no longer exists.
