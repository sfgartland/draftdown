"""Palimpsest configuration: scope allowlist, agent identities, thresholds."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

# Agent keys that do not denote an agent having written something.
#   unknown   -- pre-baseline history, reserved for the baseline commit
#   human     -- the author
#   uncertain -- the capture layer was broken over this range, so authorship was
#                never established.  Distinct from `unknown` on purpose: the
#                reader reserves that one for the baseline, and distinct from
#                `human` because recording an unverified edit as the author's own
#                writing is exactly the false claim this project exists to avoid.
RESERVED_AGENT_STATES = frozenset(("human", "unknown", "uncertain"))

# Which observed process counts as which writer.  Patterns are substring
# matches against /proc comm, kept in config so adding an editor or an agent
# never needs a code change.
DEFAULT_OBSERVER = {
    "agents": {"claude": "claude", "codex": "codex"},
    "editors": ["hx", "helix", "nvim", "vim", "gnome-text-editor", "gedit"],
    "spool_max_age_seconds": 86400,
    "window_seconds": 10.0,
}

DEFAULT_THRESHOLDS = {"surv": 0.20, "edit": 0.50, "vocab": 0.50}
DEFAULT_MATCHING = {"copy_min_tokens": 12, "root_min_tokens": 4}


def _glob_to_re(pat: str) -> re.Pattern[str]:
    # Translate a scope glob: '**/' spans directories, '*'/'?' stay within one.
    out, i = [], 0
    while i < len(pat):
        c = pat[i]
        if c == "*":
            if pat.startswith("**/", i):
                out.append("(?:.*/)?")
                i += 3
            elif pat.startswith("**", i):
                out.append(".*")
                i += 2
            else:
                out.append("[^/]*")
                i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(c))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def _merged_observer(raw: dict) -> dict:
    """Merge user observer config over defaults, one level deep for `agents`."""
    merged = {**DEFAULT_OBSERVER, **raw}
    merged["agents"] = {**DEFAULT_OBSERVER["agents"], **raw.get("agents", {})}
    return merged


@dataclass(frozen=True)
class Config:
    vault: Path
    scope: tuple[str, ...]
    exclude: tuple[str, ...]
    include_ignored: bool
    agents: dict[str, str]
    thresholds: dict[str, float]
    matching: dict[str, int]
    observer: dict = field(default_factory=lambda: dict(DEFAULT_OBSERVER))

    @classmethod
    def load(cls, vault: Path) -> "Config":
        data = tomllib.loads(
            (vault / ".attribution" / "config.toml").read_text(encoding="utf-8")
        )
        scope_data = data["scope"]
        return cls(
            vault=vault,
            scope=tuple(scope_data["paths"]),
            exclude=tuple(scope_data.get("exclude", ())),
            include_ignored=bool(scope_data.get("include_ignored", False)),
            agents=dict(data["agents"]),
            thresholds={**DEFAULT_THRESHOLDS, **data.get("thresholds", {})},
            matching={**DEFAULT_MATCHING, **data.get("matching", {})},
            observer=_merged_observer(data.get("observer", {})),
        )

    def rel(self, path: Path) -> str:
        return str(PurePosixPath(path.resolve().relative_to(self.vault.resolve())))

    def in_scope(self, path: Path) -> bool:
        try:
            rel = self.rel(path)
        except ValueError:
            return False
        included = any(_glob_to_re(p).match(rel) for p in self.scope)
        excluded = any(_glob_to_re(p).match(rel) for p in self.exclude)
        return included and not excluded

    def excludes_subtree(self, path: Path) -> bool:
        try:
            rel = self.rel(path / "__palimpsest_probe__.md")
        except ValueError:
            return True
        return any(_glob_to_re(pattern).match(rel) for pattern in self.exclude)

    def covered_files(self) -> tuple[Path, ...]:
        files = {
            path.resolve()
            for pattern in self.scope
            for path in self.vault.glob(pattern)
            if path.is_file() and self.in_scope(path)
        }
        return tuple(sorted(files, key=self.rel))
