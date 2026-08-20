import json
import os

from attribution.observer.classify import HUMAN, UNCERTAIN, classify, reconcile
from attribution.observer.spool import Observation, Spool, read_ancestry

OBS = {"agents": {"claude": "claude", "codex": "codex"},
       "editors": ["hx", "nvim", "gnome-text-editor"]}


def test_a_write_descending_from_an_agent_belongs_to_that_agent():
    """The heredoc case the hook could not see: the writer is a shell."""
    assert classify("bash", ("node", "claude", "systemd"), OBS) == "claude"
    assert classify("sed", ("bash", "codex"), OBS) == "codex"


def test_the_editor_allowlist_means_human():
    assert classify("hx", ("bash", "systemd"), OBS) == HUMAN
    assert classify("nvim", ("systemd",), OBS) == HUMAN


def test_anything_else_is_uncertain_not_human():
    """A syncthing write is an edit made elsewhere, not local authorship."""
    assert classify("syncthing", ("systemd",), OBS) == UNCERTAIN
    assert classify("git", ("bash", "systemd"), OBS) == UNCERTAIN
    assert classify("cp", ("bash",), OBS) == UNCERTAIN


def test_agent_ancestry_beats_the_editor_allowlist():
    """Deliberate: over-attributing to the agent is the conservative error."""
    assert classify("nvim", ("bash", "claude"), OBS) == "claude"


def test_nearest_agent_ancestor_wins():
    assert classify("bash", ("codex", "claude"), OBS) == "codex"


def test_reconcile_calls_a_contested_event_uncertain():
    """Two writers in one debounce window: authorship is not established."""
    assert reconcile(["claude"]) == "claude"
    assert reconcile(["claude", "claude"]) == "claude"
    assert reconcile(["claude", HUMAN]) == UNCERTAIN
    assert reconcile([]) == UNCERTAIN


def obs(tmp_path, at, path="drafts/a.md", comm="bash", pid=1):
    return Observation(path, pid, comm, ("claude",), at)


def test_spool_round_trips_and_filters_by_time_and_path(tmp_path):
    s = Spool(tmp_path)
    s.append(obs(tmp_path, 1000.0))
    s.append(obs(tmp_path, 2000.0, path="drafts/b.md"))
    s.append(obs(tmp_path, 5000.0))

    found, bad = s.read_since(1500.0)
    assert [o.at for o in found] == [2000.0, 5000.0]
    assert bad == 0

    only_a, _ = s.read_since(0.0, path="drafts/a.md")
    assert [o.at for o in only_a] == [1000.0, 5000.0]


def test_a_malformed_line_is_counted_not_raised(tmp_path):
    """Losing one observation degrades an event; raising would stop capture."""
    s = Spool(tmp_path)
    s.append(obs(tmp_path, 1000.0))
    bucket = next(s.dir.glob("*.jsonl"))
    with bucket.open("a") as fh:
        fh.write("{not json\n")
        fh.write(json.dumps({"path": "x"}) + "\n")  # missing fields

    found, bad = s.read_since(0.0)
    assert len(found) == 1
    assert bad == 2


def test_prune_drops_whole_buckets_so_it_never_rewrites_a_live_file(tmp_path):
    s = Spool(tmp_path)
    s.append(obs(tmp_path, 1000.0))
    s.append(obs(tmp_path, 500_000.0))
    assert s.size_bytes() > 0

    removed = s.prune(max_age=3600, now=500_000.0)

    assert removed == 1
    remaining, _ = s.read_since(0.0)
    assert [o.at for o in remaining] == [500_000.0]


def test_missing_spool_is_empty_not_an_error(tmp_path):
    s = Spool(tmp_path / "nope")
    assert s.read_since(0.0) == ([], 0)
    assert s.size_bytes() == 0
    assert s.prune(max_age=1) == 0


def test_read_ancestry_reports_this_process_and_its_parents():
    comm, chain = read_ancestry(os.getpid())
    assert comm, "own comm must be readable"
    assert len(chain) >= 1, "pytest must have at least one ancestor"


def test_read_ancestry_of_a_dead_pid_degrades_quietly():
    comm, chain = read_ancestry(999_999_999)
    assert comm == ""
    assert chain == ()


# --- correlation: the decision the whole subsystem exists to make -----------

def _spool(vault, rel, comm, ancestry, at):
    Spool(vault).append(Observation(rel, 42, comm, ancestry, at))


def test_observation_beats_a_hook_claim_and_records_the_mismatch(tmp_vault):
    """The single most valuable thing this system can report."""
    from attribution.config import Config
    from attribution.observer.correlate import attribute

    cfg = Config.load(tmp_vault)
    now = 1000.0
    _spool(tmp_vault, "drafts/a.md", "hx", ("bash",), now - 1)

    decided = attribute(cfg, "drafts/a.md", claimed_agent="claude", now=now)

    assert decided.agent == "human", "the kernel saw an editor, not the agent"
    assert decided.evidence == "observed"
    assert "hook claimed claude" in decided.mismatch


