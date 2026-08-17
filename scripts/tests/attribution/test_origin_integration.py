import json
from dataclasses import replace

from attribution.cli import main
from attribution.config import Config
from attribution.engine import OriginEngine
from attribution.ledger import Ledger
from attribution.ledger_reader import LedgerReader
from attribution.store import GraphStore


COPY_WORDS = (
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
)
COPY_PHRASE = " ".join(COPY_WORDS)
CLAUDE_PARAGRAPH = f"Claude traced {COPY_PHRASE} through the complete revision history."
SAME_EVENT_PARAGRAPH = (
    "Quartz badgers calmly map violet rivers beyond seven quiet winter valleys."
)


def snapshot(cfg, ledger, rel_path, content, agent):
    path = cfg.vault / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    commit = ledger.snapshot(
        cfg,
        rel_path,
        agent,
        cfg.agents[agent],
        "hook" if agent == "claude" else "watcher",
        f"session-{agent}",
    )
    assert commit is not None
    return commit


def analyze(cfg, ledger, cache_path):
    with GraphStore(cache_path) as store:
        return OriginEngine(cfg, ledger, store).analyze()


def analyzed_file(result, path):
    return next(file for file in result.files if file.path == path)


def cli_json(capsys, vault, argv):
    exit_code = main([*argv, "--json"], vault=vault)
    captured = capsys.readouterr()
    assert captured.err == ""
    return exit_code, json.loads(captured.out)


def byte_manifest(root):
    return tuple(
        (str(path.relative_to(root)), path.read_bytes())
        for path in sorted(root.rglob("*"))
        if path.is_file()
    )


