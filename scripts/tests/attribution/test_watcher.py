from pathlib import Path

import pytest

from attribution import watcher


class _StopWatcher(Exception):
    pass


class _CapturingObserver:
    scheduled: list[tuple[Path, bool]] = []

    def schedule(self, handler, path: str, recursive: bool) -> None:
        self.scheduled.append((Path(path), recursive))

    def start(self) -> None:
        raise _StopWatcher


class _Ledger:
    def __init__(self, vault: Path):
        pass

    def init(self) -> None:
        pass

    def catchup(self, cfg) -> None:
        return None


def test_main_schedules_only_expanded_covered_roots(tmp_path, monkeypatch):
    """Avoid recursively registering the vault's unrelated directory tree."""
    vault = tmp_path
    (vault / ".attribution").mkdir()
    (vault / ".attribution" / "config.toml").write_text('''\
[scope]
paths = [
  "covered/**/*.md",
  "covered/nested/**/*.md",
  "wild/*/drafts/**/*.md",
]
[agents]
human = "Human <human@example.test>"
claude = "Claude <claude@example.test>"
codex = "Codex <codex@example.test>"
''')
    for directory in (
        vault / "covered" / "nested",
        vault / "wild" / "one" / "drafts",
        vault / "wild" / "two" / "drafts",
        vault / "unrelated" / "large-tree",
    ):
        directory.mkdir(parents=True)

    _CapturingObserver.scheduled = []
    monkeypatch.setattr(watcher, "Observer", _CapturingObserver)
    monkeypatch.setattr(watcher, "Ledger", _Ledger)
    monkeypatch.setattr(watcher, "inotify_works", lambda vault: True)
    monkeypatch.setattr(watcher.sys, "argv", ["watcher.py", str(vault)])

    with pytest.raises(_StopWatcher):
        watcher.main()

    assert _CapturingObserver.scheduled == [
        (vault / "covered", True),
        (vault / "wild" / "one" / "drafts", True),
        (vault / "wild" / "two" / "drafts", True),
    ]
