"""Deterministically replay the shadow attribution ledger."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from attribution.config import Config
from attribution.ledger import Ledger


# Ordered strongest to weakest; `attr audit --strict` accepts only the first.
EVIDENCE_LEVELS = ("observed", "hook", "presumed")


class LedgerFormatError(ValueError):
    """Raised when a ledger commit cannot provide attribution metadata."""


@dataclass(frozen=True)
class FileSnapshot:
    path: str
    previous_path: str | None
    content: str | None


@dataclass(frozen=True)
class RevisionEvent:
    commit: str
    parent: str | None
    authored_at: str
    agent: str
    capture: str
    session: str | None
    files: tuple[FileSnapshot, ...]
    evidence: str = "presumed"


@dataclass(frozen=True)
class _CommitMetadata:
    commit: str
    parents: tuple[str, ...]
    authored_at: str
    author: str
    trailers: bytes
    message: bytes


@dataclass(frozen=True)
class _ScopedChange:
    """One in-scope path movement, after scope filtering but before blob reads."""

    path: str
    previous_path: str | None
    has_content: bool


# `%(trailers:only,unfold)` is git's own trailer parser -- the same one
# `interpret-trailers --parse` drives -- so batching costs no fidelity.  The
# message stays last so that nothing after it can be mis-split.
_RECORD = b"\x01"
_LOG_FORMAT = (
    "%x01%H%x00%P%x00%aI%x00%an <%ae>%x00%(trailers:only,unfold)%x00%B"
)


class LedgerReader:
    def __init__(self, ledger: Ledger):
        self.ledger = ledger
        self.cfg = Config.load(ledger.vault)

    def _git(self, *args: str, input: bytes | None = None) -> bytes:
        env = {**os.environ, "LC_ALL": "C"}
        return subprocess.run(
            ["git", f"--git-dir={self.ledger.git_dir}", *args],
            input=input,
            capture_output=True,
            check=True,
            env=env,
        ).stdout

    def _metadata(self, tip: str, order: tuple[str, ...]) -> tuple[_CommitMetadata, ...]:
        """Read metadata and trailers for the whole history in one invocation.

        Per-commit `git show`/`interpret-trailers` calls made every report cost
        three subprocesses per commit, so a session-start command grew without
        bound as the ledger did.  Nothing about the validation changes here.
        """
        records = [
            record
            for record in self._git("log", "--reverse", f"--format={_LOG_FORMAT}", tip)
            .split(_RECORD)
            if record
        ]
        if len(records) != len(order):
            raise LedgerFormatError(f"{tip}: malformed commit metadata")
        commits: list[_CommitMetadata] = []
        for commit, record in zip(order, records, strict=True):
            fields = record.split(b"\0", 5)
            if len(fields) != 6:
                raise LedgerFormatError(f"{commit}: malformed commit metadata")
            sha, parents, authored_at, author, trailers, message = fields
            if sha.decode("ascii") != commit:
                raise LedgerFormatError(f"{commit}: metadata SHA mismatch")
            commits.append(
                _CommitMetadata(
                    commit=commit,
                    parents=tuple(parents.decode("ascii").split()),
                    authored_at=authored_at.decode("ascii"),
                    author=author.decode("utf-8"),
                    trailers=trailers,
                    message=message,
                )
            )
        return tuple(commits)

    def _trailers(self, commit: str, block: bytes
                  ) -> tuple[str, str, str | None, str]:
        parsed = block.decode("utf-8")
        trailers: dict[str, list[str]] = {}
        for line in parsed.splitlines():
            key, separator, value = line.partition(":")
            if not separator:
                raise LedgerFormatError(f"{commit}: malformed trailer")
            trailers.setdefault(key, []).append(value.strip())

        def required(key: str) -> str:
            values = trailers.get(key, [])
            if len(values) != 1 or not values[0]:
                raise LedgerFormatError(f"{commit}: missing or invalid {key}")
            return values[0]

        agent = required("Attribution-Agent")
        capture = required("Attribution-Capture")
        if agent not in self.cfg.agents:
            raise LedgerFormatError(f"{commit}: unknown Attribution-Agent {agent!r}")
        sessions = trailers.get("Attribution-Session", [])
        if len(sessions) > 1 or (sessions and not sessions[0]):
            raise LedgerFormatError(f"{commit}: invalid Attribution-Session")
        if capture == "baseline" and agent != "unknown":
            raise LedgerFormatError(f"{commit}: baseline must be unknown")
        # Absent means `presumed`: every commit written before evidence levels
        # existed was, by definition, a presumption.
        evidence_values = trailers.get("Attribution-Evidence", [])
        evidence = evidence_values[0] if evidence_values else "presumed"
        if evidence not in EVIDENCE_LEVELS:
            raise LedgerFormatError(
                f"{commit}: unknown Attribution-Evidence {evidence!r}"
            )
        return agent, capture, sessions[0] if sessions else None, evidence

    def _validate_history(self, commits: tuple[_CommitMetadata, ...]) -> None:
        for metadata in commits:
            if len(metadata.parents) > 1:
                raise LedgerFormatError(
                    f"{metadata.commit}: merge commits are unsupported"
                )

        previous: str | None = None
        for metadata in commits:
            if previous is None:
                if metadata.parents:
                    raise LedgerFormatError(
                        f"{metadata.commit}: history must begin at a root commit"
                    )
            elif metadata.parents != (previous,):
                reason = (
                    "disconnected root"
                    if not metadata.parents
                    else "non-linear ancestry"
                )
                raise LedgerFormatError(f"{metadata.commit}: {reason}")
            previous = metadata.commit

    def _in_scope(self, path: str) -> bool:
        return self.cfg.in_scope(Path(self.cfg.vault, path))

    def _changes(self, order: tuple[str, ...]) -> dict[str, tuple[_ScopedChange, ...]]:
        """Read every commit's name-status in one `diff-tree --stdin` pass.

        Commits with no changes at all are absent from git's output, which is
        exactly the distinction the `ledger init` skip needs.
        """
        if not order:
            return {}
        raw = self._git(
            "diff-tree",
            "--stdin",
            "--root",
            "--name-status",
            "-r",
            "-M",
            "-z",
            input="\n".join(order).encode("ascii") + b"\n",
        )
        fields = raw.split(b"\0")
        if fields.pop() != b"":
            raise LedgerFormatError("malformed change status")
        headers = {commit.encode("ascii"): commit for commit in order}
        changes: dict[str, list[_ScopedChange]] = {}
        commit: str | None = None
        index = 0
        while index < len(fields):
            if fields[index] in headers:
                commit = headers[fields[index]]
                changes.setdefault(commit, [])
                index += 1
                continue
            if commit is None:
                raise LedgerFormatError("change status precedes any commit")
            status = fields[index].decode("ascii")
            if status.startswith("R"):
                wanted = 2
            elif status in {"A", "M", "T", "D"}:
                wanted = 1
            else:
                raise LedgerFormatError(
                    f"{commit}: unsupported change status {status!r}"
                )
            if index + wanted >= len(fields):
                raise LedgerFormatError(f"{commit}: malformed change status")
            paths = [
                field.decode("utf-8")
                for field in fields[index + 1 : index + 1 + wanted]
            ]
            index += wanted + 1
            scoped = self._scope_change(status, paths)
            if scoped is not None:
                changes[commit].append(scoped)
        return {commit: tuple(items) for commit, items in changes.items()}

    def _scope_change(self, status: str, paths: list[str]) -> _ScopedChange | None:
        if status.startswith("R"):
            previous_path, path = paths
            if not self._in_scope(path):
                # The destination left the covered corpus.  Record the in-scope
                # source as removed rather than dropping the entry, or it
                # survives in the derived current state.
                if self._in_scope(previous_path):
                    return _ScopedChange(previous_path, None, False)
                return None
            previous = previous_path if self._in_scope(previous_path) else None
            return _ScopedChange(path, previous, True)
        (path,) = paths
        if not self._in_scope(path):
            return None
        return _ScopedChange(path, None, status != "D")

    def _contents(self, wanted: tuple[tuple[str, str], ...]) -> dict[tuple[str, str], str]:
        """Read every needed blob in one `cat-file --batch` pass."""
        keys = tuple(dict.fromkeys(wanted))
        if not keys:
            return {}
        raw = self._git(
            "cat-file",
            "--batch",
            "-z",
            input=b"".join(f"{commit}:{path}\0".encode("utf-8") for commit, path in keys),
        )
        blobs: dict[tuple[str, str], str] = {}
        offset = 0
        for commit, path in keys:
            boundary = raw.find(b"\n", offset)
            header = raw[offset:boundary].decode("utf-8") if boundary >= 0 else ""
            parts = header.rsplit(" ", 2)
            if len(parts) != 3 or parts[1] != "blob":
                raise LedgerFormatError(f"{commit}: cannot read {path}")
            start = boundary + 1
            end = start + int(parts[2])
            blobs[(commit, path)] = raw[start:end].decode("utf-8")
            offset = end + 1
        return blobs

    def _files(
        self,
        commit: str,
        changes: tuple[_ScopedChange, ...],
        contents: dict[tuple[str, str], str],
    ) -> tuple[FileSnapshot, ...]:
        return tuple(
            sorted(
                (
                    FileSnapshot(
                        change.path,
                        change.previous_path,
                        contents[(commit, change.path)] if change.has_content else None,
                    )
                    for change in changes
                ),
                key=lambda snapshot: snapshot.path,
            )
        )

    def events(self, *, tip: str) -> tuple[RevisionEvent, ...]:
        order = tuple(self._git("rev-list", "--reverse", tip).decode("ascii").split())
        commits = self._metadata(tip, order)
        self._validate_history(commits)
        changes = self._changes(order)
        contents = self._contents(
            tuple(
                (commit, change.path)
                for commit, items in changes.items()
                for change in items
                if change.has_content
            )
        )
        events: list[RevisionEvent] = []
        saw_baseline = False
        for metadata in commits:
            has_changes = metadata.commit in changes
            if (
                not metadata.parents
                and not has_changes
                and metadata.message.strip() == b"ledger init"
            ):
                continue
            files = self._files(
                metadata.commit, changes.get(metadata.commit, ()), contents
            )
            agent, capture, session, evidence = self._trailers(
                metadata.commit, metadata.trailers
            )
            if not saw_baseline:
                if agent != "unknown" or capture != "baseline":
                    reason = (
                        "first content event must be unknown baseline"
                        if has_changes
                        else "first ledger event must be unknown baseline"
                    )
                    raise LedgerFormatError(f"{metadata.commit}: {reason}")
                saw_baseline = True
            elif capture == "baseline":
                raise LedgerFormatError(f"{metadata.commit}: baseline must be first")
            elif agent == "unknown":
                raise LedgerFormatError(
                    f"{metadata.commit}: unknown agent is reserved for baseline"
                )
            if metadata.author != self.cfg.agents[agent]:
                raise LedgerFormatError(
                    f"{metadata.commit}: author does not match Attribution-Agent {agent!r}"
                )
            events.append(
                RevisionEvent(
                    metadata.commit,
                    metadata.parents[0] if metadata.parents else None,
                    metadata.authored_at,
                    agent,
                    capture,
                    session,
                    files,
                    evidence=evidence,
                )
            )
        return tuple(events)
