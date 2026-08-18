from attribution.breakrule import is_broken, resolve
from attribution.models import DescentSignals, SentenceLineage, TaintRoot

THRESHOLDS = {"surv": 0.20, "edit": 0.50, "vocab": 0.50}


def signals(surv, edit, vocab):
    return DescentSignals(surv, edit, vocab)


def test_identity_persists_while_any_single_signal_is_above_threshold():
    # survival is spent, edit similarity is spent, but vocabulary holds.
    frontier = (signals(0.0, 0.1, 0.9),)
    assert is_broken(frontier, THRESHOLDS) is False


def test_identity_breaks_only_when_every_signal_falls():
    frontier = (signals(0.10, 0.30, 0.40),)
    assert is_broken(frontier, THRESHOLDS) is True


def test_break_is_inclusive_at_the_threshold():
    """The rule is `<=`, so sitting exactly on every threshold breaks."""
    frontier = (signals(0.20, 0.50, 0.50),)
    assert is_broken(frontier, THRESHOLDS) is True


def test_break_is_sticky_across_the_frontier():
    """A sentence that once fell below every threshold stays broken even if a
    later revision pushes a signal back up."""
    frontier = (signals(0.10, 0.10, 0.10), signals(0.90, 0.90, 0.90))
    assert is_broken(frontier, THRESHOLDS) is True


def test_identity_persists_when_any_root_holds_it():
    held = TaintRoot("c1", "claude", "a.md", 0, ("x",))
    lost = TaintRoot("c2", "claude", "a.md", 0, ("y",))
    lineage = SentenceLineage(
        "a.md",
        0,
        (lost, held),
        ((signals(0.0, 0.0, 0.0),), (signals(0.0, 0.0, 0.95),)),
        (),
    )
    descended, max_signal = resolve(lineage, THRESHOLDS)
    assert descended is True
    assert max_signal == 0.95


def test_a_sentence_with_no_roots_is_not_descended():
    lineage = SentenceLineage("a.md", 0, (), (), ())
    assert resolve(lineage, THRESHOLDS) == (False, 0.0)


def test_retuning_thresholds_relabels_without_touching_the_lineage():
    frontier = (signals(0.10, 0.30, 0.40),)
    assert is_broken(frontier, THRESHOLDS) is True
    assert is_broken(frontier, {"surv": 0.05, "edit": 0.20, "vocab": 0.30}) is False
