#!/usr/bin/python3
"""GNOME tray indicator for the Palimpsest attribution watcher.

Runs under the *system* interpreter, not the project venv: it needs PyGObject,
which Fedora packages for `/usr/bin/python3` only.  It therefore carries no
import dependency on the `attribution` package -- everything it needs it gets by
shelling out to `scripts/attr`, which self-locates its own venv.

The point of this thing is the lesson from 2026-08-19: the watcher was dead for
17 hours while `systemctl` cheerfully reported `active`.  So a green icon here
means *capture is actually happening*, not merely that a process exists.
"""
from __future__ import annotations

import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AppIndicator3", "0.1")
gi.require_version("Notify", "0.7")
from gi.repository import AppIndicator3, GLib, Gtk, Notify  # noqa: E402

UNIT = "palimpsest-watcher.service"
ATTR = Path(__file__).resolve().parent.parent / "attr"
# `attr status` runs git across the vault and costs ~1.3s on this NTFS mount, so
# polling it every tick burned CPU continuously for what is only a status light.
# The failure that actually matters -- the watcher dead while systemd still says
# `active` -- is detectable from the heartbeat in ~50ms, so that check runs every
# tick and the expensive drift check runs every fifth.
POLL_SECONDS = 60
FULL_PROBE_EVERY = 5
VAULT = Path(__file__).resolve().parents[2]
HEARTBEAT_STALE = 15.0  # the watcher touches it every 0.5s
# `attr status` shells out to git; bound it so a stalled vault mount degrades to
# an "unknown" icon instead of wedging the poll thread forever.
STATUS_TIMEOUT = 20