def test_observation_confirming_the_hook_reports_no_mismatch(tmp_vault):
    from attribution.config import Config
    from attribution.observer.correlate import attribute

    cfg = Config.load(tmp_vault)
    now = 1000.0
    _spool(tmp_vault, "drafts/a.md", "bash", ("claude",), now - 1)

    decided = attribute(cfg, "drafts/a.md", claimed_agent="claude", now=now)

    assert (decided.agent, decided.evidence, decided.mismatch) == (
        "claude", "observed", None)


def test_a_claim_without_observation_is_honoured_but_marked_hook(tmp_vault):
    """Refusing it would discard good information whenever the daemon is down."""
    from attribution.config import Config
    from attribution.observer.correlate import attribute

    cfg = Config.load(tmp_vault)
    decided = attribute(cfg, "drafts/a.md", claimed_agent="claude", now=1000.0)

    assert (decided.agent, decided.evidence) == ("claude", "hook")


def test_no_observation_and_no_claim_falls_back_to_presumption(tmp_vault):
    from attribution.config import Config
    from attribution.observer.correlate import attribute

    cfg = Config.load(tmp_vault)
    decided = attribute(cfg, "drafts/a.md", presumed_agent="human", now=1000.0)

    assert (decided.agent, decided.evidence) == ("human", "presumed")


def test_two_writers_in_one_window_yield_uncertain(tmp_vault):
    """The 08-17 design assumed sequential editing; 08-20 disproved it."""
    from attribution.config import Config
    from attribution.observer.correlate import attribute

    cfg = Config.load(tmp_vault)
    now = 1000.0
    _spool(tmp_vault, "drafts/a.md", "bash", ("claude",), now - 2)
    _spool(tmp_vault, "drafts/a.md", "hx", ("bash",), now - 1)

    decided = attribute(cfg, "drafts/a.md", now=now)

    assert decided.agent == "uncertain"
    assert decided.evidence == "observed", "we did observe; what we saw was contested"


def test_observations_outside_the_window_are_ignored(tmp_vault):
    from attribution.config import Config
    from attribution.observer.correlate import attribute

    cfg = Config.load(tmp_vault)
    now = 10_000.0
    _spool(tmp_vault, "drafts/a.md", "bash", ("claude",), now - 5000)

    decided = attribute(cfg, "drafts/a.md", presumed_agent="human", now=now)

    assert decided.evidence == "presumed", "a stale observation must not attribute"


def test_an_observation_of_another_file_does_not_attribute_this_one(tmp_vault):
    from attribution.config import Config
    from attribution.observer.correlate import attribute

    cfg = Config.load(tmp_vault)
    now = 1000.0
    _spool(tmp_vault, "drafts/b.md", "bash", ("claude",), now - 1)

    decided = attribute(cfg, "drafts/a.md", presumed_agent="human", now=now)

    assert decided.evidence == "presumed"


# --- fanotify stream decoding (the privileged edge, tested without root) ----

def _fan_event(fd, pid, mask=0x00000008, vers=3, event_len=None, meta_len=24):
    from attribution.observer.daemon import _META
    event_len = 24 if event_len is None else event_len
    return _META.pack(event_len, vers, 0, meta_len, mask, fd, pid)


def test_parse_events_decodes_a_batch():
    from attribution.observer.daemon import parse_events
    buf = _fan_event(7, 4711) + _fan_event(8, 9002)

    events, skipped = parse_events(buf)

    assert [(e.fd, e.pid) for e in events] == [(7, 4711), (8, 9002)]
    assert skipped == 0


def test_parse_events_skips_an_unexpected_version():
    """Misparsing the stream would attribute writes to the wrong pid."""
    from attribution.observer.daemon import parse_events
    buf = _fan_event(7, 4711, vers=99) + _fan_event(8, 9002)

    events, skipped = parse_events(buf)

    assert [(e.fd, e.pid) for e in events] == [(8, 9002)]
    assert skipped == 1


def test_parse_events_stops_on_a_truncated_record():
    from attribution.observer.daemon import parse_events
    buf = _fan_event(7, 4711) + _fan_event(8, 9002)[:10]

    events, skipped = parse_events(buf)

    assert [(e.fd, e.pid) for e in events] == [(7, 4711)]


def test_parse_events_rejects_an_implausible_length():
    from attribution.observer.daemon import parse_events
    events, skipped = parse_events(_fan_event(7, 4711, event_len=4))
    assert events == []
    assert skipped == 1


def test_parse_events_handles_an_empty_read():
    from attribution.observer.daemon import parse_events
    assert parse_events(b"") == ([], 0)
