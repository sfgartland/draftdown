"""Deterministically replay the shadow attribution ledger."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from attribution.config import Config
from attribution.ledger import Ledger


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


@dataclass(frozen=True)
class _CommitMetadata:
    commit: str
    parents: tuple[str, ...]
    authored_at: str
    author: str
    message: bytes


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

    def _metadata(self, commit: str) -> _CommitMetadata:
        fields = self._git(
            "show",
            "-s",
            "--format=%H%x00%P%x00%aI%x00%an <%ae>%x00%B",
            commit,
        ).split(b"\0", 4)
        if len(fields) != 5:
            raise LedgerFormatError(f"{commit}: malformed commit metadata")
        sha, parents, authored_at, author, message = fields
        if sha.decode("ascii") != commit:
            raise LedgerFormatError(f"{commit}: metadata SHA mismatch")
        return _CommitMetadata(
            commit=commit,
            parents=tuple(parents.decode("ascii").split()),
            authored_at=authored_at.decode("ascii"),
            author=author.decode("utf-8"),
            message=message,
        )

    def _trailers(self, commit: str, message: bytes) -> tuple[str, str, str | None]:
        parsed = self._git("interpret-trailers", "--parse", input=message).decode(
            "utf-8"
        )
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
        return agent, capture, sessions[0] if sessions else None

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

    def _files(self, commit: str) -> tuple[tuple[FileSnapshot, ...], bool]:
        changed = self._git(
            "diff-tree",
            "--root",
            "--no-commit-id",
            "--name-status",
            "-r",
            "-M",
            "-z",
            commit,
        )
        files: list[FileSnapshot] = []
        fields = changed.split(b"\0")
        if fields.pop() != b"":
            raise LedgerFormatError(f"{commit}: malformed change status")
        index = 0
        while index < len(fields):
            status = fields[index].decode("ascii")
            index += 1
            if status.startswith("R") and index + 1 < len(fields):
                previous_path = fields[index].decode("utf-8")
                path = fields[index + 1].decode("utf-8")
                index += 2
                if not self._in_scope(path):
                    # The destination left the covered corpus.  Record the
                    # in-scope source as removed rather than dropping the
                    # entry, or it survives in the derived current state.
                    if self._in_scope(previous_path):
                        files.append(FileSnapshot(previous_path, None, None))
                    continue
                previous = previous_path if self._in_scope(previous_path) else None
                content = self._git("show", f"{commit}:{path}").decode("utf-8")
            elif status in {"A", "M", "T"} and index < len(fields):
                path = fields[index].decode("utf-8")
                index += 1
                if not self._in_scope(path):
                    continue
                previous = None
                content = self._git("show", f"{commit}:{path}").decode("utf-8")
            elif status == "D" and index < len(fields):
                path = fields[index].decode("utf-8")
                index += 1
                if not self._in_scope(path):
                    continue
                previous, content = None, None
            else:
                raise LedgerFormatError(
                    f"{commit}: unsupported change status {status!r}"
                )
            files.append(FileSnapshot(path, previous, content))
        return tuple(sorted(files, key=lambda snapshot: snapshot.path)), bool(changed)

    def events(self, *, tip: str) -> tuple[RevisionEvent, ...]:
        history = self._git("rev-list", "--reverse", "--parents", tip).decode("ascii")
        commits = tuple(
            self._metadata(line.split()[0]) for line in history.splitlines()
        )
        self._validate_history(commits)
        events: list[RevisionEvent] = []
        saw_baseline = False
        for metadata in commits:
            files, has_changes = self._files(metadata.commit)
            if (
                not metadata.parents
                and not has_changes
                and metadata.message.strip() == b"ledger init"
            ):
                continue
            agent, capture, session = self._trailers(metadata.commit, metadata.message)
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
                )
            )
        return tuple(events)
