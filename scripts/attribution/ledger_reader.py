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

    def _metadata(self, commit: str) -> tuple[str | None, str, bytes]:
        fields = self._git(
            "show",
            "-s",
            "--format=%H%x00%P%x00%aI%x00%an <%ae>%x00%B",
            commit,
        ).split(b"\0", 4)
        if len(fields) != 5:
            raise LedgerFormatError(f"{commit}: malformed commit metadata")
        sha, parents, authored_at, _author, message = fields
        if sha.decode("ascii") != commit:
            raise LedgerFormatError(f"{commit}: metadata SHA mismatch")
        parent_list = parents.decode("ascii").split()
        return (parent_list[0] if parent_list else None), authored_at.decode("ascii"), message

    def _trailers(self, commit: str, message: bytes) -> tuple[str, str, str | None]:
        parsed = self._git("interpret-trailers", "--parse", input=message).decode("utf-8")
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
                raise LedgerFormatError(f"{commit}: unsupported change status {status!r}")
            files.append(FileSnapshot(path, previous, content))
        return tuple(sorted(files, key=lambda snapshot: snapshot.path)), bool(changed)

    def events(self, *, tip: str) -> tuple[RevisionEvent, ...]:
        history = self._git("rev-list", "--reverse", "--parents", tip).decode("ascii")
        events: list[RevisionEvent] = []
        for line in history.splitlines():
            commit = line.split()[0]
            parent, authored_at, message = self._metadata(commit)
            files, has_changes = self._files(commit)
            if not parent and not has_changes and message.strip() == b"ledger init":
                continue
            agent, capture, session = self._trailers(commit, message)
            events.append(
                RevisionEvent(commit, parent, authored_at, agent, capture, session, files)
            )
        return tuple(events)
