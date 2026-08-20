"""Palimpsest watcher daemon: capture human-side edits to covered paths.

Startup: init ledger, catch up drift, self-test inotify (unreliable on the
Windows mount) and fall back to polling. Loop: flush debounced events,
refresh heartbeat, GC stale claims.
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from attribution.claims import Claims
from attribution.config import Config
from attribution.ledger import Ledger
from attribution.runtime_lock import WatcherLock
from attribution.watcher_core import WatcherCore

TICK = 0.5
GC_EVERY = 300.0


class WatchRootManager:
    """Watch projects shallowly and allowed immediate children recursively."""

    def __init__(self, observer, handler, cfg: Config):
        self.observer = observer
        self.handler = handler
        self.cfg = cfg
        self.projects = (cfg.vault / "projects").resolve()
        self._child_watches: dict[Path, object] = {}

    def start(self) -> None:
        if not self.projects.is_dir():
            return
        self.observer.schedule(
            self.handler, str(self.projects), recursive=False
        )
        for path in sorted(self.projects.iterdir(), key=lambda item: item.name):
            self.on_top_level_created(path)

    def on_top_level_created(self, path: Path) -> None:
        resolved = path.resolve()
        if (
            resolved.parent != self.projects
            or not resolved.is_dir()
            or self.cfg.excludes_subtree(resolved)
            or resolved in self._child_watches
        ):
            return
        self._child_watches[resolved] = self.observer.schedule(
            self.handler, str(resolved), recursive=True
        )

    def on_top_level_removed(self, path: Path) -> None:
        watch = self._child_watches.pop(path.resolve(), None)
        if watch is not None:
            self.observer.unschedule(watch)


def sd_notify(msg: str) -> None:
    """Ping systemd (Type=notify + WatchdogSec); silently no-op outside systemd."""
    sock_path = os.environ.get("NOTIFY_SOCKET")
    if not sock_path:
        return
    if sock_path.startswith("@"):
        sock_path = "\0" + sock_path[1:]
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.connect(sock_path)
            s.send(msg.encode())
    except OSError:
        pass


class _Handler(FileSystemEventHandler):
    def __init__(self, cfg: Config, core: WatcherCore, lock: threading.Lock):
        self.cfg, self.core, self.lock = cfg, core, lock
        self.roots: WatchRootManager | None = None

    def _note(self, raw_path: str) -> None:
        path = Path(raw_path)
        if path.is_dir() or not self.cfg.in_scope(path):
            return
        with self.lock:
            self.core.on_change(self.cfg.rel(path), time.monotonic())

    def on_modified(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._note(event.src_path)

    def on_created(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            if self.roots is not None:
                self.roots.on_top_level_created(Path(event.src_path))
        else:
            self._note(event.src_path)

    def on_deleted(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            if self.roots is not None:
                self.roots.on_top_level_removed(Path(event.src_path))
        else:
            self._note(event.src_path)

    def on_moved(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            if self.roots is not None:
                self.roots.on_top_level_removed(Path(event.src_path))
                self.roots.on_top_level_created(Path(event.dest_path))
        else:
            self._note(event.src_path)
            self._note(event.dest_path)


def inotify_works(vault: Path, timeout: float = 2.0) -> bool:
    probe_dir = vault / ".attribution" / "selftest"
    probe_dir.mkdir(parents=True, exist_ok=True)
    seen = threading.Event()

    class Probe(FileSystemEventHandler):
        def on_any_event(self, event: FileSystemEvent) -> None:
            seen.set()

    obs = Observer()
    obs.schedule(Probe(), str(probe_dir))
    obs.start()
    try:
        (probe_dir / "probe").write_text("x")
        return seen.wait(timeout)
    finally:
        obs.stop()
        obs.join()


def _tick(core, capture_lock, heartbeat, now: float) -> list[str]:
    """Run one supervision tick: capture whatever is due, then record liveness.

    Never blocks on `capture_lock`.  Liveness must not be gated behind capture
    work -- a long catch-up holding the lock would otherwise stall the heartbeat
    and make `attr status` report a perfectly healthy watcher as dead.  Skipping
    a tick costs nothing, since `flush_due` re-checks `pending` on the next one.
    """
    captured: list[str] = []
    if capture_lock.acquire(blocking=False):
        try:
            captured = core.flush_due(now)
        finally:
            capture_lock.release()
    heartbeat.touch()
    return captured


def main() -> int:
    vault = Path(sys.argv[1]) if len(sys.argv) > 1 \
        else Path(__file__).resolve().parents[2]
    cfg = Config.load(vault)
    with WatcherLock(vault):
        ledger = Ledger(vault)
        ledger.init()
        if not ledger.has_baseline():
            raise RuntimeError("ledger has no unknown baseline")

        claims = Claims(vault)
        core = WatcherCore(cfg, ledger, claims)
        capture_lock = threading.Lock()

        if inotify_works(vault):
            observer = Observer()
            print("watcher: inotify mode", flush=True)
        else:
            observer = PollingObserver(timeout=2)
            print("watcher: polling mode (inotify self-test failed)", flush=True)
        handler = _Handler(cfg, core, capture_lock)
        roots = WatchRootManager(observer, handler, cfg)
        handler.roots = roots
        started = False
        try:
            roots.start()
            observer.start()
            started = True
            # Ready means *watching*, and nothing more.  Catch-up is recoverable
            # work that can happen after the fact, so holding readiness open for it
            # only widens the window in which a startup kill can land mid-`git add`
            # -- which is exactly how the ledger index.lock was orphaned.  See
            # docs/superpowers/handoffs/2026-08-19-watcher-crashloop-diagnosis.md.
            sd_notify("READY=1")

            def _catch_up() -> None:
                # Shares `capture_lock` with the flush loop so staging never runs
                # concurrently with a snapshot.  A failure here must not kill the
                # watcher: watching without a catch-up still captures new edits,
                # while exiting captures nothing at all.  `attr status` surfaces
                # whatever drift is left behind.
                try:
                    with capture_lock:
                        if ledger.catchup(cfg):
                            print("watcher: catch-up snapshot committed", flush=True)
                except Exception as exc:  # noqa: BLE001 - must not kill the watcher
                    print(f"watcher: catch-up failed: {exc}", flush=True)

            threading.Thread(target=_catch_up, name="catchup", daemon=True).start()

            heartbeat = vault / ".attribution" / "watcher.heartbeat"
            last_gc = 0.0
            while True:
                time.sleep(TICK)
                now = time.monotonic()
                for rel in _tick(core, capture_lock, heartbeat, now):
                    print(f"watcher: captured {rel}", flush=True)
                sd_notify("WATCHDOG=1")
                if now - last_gc > GC_EVERY:
                    claims.gc()
                    last_gc = now
        finally:
            if started:
                observer.stop()
                observer.join()
    return 0


if __name__ == "__main__":
    sys.exit(main())
