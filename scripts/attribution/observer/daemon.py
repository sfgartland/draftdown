#!/usr/bin/python3
"""fanotify collector: append who-wrote-what to the spool. Runs as root.

Deliberately the dumbest component in the system. It resolves a path and a pid,
reads /proc, and appends a line. It makes no attribution decision, so a bug here
can fail to record something -- which downgrades an event to `hook` or
`presumed`, visibly -- but cannot mislabel anyone's writing.

Requires CAP_SYS_ADMIN: inotify cannot report a pid, and every interface that
can is privileged.
"""
from __future__ import annotations

import ctypes
import os
import struct
import sys
import time
from ctypes.util import find_library
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from attribution.config import Config  # noqa: E402
from attribution.observer.spool import (  # noqa: E402
    Observation,
    Spool,
    read_ancestry,
)

# <linux/fanotify.h>
FAN_CLOEXEC = 0x00000001
FAN_CLASS_NOTIF = 0x00000000
FAN_CLOSE_WRITE = 0x00000008
FAN_MARK_ADD = 0x00000001
FAN_MARK_MOUNT = 0x00000010
AT_FDCWD = -100

# struct fanotify_event_metadata: event_len, vers, reserved, metadata_len,
# mask (8-aligned), fd, pid
_META = struct.Struct("=IBBHQii")
METADATA_LEN = _META.size  # 24
FANOTIFY_METADATA_VERSION = 3

PRUNE_EVERY = 600.0


@dataclass(frozen=True)
class RawEvent:
    mask: int
    fd: int
    pid: int


def parse_events(buf: bytes) -> tuple[list[RawEvent], int]:
    """Split a fanotify read() buffer into events. Pure, so it is testable.

    Returns (events, skipped). A record with an implausible length or an
    unexpected version is skipped rather than trusted: misparsing the stream
    would attribute writes to the wrong pid, which is worse than losing them.
    """
    events: list[RawEvent] = []
    skipped = 0
    offset = 0
    while offset + METADATA_LEN <= len(buf):
        event_len, vers, _res, meta_len, mask, fd, pid = _META.unpack_from(buf, offset)
        if event_len < METADATA_LEN or offset + event_len > len(buf):
            skipped += 1
            break
        if vers != FANOTIFY_METADATA_VERSION or meta_len != METADATA_LEN:
            skipped += 1
            offset += event_len
            continue
        events.append(RawEvent(mask, fd, pid))
        offset += event_len
    return events, skipped


class Collector:
    def __init__(self, vault: Path):
        self.vault = vault.resolve()
        self.cfg = Config.load(self.vault)
        self.spool = Spool(self.vault)
        self.libc = ctypes.CDLL(find_library("c") or "libc.so.6", use_errno=True)
        self.fan_fd = -1

    def start(self) -> None:
        fd = self.libc.fanotify_init(
            FAN_CLOEXEC | FAN_CLASS_NOTIF, os.O_RDONLY | os.O_CLOEXEC
        )
        if fd < 0:
            err = ctypes.get_errno()
            raise OSError(err, f"fanotify_init: {os.strerror(err)} (need CAP_SYS_ADMIN)")
        self.fan_fd = fd
        # Marking the mount, not the directory: fanotify directory marks are not
        # recursive, and the corpus is a tree. Out-of-tree events are filtered by
        # scope below, which also drops our own spool writes.
        if self.libc.fanotify_mark(
            fd, FAN_MARK_ADD | FAN_MARK_MOUNT, ctypes.c_uint64(FAN_CLOSE_WRITE),
            AT_FDCWD, str(self.vault).encode(),
        ) < 0:
            err = ctypes.get_errno()
            raise OSError(err, f"fanotify_mark: {os.strerror(err)}")
        print(f"observer: watching {self.vault}", flush=True)

    def _record(self, event: RawEvent) -> None:
        try:
            path = Path(os.readlink(f"/proc/self/fd/{event.fd}"))
        except OSError:
            return
        finally:
            os.close(event.fd)
        if not self.cfg.in_scope(path):
            return
        comm, ancestry = read_ancestry(event.pid)
        self.spool.append(Observation(
            path=self.cfg.rel(path), pid=event.pid, comm=comm,
            ancestry=ancestry, at=time.time(),
        ))

    def run(self) -> int:
        self.start()
        last_prune = time.monotonic()
        max_age = float(self.cfg.observer.get("spool_max_age_seconds", 86400))
        while True:
            try:
                buf = os.read(self.fan_fd, 64 * 1024)
            except InterruptedError:
                continue
            except OSError as exc:
                print(f"observer: read failed: {exc}", flush=True)
                return 1
            events, skipped = parse_events(buf)
            if skipped:
                print(f"observer: skipped {skipped} malformed record(s)", flush=True)
            for event in events:
                try:
                    self._record(event)
                except Exception as exc:  # noqa: BLE001 - must never stop collecting
                    print(f"observer: record failed: {exc}", flush=True)
            if time.monotonic() - last_prune > PRUNE_EVERY:
                self.spool.prune(max_age)
                last_prune = time.monotonic()


def main() -> int:
    vault = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    return Collector(vault).run()


if __name__ == "__main__":
    raise SystemExit(main())
