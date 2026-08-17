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
from attribution.watcher_core import WatcherCore

TICK = 0.5
GC_EVERY = 300.0


def _covered_roots(cfg: Config) -> list[Path]:
    """Return existing scope roots, expanding directory globs before ``**``."""
    candidates: list[Path] = []
    for scope in cfg.scope:
        if "**" in scope:
            prefix = scope.split("**", 1)[0].rstrip("/") or "."
        else:
            prefix = str(Path(scope).parent)
        candidates.extend(path.resolve() for path in cfg.vault.glob(prefix)
                          if path.is_dir())

    roots: list[Path] = []
    for path in sorted(set(candidates), key=lambda p: (len(p.parts), str(p))):
        if not any(path.is_relative_to(root) for root in roots):
            roots.append(path)
    return roots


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

    def _note(self, raw_path: str) -> None:
        path = Path(raw_path)
        if path.is_dir() or not self.cfg.in_scope(path):
            return
        with self.lock:
            self.core.on_change(self.cfg.rel(path), time.monotonic())

    def on_modified(self, event: FileSystemEvent) -> None:
        self._note(event.src_path)

    def on_created(self, event: FileSystemEvent) -> None:
        self._note(event.src_path)

    def on_deleted(self, event: FileSystemEvent) -> None:
        self._note(event.src_path)

    def on_moved(self, event: FileSystemEvent) -> None:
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


def main() -> int:
    vault = Path(sys.argv[1]) if len(sys.argv) > 1 \
        else Path(__file__).resolve().parents[2]
    cfg = Config.load(vault)
    ledger = Ledger(vault)
    ledger.init()
    if ledger.catchup(cfg):
        print("watcher: catch-up snapshot committed", flush=True)

    claims = Claims(vault)
    core = WatcherCore(cfg, ledger, claims)
    lock = threading.Lock()

    if inotify_works(vault):
        observer = Observer()
        print("watcher: inotify mode", flush=True)
    else:
        observer = PollingObserver(timeout=2)
        print("watcher: polling mode (inotify self-test failed)", flush=True)
    handler = _Handler(cfg, core, lock)
    for root in _covered_roots(cfg):
        observer.schedule(handler, str(root), recursive=True)
    observer.start()
    sd_notify("READY=1")

    heartbeat = vault / ".attribution" / "watcher.heartbeat"
    last_gc = 0.0
    try:
        while True:
            time.sleep(TICK)
            now = time.monotonic()
            with lock:
                for rel in core.flush_due(now):
                    print(f"watcher: captured {rel}", flush=True)
            heartbeat.touch()
            sd_notify("WATCHDOG=1")
            if now - last_gc > GC_EVERY:
                claims.gc()
                last_gc = now
    finally:
        observer.stop()
        observer.join()
    return 0


if __name__ == "__main__":
    sys.exit(main())
