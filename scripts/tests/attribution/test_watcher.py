import threading
from pathlib import Path

import pytest

from attribution import watcher
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.runtime_lock import WatcherActiveError, WatcherLock


class _CapturingObserver:
    def __init__(self):
        self.scheduled: list[tuple[Path, bool]] = []
        self.unscheduled: list[object] = []

    def schedule(self, handler, path: str, recursive: bool):
        record = (Path(path), recursive)
        self.scheduled.append(record)
        return record

    def unschedule(self, watch) -> None:
        self.unscheduled.append(watch)


def test_root_manager_schedules_projects_without_archive(tmp_vault):
    for name in ("Course A", "Course B", "_Archive"):
        (tmp_vault / "projects" / name).mkdir(parents=True)
    cfg = Config.load(tmp_vault)
    observer = _CapturingObserver()

    manager = watcher.WatchRootManager(observer, object(), cfg)
    manager.start()

    assert observer.scheduled == [
        (tmp_vault / "projects", False),
        (tmp_vault / "projects" / "Course A", True),
        (tmp_vault / "projects" / "Course B", True),
    ]


def test_root_manager_adds_and_removes_new_top_level_project(tmp_vault):
    projects = tmp_vault / "projects"
    projects.mkdir()
    cfg = Config.load(tmp_vault)
    observer = _CapturingObserver()
    manager = watcher.WatchRootManager(observer, object(), cfg)
    manager.start()
    new_project = projects / "Course C"
    new_project.mkdir()

    manager.on_top_level_created(new_project)
    manager.on_top_level_created(projects / "_Archive")
    manager.on_top_level_removed(new_project)

    assert (new_project, True) in observer.scheduled
    assert all(path.name != "_Archive" for path, _ in observer.scheduled)
    assert observer.unscheduled == [(new_project, True)]


def test_main_refuses_ledger_without_unknown_baseline(tmp_vault, monkeypatch):
    Ledger(tmp_vault).init()
    monkeypatch.setattr(watcher.sys, "argv", ["watcher.py", str(tmp_vault)])
    with pytest.raises(RuntimeError, match="unknown baseline"):
        watcher.main()


def test_main_refuses_second_process_while_lock_is_held(tmp_vault, monkeypatch):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    monkeypatch.setattr(watcher.sys, "argv", ["watcher.py", str(tmp_vault)])
    monkeypatch.setattr(
        watcher,
        "inotify_works",
        lambda vault: (_ for _ in ()).throw(AssertionError("lock was bypassed")),
    )
    with WatcherLock(tmp_vault):
        with pytest.raises(WatcherActiveError, match="watcher is active"):
            watcher.main()


class _StubCore:
    """Records flush calls so a test can tell a skipped tick from a served one."""

    def __init__(self):
        self.calls: list[float] = []

    def flush_due(self, now: float) -> list[str]:
        self.calls.append(now)
        return ["drafts/a.md"]


def test_a_tick_records_liveness_even_while_capture_work_holds_the_lock(tmp_path):
    """A busy catch-up must not make a healthy watcher look dead.

    The heartbeat is what `attr status` reads, so gating it behind `capture_lock`
    would turn a long catch-up into a false "watcher: not running" -- and, when
    WatchdogSec was still set, into systemd killing a watcher that was fine.
    """
    core, lock = _StubCore(), threading.Lock()
    heartbeat = tmp_path / "watcher.heartbeat"

    captured: list[list[str]] = []
    # Run the tick on its own thread so a regression to a blocking acquire fails
    # this test on the join timeout instead of hanging the suite forever.
    runner = threading.Thread(
        target=lambda: captured.append(watcher._tick(core, lock, heartbeat, now=1.0))
    )

    lock.acquire()  # stand in for a catch-up mid-stage
    try:
        runner.start()
        runner.join(timeout=5)
        assert not runner.is_alive(), "the tick blocked on the lock instead of skipping"
    finally:
        lock.release()
    runner.join(timeout=5)

    assert heartbeat.exists(), "liveness must be recorded even on a skipped tick"
    assert captured == [[]], "the tick must not block waiting for the lock"
    assert core.calls == [], "flush must be skipped, not queued"


def test_a_tick_captures_normally_when_the_lock_is_free(tmp_path):
    core, lock = _StubCore(), threading.Lock()
    heartbeat = tmp_path / "watcher.heartbeat"

    assert watcher._tick(core, lock, heartbeat, now=2.0) == ["drafts/a.md"]
    assert core.calls == [2.0]
    assert heartbeat.exists()
    assert not lock.locked(), "the tick must always release the lock it took"
