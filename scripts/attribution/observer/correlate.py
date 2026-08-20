"""Decide an event's agent and evidence level from observation, claim, presumption.

One function, used by both capture paths, so the watcher and the hook cannot
drift into disagreeing about what the evidence means.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from attribution.config import Config
from attribution.observer.classify import UNCERTAIN, classify, reconcile
from attribution.observer.spool import Spool


@dataclass(frozen=True)
class Attribution:
    agent: str
    evidence: str            # observed | hook | presumed
    mismatch: str | None     # set when observation contradicts a hook claim


def attribute(cfg: Config, rel: str, *, claimed_agent: str | None = None,
              presumed_agent: str = "human", now: float | None = None
              ) -> Attribution:
    """Attribute one capture event.

    Observation wins when it exists, because it is the only input that watched
    the write happen; the claim then supplies session and tool, which the kernel
    cannot see.  A claim with no observation is still honoured -- refusing it
    would throw away good information whenever the daemon is simply not running
    -- but it is recorded as `hook`, not `observed`, so an audit can tell the
    difference without consulting a log.
    """
    now = time.time() if now is None else now
    window = float(cfg.observer.get("window_seconds", 10.0))
    seen, _malformed = Spool(cfg.vault).read_since(now - window, path=rel)

    if seen:
        agent = reconcile([classify(o.comm, o.ancestry, cfg.observer) for o in seen])
        mismatch = None
        if claimed_agent and agent not in (claimed_agent, UNCERTAIN):
            mismatch = (
                f"{rel}: hook claimed {claimed_agent}, kernel observed {agent} "
                f"({', '.join(sorted({o.comm for o in seen}))})"
            )
        return Attribution(agent, "observed", mismatch)

    if claimed_agent:
        return Attribution(claimed_agent, "hook", None)
    return Attribution(presumed_agent, "presumed", None)
