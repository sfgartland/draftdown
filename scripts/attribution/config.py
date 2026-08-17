"""Palimpsest configuration: scope allowlist, agent identities, thresholds."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

DEFAULT_THRESHOLDS = {"surv": 0.20, "edit": 0.50, "vocab": 0.50}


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


@dataclass(frozen=True)
class Config:
    vault: Path
    scope: tuple[str, ...]
    agents: dict[str, str]
    thresholds: dict[str, float]

    @classmethod
    def load(cls, vault: Path) -> "Config":
        data = tomllib.loads(
            (vault / ".attribution" / "config.toml").read_text(encoding="utf-8")
        )
        return cls(
            vault=vault,
            scope=tuple(data["scope"]["paths"]),
            agents=dict(data["agents"]),
            thresholds={**DEFAULT_THRESHOLDS, **data.get("thresholds", {})},
        )

    def rel(self, path: Path) -> str:
        return str(PurePosixPath(path.resolve().relative_to(self.vault.resolve())))

    def in_scope(self, path: Path) -> bool:
        try:
            rel = self.rel(path)
        except ValueError:
            return False
        return any(_glob_to_re(p).match(rel) for p in self.scope)
