# Palimpsest — capture correctness and analysis performance (2026-08-20/21)

**Status:** landed and verified. 264 tests pass; `attr audit` completes in ~3 minutes
where it previously did not complete at all.

This session started as "is the watcher working?" and ended up rewriting the capture
authority, the report layer, the replay algorithm, and the cache format. The common
thread: **every defect found was a silent one.** Nothing reported a problem; the
system stated a falsehood confidently, or spent quarter-hours producing nothing.

---

## 1. Where things stand

| | state |
|---|---|
| watcher | running, drift 0, survives suspend |
| tray | running, green/amber/red, notifies on transitions |
| observer daemon | **written, not installed** — needs a native filesystem and a root unit |
| ledger | 4.9 MB, ~860 commits, healthy |
| cache | **6.67 MB** (was 301 MB) |
| `attr audit` | ~3 min cold; a hit loads in 8.5s but almost never hits (§5) |
| tests | 264, including 20 property tests over randomised edit sequences |

---

## 2. What was actually wrong

### 2.1 The 17-hour outage was not what the first diagnosis said

The original write-up blamed catch-up staging for exceeding `WatchdogSec`. Measurement
refuted it: a full scope stage takes 1.1s, the coredump taken at the kill shows every
thread idle, and each failed start consumed 2–3s of CPU while burning 111s of wall
clock. The real trigger was a **suspend/resume thrash loop** — 79 failed suspends
between 01:53 and 04:41, freezing the process through systemd's wall-clock deadlines.
One resulting kill landed mid-`git add` and orphaned the ledger `index.lock`, which
then failed every subsequent start identically 5,927 times.

The thrash itself was root-caused to **syncthing blocking in uninterruptible sleep on
GitVersionsFS**, the FUSE mount at `.git/versions`. All 182 freeze failures in that
week name `syncthing` and nothing else. Fixed by ignoring `/.git/versions` in
`.stignore`.

### 2.2 Attribution was silently disabled for every subdirectory session

The hook resolved the vault straight from `CLAUDE_PROJECT_DIR`. A session started
inside a paper's own folder gets **its own project scope**, so the vault-root
`.claude/settings.json` never applied to it. Every agent edit from such a session
filed no claim, and §4.6's audit presumption recorded it as the author's own writing.

The ledger shows the signature exactly: 53 Claude snapshots on 08-17 and 36 on 08-18,
then **zero from 08-19 onward**, while a session rooted in `paper-drafting/` ran
continuously from 08-19 10:41 making both Edit and Bash calls.

Fixed by walking up from `CLAUDE_PROJECT_DIR` to find `.attribution`, and registering
the hook in `~/.claude/settings.json` so it applies regardless of project root.

### 2.3 The audit could pass falsely

262 commits were reattributed to a new `uncertain` state (authorship never
established). The report layer had never been taught that state exists, so a unit of
purely uncertain text had no known-agent tokens and was not literally `unknown` — and
fell through to **`human`**. `worklist` never offered it for rewriting; `audit`
counted it nowhere.

19,087 tokens corpus-wide, **2,272 of them in the submitted body of the ReSem draft**.
The hole was masked only because audit still failed on surviving claude tokens.

### 2.4 Replay was quadratic in snapshot count

`_publish` appended a candidate to the exact-unit index on every save, so a paragraph
surviving untouched accumulated one identical candidate per snapshot and every later
lookup re-filtered them all. Cost scaled with prior-snapshot count, not file size: the
same draft cost 0.72s at event 192 and 2.43s at event 296.

---

## 3. Findings a future session must not re-derive

These cost real time to establish. Do not re-litigate them from first principles.

1. **`unknown` is reserved for the baseline.** `ledger_reader` raises on it anywhere
   else. Marking a broken-capture window `unknown` makes the entire history
   unreadable. That is why `uncertain` exists as a separate state. A guard test
   asserts this so it cannot be "simplified" away.
2. **Hook settings are re-read live**, not fixed at session start. An earlier memory
   note claimed the opposite and it is wrong.
3. **Hook coverage follows the session's project root**, not the vault. Check which
   directory under `~/.claude/projects/` a session's transcript lands in.
