"""Map an observed writing process to an agent key.

Pure: takes a process name and its ancestry, returns an agent key. No I/O, no
kernel, no config file reading -- so every branch is cheap to test, which matters
because this is the function that decides whose writing something is.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

HUMAN = "human"
UNCERTAIN = "uncertain"


def classify(comm: str, ancestry: Sequence[str], observer: Mapping) -> str:
    """Return the agent key for a write by `comm`, whose ancestors are `ancestry`.

    Ancestry is checked before the editor allowlist deliberately.  A write whose
    process descends from an agent belongs to that agent even if the immediate
    writer is an editor or a shell -- that is precisely the heredoc case the hook
    could not see.  The residual risk runs the safe way: an editor launched from
    an agent's shell is credited to the agent, and over-attributing to the agent
    is the conservative error for a tool whose output is an integrity claim.

    Anything neither agent-descended nor an allowlisted editor is `uncertain`,
    not `human`.  A syncthing write is an edit made on another machine, possibly
    by an agent there; calling it local human authorship is the false claim this
    subsystem exists to remove.
    """
    agents: Mapping[str, str] = observer.get("agents", {})
    for name in (comm, *ancestry):  # nearest process first
        for key, pattern in agents.items():
            if pattern and pattern in name:
                return key
    if comm in set(observer.get("editors", ())):
        return HUMAN
    return UNCERTAIN


def reconcile(observed_agents: Sequence[str]) -> str:
    """Collapse the writers seen for one event into a single agent key.

    The 2026-08-17 design assumed editing is strictly sequential; on 2026-08-20
    two agent sessions and the author overlapped in one file. Where a single
    event has more than one distinct writer, authorship of that event is not
    established, and saying so beats picking whichever wrote last.
    """
    distinct = set(observed_agents)
    if not distinct:
        return UNCERTAIN
    if len(distinct) == 1:
        return distinct.pop()
    return UNCERTAIN