# Deliberately NOT `-symbolic` names: GNOME recolours symbolic icons to the panel
# foreground, which would repaint all three states the same shade.  These carry
# their own colour, and each state also has its own outline (circle / triangle /
# octagon) so the traffic light survives red-green colour blindness.
ICON_SOURCE = Path(__file__).resolve().parent / "tray-icons"
ICON_THEME_DIR = (
    Path.home() / ".local/share/icons/hicolor/scalable/apps"
)
ICONS = {
    "ok": "palimpsest-ok",
    "warn": "palimpsest-warn",
    "error": "palimpsest-error",
}
LABELS = {"ok": "capturing", "warn": "needs attention", "error": "not capturing"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def install_icons() -> None:
    """Publish the state icons into the user icon theme.

    Named lookup through the hicolor theme is the portable path -- passing bare
    file paths as icon names works in some tray implementations and not others.
    Copying is idempotent and cheap, so it just runs at every start.
    """
    ICON_THEME_DIR.mkdir(parents=True, exist_ok=True)
    for source in ICON_SOURCE.glob("*.svg"):
        target = ICON_THEME_DIR / source.name
        if not target.exists() or source.stat().st_mtime > target.stat().st_mtime:
            shutil.copy2(source, target)


def humanise_age(delta_seconds: float) -> str:
    minutes = delta_seconds / 60
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{int(minutes)} min ago"
    hours = minutes / 60
    if hours < 24:
        return f"{int(hours)}h ago"
    return f"{int(hours / 24)}d ago"


def format_tip(raw: str) -> str:
    """`3d731c342bc2 (2026-08-19T22:12:35+02:00)` -> `3d731c3 · 19 Aug 22:12 (14h ago)`."""
    commit, _, stamp = raw.partition(" (")
    short = commit.strip()[:7]
    stamp = stamp.rstrip(")").strip()
    if not stamp:
        return short or "?"
    try:
        when = datetime.fromisoformat(stamp)
    except ValueError:
        return f"{short} · {stamp}"
    now = datetime.now(tz=when.tzinfo)
    age = humanise_age((now - when).total_seconds())
    # Fixed English abbreviations rather than %b: every other string in this menu
    # is English, and a locale-abbreviated month renders as "aug." here, which
    # reads like a typo next to them.
    month = MONTHS[when.month - 1]
    return f"{short} · {when.day} {month} {when:%H:%M} ({age})"


def _run(argv: list[str], timeout: int = 10) -> tuple[int, str]:
    try:
        done = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return 1, f"{type(exc).__name__}: {exc}"
    # rstrip, not strip: `attr recent` right-aligns its first column, and a
    # leading strip would knock that row out of alignment with the others.
    return done.returncode, (done.stdout or done.returncode and done.stderr or "").rstrip()


def quick_probe() -> tuple[str, list[str]] | None:
    """Cheap liveness check, no git.

    Returns a state only when something is visibly wrong; `None` means "nothing
    broken that this can see", which is not the same as healthy -- only the full
    probe detects drift. On `None` the display is deliberately left untouched.
    """
    active = _run(["systemctl", "--user", "is-active", UNIT])[1]
    if active != "active":
        return "error", [f"service: {active or 'unknown'}", "capture is stopped"]
    try:
        beat = (VAULT / ".attribution" / "watcher.heartbeat").stat().st_mtime
    except OSError:
        return "error", ["service: active", "no heartbeat - not capturing"]
    age = time.time() - beat
    if age > HEARTBEAT_STALE:
        return "error", ["service: active", f"heartbeat stale ({int(age)}s)"]
    return None


def probe() -> tuple[str, list[str]]:
    """Return (state, detail lines).  Never raises -- the poll loop depends on it."""
    active = _run(["systemctl", "--user", "is-active", UNIT])[1]
    if active != "active":
        return "error", [f"service: {active or 'unknown'}", "capture is stopped"]

    rc, out = _run([str(ATTR), "status"], timeout=STATUS_TIMEOUT)
    if rc != 0:
        return "warn", ["service: active", f"attr status failed: {out.splitlines()[0] if out else rc}"]

    fields: dict[str, str] = {}
    for line in out.splitlines():
        key, _, value = line.partition(":")
        if value:
            fields[key.strip()] = value.strip()

    detail = [
        "service: active",
        f"watcher: {fields.get('watcher', '?')}",
        f"uncaptured drift: {fields.get('uncaptured drift', '?')}",
        f"pending claims: {fields.get('pending claims', '?')}",
        f"hook failures: {fields.get('hook failures', '?')}",
        f"last capture: {format_tip(fields.get('ledger tip', ''))}",
    ]

    state = "ok"
    if fields.get("watcher") != "running":
        state = "error"
    elif fields.get("uncaptured drift") not in ("0", None):
        state = "warn"
    elif fields.get("hook failures", "none") != "none":
        state = "warn"
    return state, detail


RECENT_LIMIT = 5


def recent_edits(limit: int = RECENT_LIMIT) -> list[str]:
    """Lines from `attr recent`, used verbatim.

    The CLI already renders the compact `age / author / +words -words / file`
    layout, so the tray reuses its output rather than re-implementing the
    formatting and letting the two drift apart.
    """
    rc, out = _run([str(ATTR), "recent", "--limit", str(limit)], timeout=STATUS_TIMEOUT)
    if rc != 0 or not out:
        return []
    return out.splitlines()[:limit]


class Notifier:
    """Desktop notifications on state *changes* only.

    The failure this exists for is a silent one -- the watcher died and the panel
    icon would have gone red at 01:58 with nobody looking.  So it fires on
    transitions, never on every poll: a notification per minute would train you
    to dismiss the one that matters.
    """

    TITLES = {
        "error": "Palimpsest: capture stopped",
        "warn": "Palimpsest: needs attention",
        "ok": "Palimpsest: capturing again",
    }

    def __init__(self) -> None:
        Notify.init("Palimpsest attribution")
        self.previous: str | None = None

    def update(self, state: str, detail: list[str]) -> None:
        if state == self.previous:
            return
        first_look = self.previous is None
        self.previous = state
        # A healthy first poll is not news; a broken one is.
        if state == "ok" and first_look:
            return

        note = Notify.Notification.new(
            self.TITLES[state], "\n".join(detail[:4]), ICONS[state]
        )
        if state == "error":
            # Critical notifications persist until dismissed, which is the point:
            # a stopped watcher should not scroll away unseen.
            note.set_urgency(Notify.Urgency.CRITICAL)
        try:
            note.show()
        except Exception as exc:  # noqa: BLE001 - a tray must survive a dead daemon
            print(f"tray: notification failed: {exc}", flush=True)


class Tray:
    def __init__(self) -> None:
        install_icons()
        self.notifier = Notifier()
        self.indicator = AppIndicator3.Indicator.new_with_path(
            "palimpsest-watcher", ICONS["warn"],
            AppIndicator3.IndicatorCategory.SYSTEM_SERVICES,
            str(ICON_THEME_DIR),
        )
        self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self.indicator.set_title("Palimpsest attribution")

        self.menu = Gtk.Menu()
        self.header = Gtk.MenuItem(label="checking…")
        self.header.set_sensitive(False)
        self.menu.append(self.header)
        self.menu.append(Gtk.SeparatorMenuItem())

        # Fixed pool of detail rows, hidden when a probe returns fewer lines --
        # rebuilding the menu on every poll makes it close under the pointer.
        self.rows = []
        for _ in range(6):
            row = Gtk.MenuItem(label="")
            row.set_sensitive(False)
            self.menu.append(row)
            self.rows.append(row)
        self.menu.append(Gtk.SeparatorMenuItem())

        feed_header = Gtk.MenuItem(label="Recent edits")
        feed_header.set_sensitive(False)
        self.menu.append(feed_header)
        # Monospace, so the age / author / size columns line up into something
        # scannable rather than a ragged proportional-font list.
        self.feed = []
        for _ in range(RECENT_LIMIT):
            item = Gtk.MenuItem()
            label = Gtk.Label(xalign=0.0)
            item.add(label)
            item.set_sensitive(False)
            self.menu.append(item)
            self.feed.append((item, label))
        self.menu.append(Gtk.SeparatorMenuItem())

        for label, handler in (
            ("Refresh now", lambda _w: self.refresh()),
            ("Capture now (attr snap)", self.on_snap),
            ("Restart watcher", self.on_restart),
            ("Quit", lambda _w: Gtk.main_quit()),
        ):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", handler)
            self.menu.append(item)

        self.menu.show_all()
        self.indicator.set_menu(self.menu)

        self.ticks = 0
        self.refresh()
        GLib.timeout_add_seconds(POLL_SECONDS, self._on_timer)

    def _on_timer(self) -> bool:
        self.ticks += 1
        self.refresh(full=self.ticks % FULL_PROBE_EVERY == 0)
        return True  # keep the timer alive

    def refresh(self, full: bool = True) -> None:
        # Probing runs git, so keep it off the GTK main loop or the whole shell
        # menu stalls for the duration.
        threading.Thread(target=self._probe_worker, args=(full,), daemon=True).start()

    def _probe_worker(self, full: bool) -> None:
        if full:
            state, detail = probe()
            GLib.idle_add(self._apply, state, detail, recent_edits())
            return
        problem = quick_probe()
        if problem is not None:
            # `None` for edits leaves the feed alone: it is still accurate, and
            # blanking it would make a service blip look like lost history.
            GLib.idle_add(self._apply, problem[0], problem[1], None)

    def _apply(self, state: str, detail: list[str], edits: list[str] | None) -> bool:
        self.notifier.update(state, detail)
        self.indicator.set_icon_full(ICONS[state], LABELS[state])
        self.header.set_label(f"Palimpsest — {LABELS[state]}")
        for row, text in zip(self.rows, detail + [""] * len(self.rows)):
            row.set_label(text)
            row.set_visible(bool(text))

        if edits is None:
            return False
        for (item, label), text in zip(self.feed, edits + [""] * len(self.feed)):
            label.set_markup(f"<tt>{GLib.markup_escape_text(text)}</tt>")
            item.set_visible(bool(text))
        return False  # one-shot idle callback

    def on_restart(self, _widget) -> None:
        _run(["systemctl", "--user", "restart", UNIT], timeout=30)
        self.refresh()

    def on_snap(self, _widget) -> None:
        _run([str(ATTR), "snap"], timeout=60)
        self.refresh()


def main() -> int:
    Tray()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