def test_complete_origin_story_is_deterministic_and_reported_end_to_end(
    tmp_vault, capsys, monkeypatch
):
    baseline_path = "drafts/baseline.md"
    source_path = "drafts/claude-source.md"
    full_copy_path = "drafts/full-copy.md"
    partial_copy_path = "drafts/partial-copy.md"
    same_event_a_path = "drafts/a-same-event.md"
    same_event_z_path = "drafts/z-same-event.md"
    human_source_path = "drafts/human-source.md"
    conflict_path = "drafts/conflict-copy.md"
    (tmp_vault / baseline_path).write_text(
        "Legacy prose predates capture and has no recoverable author.",
        encoding="utf-8",
    )
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    baseline_commit = ledger.baseline(cfg)
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"

    analyze(cfg, ledger, cache_path)
    claude_commit = snapshot(cfg, ledger, source_path, CLAUDE_PARAGRAPH, "claude")
    analyze(cfg, ledger, cache_path)

    (tmp_vault / full_copy_path).write_text(CLAUDE_PARAGRAPH, encoding="utf-8")
    (tmp_vault / partial_copy_path).write_text(
        f"A later note copied [{COPY_PHRASE}] and added its own conclusion.",
        encoding="utf-8",
    )
    (tmp_vault / same_event_a_path).write_text(SAME_EVENT_PARAGRAPH, encoding="utf-8")
    (tmp_vault / same_event_z_path).write_text(SAME_EVENT_PARAGRAPH, encoding="utf-8")
    same_event_commit = ledger.catchup(cfg, capture="watcher")
    assert same_event_commit is not None
    analyze(cfg, ledger, cache_path)

    first_eleven = " ".join(COPY_WORDS[:11])
    human_first_commit = snapshot(
        cfg,
        ledger,
        human_source_path,
        f"A human source developed {first_eleven} in a separate context.",
        "human",
    )
    analyze(cfg, ledger, cache_path)
    human_twelfth_commit = snapshot(
        cfg,
        ledger,
        human_source_path,
        f"A human source developed {COPY_PHRASE} in a separate context.",
        "human",
    )
    analyze(cfg, ledger, cache_path)
    conflict_commit = snapshot(
        cfg,
        ledger,
        conflict_path,
        f"The conflicting destination keeps ({COPY_PHRASE}) for review.",
        "human",
    )
    incremental = analyze(cfg, ledger, cache_path)
    incremental_json = incremental.to_json().encode("utf-8")

    baseline = analyzed_file(incremental, baseline_path)
    assert {token.origin.agent for token in baseline.tokens} == {"unknown"}
    assert {token.origin.commit for token in baseline.tokens} == {baseline_commit}

    for path in (source_path, full_copy_path):
        file = analyzed_file(incremental, path)
        assert {token.origin.agent for token in file.tokens} == {"claude"}
        assert {token.origin.commit for token in file.tokens} == {claude_commit}
        assert {token.origin.path for token in file.tokens} == {source_path}

    partial = analyzed_file(incremental, partial_copy_path)
    partial_phrase = [
        token for token in partial.tokens if token.token.text in COPY_WORDS
    ]
    assert [token.origin.agent for token in partial_phrase] == ["claude"] * 12
    assert {token.origin.commit for token in partial_phrase} == {claude_commit}
    assert {token.origin.path for token in partial_phrase} == {source_path}

    for path in (same_event_a_path, same_event_z_path):
        file = analyzed_file(incremental, path)
        assert {token.origin.agent for token in file.tokens} == {"human"}
        assert {token.origin.commit for token in file.tokens} == {same_event_commit}
        assert {token.origin.path for token in file.tokens} == {path}

    human_source = analyzed_file(incremental, human_source_path)
    human_phrase = [
        token for token in human_source.tokens if token.token.text in COPY_WORDS
    ]
    assert [token.origin.agent for token in human_phrase] == ["human"] * 12
    assert [token.origin.commit for token in human_phrase] == [
        *([human_first_commit] * 11),
        human_twelfth_commit,
    ]

    conflict = analyzed_file(incremental, conflict_path)
    conflicting_phrase = [
        token for token in conflict.tokens if token.token.text in COPY_WORDS
    ]
    assert [token.origin.agent for token in conflicting_phrase] == ["unknown"] * 12
    assert {token.origin.commit for token in conflicting_phrase} == {conflict_commit}
    for index, token in enumerate(conflicting_phrase):
        human_commit = human_first_commit if index < 11 else human_twelfth_commit
        assert {
            (
                candidate.agent,
                candidate.commit,
                candidate.path,
                candidate.token_index,
            )
            for candidate in token.origin.candidates
        } == {
            ("claude", claude_commit, source_path, index + 2),
            ("human", human_commit, human_source_path, index + 4),
        }

    expected_audit_exits = {
        baseline_path: 0,
        source_path: 1,
        full_copy_path: 1,
        partial_copy_path: 1,
        same_event_a_path: 0,
        same_event_z_path: 0,
        human_source_path: 0,
        conflict_path: 0,
    }
    for path, expected_exit in expected_audit_exits.items():
        exit_code, report = cli_json(capsys, tmp_vault, ["audit", path])
        assert exit_code == report["exit_code"] == expected_exit
        assert bool(report["known_agent_tokens"]) is bool(expected_exit)
    baseline_exit, baseline_audit = cli_json(
        capsys, tmp_vault, ["audit", baseline_path]
    )
    assert baseline_exit == 0
    assert baseline_audit["warning"] == (
        "10 unknown tokens; origin is inconclusive "
        "(10 pre-baseline, 0 conflicting-history)"
    )
    conflict_exit, conflict_audit = cli_json(
        capsys, tmp_vault, ["audit", conflict_path]
    )
    assert conflict_exit == 0
    assert conflict_audit["baseline_unknown_tokens"] == 0
    assert conflict_audit["conflict_unknown_tokens"] == 12
    assert conflict_audit["warning"] == (
        "12 unknown tokens; origin is inconclusive "
        "(0 pre-baseline, 12 conflicting-history)"
    )

    worklist_exit, worklist_report = cli_json(capsys, tmp_vault, ["worklist", "--all"])
    assert worklist_exit == 0
    agent_counts = [item["agent_tokens"] for item in worklist_report["items"]]
    first_unknown = next(
        index for index, count in enumerate(agent_counts) if count == 0
    )
    assert all(count > 0 for count in agent_counts[:first_unknown])
    assert all(count == 0 for count in agent_counts[first_unknown:])

    ledger_tip = ledger.tip()
    ledger_bytes = byte_manifest(ledger.git_dir)
    source_bytes = {
        path: (tmp_vault / path).read_bytes() for path in expected_audit_exits
    }
    cache_path.unlink()
    rebuilt = analyze(cfg, ledger, cache_path)
    assert rebuilt.to_json().encode("utf-8") == incremental_json
    assert ledger.tip() == ledger_tip
    assert byte_manifest(ledger.git_dir) == ledger_bytes
    assert {
        path: (tmp_vault / path).read_bytes() for path in expected_audit_exits
    } == source_bytes

    events = LedgerReader(ledger).events(tip=ledger_tip[0])
    same_event = next(event for event in events if event.commit == same_event_commit)
    assert [file.path for file in same_event.files] == sorted(
        (
            full_copy_path,
            partial_copy_path,
            same_event_a_path,
            same_event_z_path,
        )
    )
    reversed_events = tuple(
        replace(event, files=tuple(reversed(event.files)))
        if event.commit == same_event_commit
        else event
        for event in events
    )
    monkeypatch.setattr(LedgerReader, "events", lambda self, *, tip: reversed_events)
    cache_path.unlink()
    reversed_result = analyze(cfg, ledger, cache_path)
    assert reversed_result.to_json().encode("utf-8") == incremental_json
    assert ledger.tip() == ledger_tip
    assert byte_manifest(ledger.git_dir) == ledger_bytes
    assert {
        path: (tmp_vault / path).read_bytes() for path in expected_audit_exits
    } == source_bytes