4. **The cache stores no history** — one snapshot per currently-live file. "Drop
   historical token rows" is not an available saving, and cache size tracks corpus
   size, not time or commit count.
5. **The winnowed span index is not the bottleneck** (3.6% of replay). Exact-unit
   candidate duplication was 77%; the tokenizer's O(n²) line numbering was 17%.
6. **A minimum-run-length threshold on `_inherit_local` is a trap.** Of 25,466
   surviving agent tokens, 858 sit in runs of one and 782 in runs of two. A threshold
   of 2 silently moves 858 tokens from `claude` into `human` — the false-clean
   direction. Over-attribution is the safe error here. See §4.

---

## 4. Decisions taken, and why

**Isolated agent runs are flagged, not reclassified.** `_inherit_local` inherits any
`SequenceMatcher` equal-run including a single token, so stray "the"/"of" from a
replaced paragraph carry an agent origin and persist through later revisions. The
obvious fix trades a tiresome audit for a false clean (§3.6). Attribution is unchanged;
the audit now reports how many agent tokens sit in isolated runs of ≤2, stating that
they are counted and not discounted. On the real corpus: 454 of 2,964.

**Option 3 (persist the replay fold) was measured and deferred.** Its case was "the
audit is unreachable," which was true at 15 minutes and is not true at 3. Measured
fold: 60,506 exact-index keys, 557,220 span digests, **6,243,005 anchor entries**,
8,418,408 retained source tokens, **2.1 GB RSS**, ~125 MB packed (71 MB of it anchor
triples). `SpanIndex` keeps each snapshot's complete norms and origins because
`matches()` walks outward from an anchor, so that history is what must be persisted.
Buys 3 min → ~20-30s for ~125 MB on a partition at 100% and real complexity in the
capture path. Genuinely instant would need the watcher resident at 2.1 GB.

**Property tests use stdlib `random`, not hypothesis** (which §8 names). There is no
`pyproject.toml` or `requirements.txt`, so installing it would leave an undeclared dev
dependency that breaks on a fresh venv. Revisit if a manifest lands.

---

## 5. Open items

**Needs the author:**

1. **The cache still misses on every invocation.** `ledger_tip` is in the cache key, so
   any edit invalidates 6.67 MB of good analysis. This is what Option 3 addresses.
2. **Disk is at 100%** (3.4 GB free after this session returned ~300 MB). The vault is
   on `fuseblk`/NTFS-3G, where `git status` costs 1.07s against 0.010s on ext4 —
   **~100×**. Moving off FUSE (kernel `ntfs3` keeps Windows access; ext4 does not)
   would let several workarounds here be deleted.
3. **The observer daemon is not installed.** `scripts/attribution/observer/` is written
   and unit-tested; it needs a native filesystem, a root system unit, and one
   by-hand verification that fanotify reports writes on the target mount.
4. **~216 commits remain `uncertain`** and cannot be recovered. Sessions started before
   the hook fix may still be writing unattributed edits — restart any long-running
   session in the vault.
5. **`attr status` shows 25 declined bash sweeps.** Each is a window where an agent's
   Bash edit was left to the audit presumption and may read as human. Worth reviewing
   whether the path-mention guard is too strict in practice.

**Known limitations to state in any integrity declaration:**

- Phase 3 descent tracking is **not implemented**; `descent` and `max_signal` are always
  null. The claim is token-origin only.
- `reattribute.py` rewrites ledger history, so the design's "append-only, tamper-evident"
  language is weaker than documented. Backups live under `refs/backup/reattribute/`.

---

## 6. Verification state

Nothing here rests on a claim that was not checked:

- Algorithmic fixes: replaying **250 real ledger events** with the pre-change modules
  and with the new ones produces an **identical sha256**, 177.3s vs 41.8s. A subagent
  independently confirmed identity at 250 and 500 events.
- Store format: the full **290-file / 879,892-token** real corpus survives
  `replace()` → `load()` with dataclass equality across offsets, lines, buckets,
  lexical flags, units, origins and candidates. A real cache loads in **8.5s**.
- Property tests: teeth verified by mutation — breaking the store's run reconstruction
  fails the rebuild-equals-cache-hit property on all four seeds and nothing else.
- A1: verified end-to-end on the live corpus, not only in unit tests.
