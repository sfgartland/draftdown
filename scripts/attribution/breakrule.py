"""Threshold application and sticky break resolution (spec §6.3).

This is the only module that reads thresholds.  Keeping them here — out of the
engine and out of the cache key — is what lets the author retune and see the
labels change immediately, with no rebuild.
"""

from __future__ import annotations

from attribution.models import DescentSignals, SentenceLineage


def is_broken(
    frontier: tuple[DescentSignals, ...], thresholds: dict[str, float]
) -> bool:
    """True when the lineage ever fell at or below every threshold at once.

    Sticky by construction: the frontier is the whole history, so a single
    historical break is permanent regardless of later revisions.
    """
    return any(
        signals.survival <= thresholds["surv"]
        and signals.edit_similarity <= thresholds["edit"]
        and signals.vocabulary <= thresholds["vocab"]
        for signals in frontier
    )


def resolve(
    lineage: SentenceLineage, thresholds: dict[str, float]
) -> tuple[bool, float]:
    """Return (still descended, strongest surviving signal) across all roots."""
    best = 0.0
    descended = False
    for frontier in lineage.frontiers:
        if is_broken(frontier, thresholds):
            continue
        descended = True
        for signals in frontier:
            best = max(
                best, signals.survival, signals.edit_similarity, signals.vocabulary
            )
    return descended, (best if descended else 0.0)
