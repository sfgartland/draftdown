import json

from attribution.config import Config
from attribution.cli import main
from attribution.ledger import Ledger
from attribution.ledger_reader import LedgerReader
from attribution.models import AnalysisResult, CommitInfo
from attribution.store import GraphStore, build_cache_key


def baseline(tmp_vault):
    cfg = Config.load(tmp_vault)
    ledger = Ledger(tmp_vault)
    ledger.init()
    ledger.baseline(cfg)
    return ledger


def test_snap_path_snapshots_as_human_manual(tmp_vault, capsys):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    assert main(["snap", "drafts/a.md"], vault=tmp_vault) == 0
    tip = Ledger(tmp_vault).tip()
    assert tip is not None


def test_snap_no_args_runs_scope_catchup(tmp_vault):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    (tmp_vault / "drafts" / "b.md").write_text("v2\n")
    assert main(["snap"], vault=tmp_vault) == 0
    led = Ledger(tmp_vault)
    assert led.dirty_paths(Config.load(tmp_vault)) == []


def test_status_reports_drift_and_no_watcher(tmp_vault, capsys):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    assert main(["snap"], vault=tmp_vault) == 0
    (tmp_vault / "drafts" / "b.md").write_text("new, uncaptured\n")
    assert main(["status"], vault=tmp_vault) == 0
    out = capsys.readouterr().out
    assert "drafts/b.md" in out  # drift listed
    assert "watcher: not running" in out  # no heartbeat file


def test_snap_missing_ledger_returns_two_without_initializing(tmp_vault, capsys):
    (tmp_vault / "drafts" / "a.md").write_text("v1\n")
    assert main(["snap", "drafts/a.md"], vault=tmp_vault) == 2
    assert "unknown baseline" in capsys.readouterr().err
    assert not (tmp_vault / ".attribution" / "ledger.git").exists()


def test_status_reports_missing_and_present_baseline(tmp_vault, capsys):
    ledger = Ledger(tmp_vault)
    ledger.init()
    assert main(["status"], vault=tmp_vault) == 2
    assert "baseline: missing" in capsys.readouterr().out
    ledger.baseline(Config.load(tmp_vault))
    assert main(["status"], vault=tmp_vault) == 0
    assert "baseline: unknown" in capsys.readouterr().out


def test_rebuild_requires_yes_and_creates_unknown_baseline(tmp_vault, capsys):
    assert main(["rebuild"], vault=tmp_vault) == 2
    assert "rerun with --yes" in capsys.readouterr().err
    assert main(["rebuild", "--yes"], vault=tmp_vault) == 0
    output = capsys.readouterr().out
    assert "baseline:" in output
    assert Ledger(tmp_vault).has_baseline()


def test_origin_report_commands_use_derived_analysis_and_validate_scope(
    tmp_vault, capsys
):
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "a.md"
    path.write_text("Claude words.\n", encoding="utf-8")
    agent_commit = ledger.snapshot(
        cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook"
    )
    assert agent_commit is not None

    assert main(["audit", "drafts/a.md"], vault=tmp_vault) == 1
    assert "GUARANTEE SCOPE:" in capsys.readouterr().out
    assert main(["audit", "drafts/a.md", "--json"], vault=tmp_vault) == 1
    assert '"known_agent_tokens"' in capsys.readouterr().out
    assert main(["worklist", "--all", "--json"], vault=tmp_vault) == 0
    assert '"items"' in capsys.readouterr().out
    assert main(["blame", "drafts/a.md"], vault=tmp_vault) == 0
    assert main(["stats", "--since", agent_commit], vault=tmp_vault) == 0
    assert (
        main(
            ["report", "drafts/a.md", "--by", "sentence", "--only-flagged"],
            vault=tmp_vault,
        )
        == 0
    )
    assert main(["audit", "outside.md"], vault=tmp_vault) == 2
    assert "not in scope" in capsys.readouterr().err


def test_origin_report_commands_reject_missing_in_scope_current_paths(
    tmp_vault, capsys
):
    baseline(tmp_vault)

    assert main(["audit", "drafts/missing.md"], vault=tmp_vault) == 2
    assert "not in the current derived analysis" in capsys.readouterr().err
    assert main(["report", "drafts/missing.md"], vault=tmp_vault) == 2
    assert "not in the current derived analysis" in capsys.readouterr().err


def test_worklist_broken_flag_prints_the_style_check_advisory(tmp_vault, capsys):
    """`worklist --broken` is a distinct view: no tier legend, the
    style-check advisory instead, and it must never mention a style verdict
    -- only point at the separate tool."""
    baseline(tmp_vault)
    assert main(["worklist", "--all", "--broken"], vault=tmp_vault) == 0
    out = capsys.readouterr().out
    assert "rewritten -- style check advised (see style_arbiter.py)" in out
    assert "TIERS:" not in out

    assert main(["worklist", "--all", "--broken", "--json"], vault=tmp_vault) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["items"] == []
    assert payload["broken"] is True


def test_audit_refuses_admin_only_ledger_with_covered_prose(tmp_vault, capsys):
    (tmp_vault / "drafts" / "uncaptured.md").write_text("Uncaptured prose.\n")
    Ledger(tmp_vault).init()

    assert main(["audit", "--all", "--json"], vault=tmp_vault) == 2
    assert "unknown baseline" in capsys.readouterr().err


def test_audit_refuses_a_clean_verdict_over_uncaptured_covered_prose(
    tmp_vault, capsys
):
    """An empty baseline plus never-captured prose is undeterminable, not clean."""
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "paper.md").write_text("Uncaptured prose.\n")
    assert Ledger(tmp_vault).dirty_paths(Config.load(tmp_vault)) == ["drafts/paper.md"]

    exit_code = main(["audit", "--all", "--json"], vault=tmp_vault)
    report = json.loads(capsys.readouterr().out)

    assert exit_code == 2
    assert report["drift_paths"] == ["drafts/paper.md"]
    assert report["exit_code"] == 2
    assert report["ledger_tip"] == Ledger(tmp_vault).tip()[0]


def test_audit_refuses_a_clean_verdict_over_a_stale_captured_file(tmp_vault, capsys):
    """A captured file edited on disk must not be audited from its stale version."""
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "paper.md"
    path.write_text("Captured prose.\n", encoding="utf-8")
    assert ledger.snapshot(cfg, "drafts/paper.md", "human", cfg.agents["human"], "hook")

    assert main(["audit", "drafts/paper.md"], vault=tmp_vault) == 0
    clean = capsys.readouterr().out
    assert f"ledger tip={ledger.tip()[0]}" in clean
    assert "DRIFT:" not in clean

    path.write_text("Captured prose.\nPasted while the watcher was down.\n")

    exit_code = main(["audit", "drafts/paper.md"], vault=tmp_vault)
    output = capsys.readouterr().out

    assert exit_code == 2
    assert output.startswith("DRIFT: uncaptured working-tree changes in drafts/paper.md")


def test_audit_of_one_path_ignores_drift_in_a_different_file(tmp_vault, capsys):
    """The drift gate is scoped to the audited path, not the whole vault."""
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    (tmp_vault / "drafts" / "audited.md").write_text("Captured prose.\n")
    assert ledger.snapshot(
        cfg, "drafts/audited.md", "human", cfg.agents["human"], "hook"
    )
    (tmp_vault / "drafts" / "elsewhere.md").write_text("Uncaptured elsewhere.\n")

    assert main(["audit", "drafts/audited.md"], vault=tmp_vault) == 0
    assert "DRIFT:" not in capsys.readouterr().out
    assert main(["audit", "--all"], vault=tmp_vault) == 2
    assert "drafts/elsewhere.md" in capsys.readouterr().out


def test_audit_rebuilds_same_key_baseline_shaped_false_clean_cache(
    tmp_vault,
    capsys,
):
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "claude.md"
    path.write_text("Claude-authored prose.\n", encoding="utf-8")
    claude_commit = ledger.snapshot(
        cfg, "drafts/claude.md", "claude", cfg.agents["claude"], "hook"
    )
    assert claude_commit is not None
    key = build_cache_key(cfg, ledger)
    events = LedgerReader(ledger).events(tip=key.ledger_tip)
    assert [event.agent for event in events] == ["unknown", "claude"]
    baseline_event = events[0]
    forged = AnalysisResult(
        key.ledger_tip,
        (),
        (
            CommitInfo(
                baseline_event.commit,
                baseline_event.authored_at,
                baseline_event.agent,
                baseline_event.capture,
            ),
        ),
        (),
    )
    cache_path = tmp_vault / ".attribution" / "cache" / "graph.sqlite"
    with GraphStore(cache_path) as store:
        store.replace(key, forged)
        assert store.load(key) == forged

    exit_code = main(["audit", "--all", "--json"], vault=tmp_vault)
    report = json.loads(capsys.readouterr().out)

    assert exit_code == 1
    assert report["known_agent_tokens"] > 0
    assert report["totals"]["claude"] > 0


def test_lineage_resolves_a_line_number_locator(tmp_vault, capsys):
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "a.md"
    # Five content words, clearing the default `root_min_tokens` floor -- a
    # three-content-word sentence ("Claude wrote this sentence.") no longer
    # mints a root to resolve a locator against.
    path.write_text("Claude wrote this careful opening sentence.\n", encoding="utf-8")
    agent_commit = ledger.snapshot(
        cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook"
    )
    assert agent_commit is not None

    exit_code = main(["lineage", "drafts/a.md", "1"], vault=tmp_vault)
    out = capsys.readouterr().out

    assert exit_code == 0
    assert agent_commit in out
    assert "claude" in out


def test_lineage_rejects_an_ambiguous_substring_locator(tmp_vault, capsys):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text(
        "Claude wrote the first sentence. Human revised the second sentence.\n",
        encoding="utf-8",
    )
    assert main(["snap"], vault=tmp_vault) == 0

    exit_code = main(["lineage", "drafts/a.md", "sentence"], vault=tmp_vault)

    assert exit_code == 2
    assert "locator is ambiguous" in capsys.readouterr().err


def test_lineage_rejects_a_locator_matching_nothing(tmp_vault, capsys):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text(
        "Nothing special here.\n", encoding="utf-8"
    )
    assert main(["snap"], vault=tmp_vault) == 0

    exit_code = main(["lineage", "drafts/a.md", "unicorn"], vault=tmp_vault)

    assert exit_code == 2
    assert "no sentence matches locator" in capsys.readouterr().err


def test_lineage_line_number_ambiguity_lists_sentence_indices(tmp_vault, capsys):
    """Fix round 3 (final review, item 1, the reviewer's top item): a line
    number opening more than one sentence -- the common case on this vault's
    one-paragraph-per-line Markdown -- must list actionable candidates, not
    the old bare "locator is ambiguous". The listed `#N` form must then
    resolve directly."""
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text(
        "Claude wrote the first sentence. Human revised the second sentence.\n",
        encoding="utf-8",
    )
    assert main(["snap"], vault=tmp_vault) == 0

    exit_code = main(["lineage", "drafts/a.md", "1"], vault=tmp_vault)
    err = capsys.readouterr().err

    assert exit_code == 2
    assert "locator is ambiguous" not in err
    assert "#0" in err
    assert "#1" in err

    exit_code = main(["lineage", "drafts/a.md", "#0"], vault=tmp_vault)
    out = capsys.readouterr().out
    assert exit_code == 0
    assert "Claude wrote the first sentence" in out


def test_lineage_reports_agent_tokens_and_a_source_anchored_root_for_a_copy(
    tmp_vault, capsys
):
    """Binding ruling #2 -- `agent_tokens` always comes from the token layer,
    never from lineage presence or absence -- is what this test actually
    pins; that must hold whether or not a lineage record exists.

    Before Task 8 this scenario also pinned a genuine defect (spec §4, D3): a
    human commit that pastes Claude prose into a different covered file
    resolves the copy's tokens to the *original* commit via the global
    exact-unit index, so the old `_retaints` test (`origin.commit == this
    commit`) was always false and no root was minted -- "no descent record"
    for prose the token layer itself reads as `claude`. Root minting is now
    keyed by each token's own origin group, not the observing commit, so the
    copy mints a root anchored at the *source* authorship (`claude_commit`),
    exactly where the prose was actually written -- not at the human commit
    that carried the bytes into this path.
    """
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    sentence = (
        "Claude wrote this entire opening paragraph about grammatization "
        "and originary technicity today for the record indeed.\n"
    )
    source = tmp_vault / "drafts" / "a.md"
    source.write_text(sentence, encoding="utf-8")
    claude_commit = ledger.snapshot(
        cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook"
    )
    assert claude_commit is not None

    copy = tmp_vault / "drafts" / "b.md"
    copy.write_text(sentence, encoding="utf-8")
    human_commit = ledger.snapshot(
        cfg, "drafts/b.md", "human", cfg.agents["human"], "hook"
    )
    assert human_commit is not None

    assert main(["lineage", "drafts/b.md", "1"], vault=tmp_vault) == 0
    text_out = capsys.readouterr().out
    assert "AGENT TOKENS: claude=" in text_out
    assert "claude=0" not in text_out
    assert f"ROOT: {claude_commit} claude" in text_out
    assert human_commit not in text_out
    assert "DESCENT: True" in text_out
    assert "human" not in text_out.lower()

    assert main(["lineage", "drafts/b.md", "1", "--json"], vault=tmp_vault) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["agent_tokens"].get("claude", 0) > 0
    assert payload["has_lineage"] is True
    assert payload["roots"][0]["commit"] == claude_commit


def test_view_no_args_errors(tmp_vault, capsys):
    baseline(tmp_vault)
    assert main(["view"], vault=tmp_vault) == 2
    assert "specify a file or --all" in capsys.readouterr().err


def test_view_writes_a_page_and_prints_its_path(tmp_vault, capsys):
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("Claude wrote this.\n", encoding="utf-8")
    assert ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    assert main(["view", "drafts/a.md"], vault=tmp_vault) == 0
    printed = capsys.readouterr().out.strip()
    entry = tmp_vault / ".attribution" / "report" / "drafts__a.md.html"
    assert printed == str(entry)
    assert entry.exists()
    assert 'class="origin-claude"' in entry.read_text(encoding="utf-8")
    # `--all` also builds an index alongside the single requested page.
    assert (tmp_vault / ".attribution" / "report" / "index.html").exists()


def test_view_all_prints_and_writes_the_index(tmp_vault, capsys):
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("Claude wrote this.\n", encoding="utf-8")
    assert ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    assert main(["view", "--all"], vault=tmp_vault) == 0
    printed = capsys.readouterr().out.strip()
    entry = tmp_vault / ".attribution" / "report" / "index.html"
    assert printed == str(entry)
    assert entry.exists()
    assert "drafts__a.md.html" in entry.read_text(encoding="utf-8")


def test_view_open_calls_webbrowser_with_a_file_uri(tmp_vault, capsys, monkeypatch):
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("Claude wrote this.\n", encoding="utf-8")
    assert ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    opened = []
    monkeypatch.setattr("attribution.cli.webbrowser.open", opened.append)

    assert main(["view", "drafts/a.md", "--open"], vault=tmp_vault) == 0
    entry = tmp_vault / ".attribution" / "report" / "drafts__a.md.html"
    assert opened == [entry.resolve().as_uri()]


def test_view_rejects_a_path_never_captured_by_the_ledger(tmp_vault, capsys):
    baseline(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("Never captured.\n", encoding="utf-8")
    assert main(["view", "drafts/a.md"], vault=tmp_vault) == 2
    assert "is not in the current derived analysis" in capsys.readouterr().err


def test_runs_prints_watermark_caveats_and_ledger_pointer_rows(tmp_vault, capsys):
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    (tmp_vault / "drafts" / "a.md").write_text("Claude words here now.\n")
    agent_commit = ledger.snapshot(
        cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook"
    )
    assert agent_commit is not None

    assert main(["runs"], vault=tmp_vault) == 0
    out = capsys.readouterr().out
    assert "absence of a watermark is never evidence of human authorship" in out
    assert "drafts/a.md:" in out
    assert agent_commit in out

    assert main(["runs", "--json"], vault=tmp_vault) == 0
    report = json.loads(capsys.readouterr().out)
    assert len(report["caveats"]) == 4
    assert report["runs"][0]["origin_commit"] == agent_commit
    assert "norms" not in report["runs"][0]

    assert main(["runs", "--min-tokens", "100"], vault=tmp_vault) == 0
    assert capsys.readouterr().out.strip().count("\n") == 3  # caveats only, no rows


def test_disclose_states_the_limits_for_a_file_with_a_story(tmp_vault, capsys):
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "a.md"
    path.write_text("Claude wrote this careful opening sentence.\n", encoding="utf-8")
    agent_commit = ledger.snapshot(
        cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook"
    )
    assert agent_commit is not None

    assert main(["disclose", "drafts/a.md"], vault=tmp_vault) == 0
    out = capsys.readouterr().out
    assert "hooked agent" in out
    assert "pasted" in out.lower()
    assert "ideation" in out.lower()
    assert "claude" in out

    assert main(["disclose", "--all", "--json"], vault=tmp_vault) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["has_story"] is True
    assert payload["known_agent_tokens"] > 0
    assert "paste_gap" in payload["limits"]
    assert "ideation_boundary" in payload["limits"]


def test_disclose_still_states_its_limits_for_a_purely_human_file(tmp_vault, capsys):
    """A file with no captured agent contribution is the paste-gap scenario
    itself, so this is the one case where printing nothing would read as
    "no undisclosed machine text here" (final review, item 3). Spec §11
    requires both limits in the OUTPUT; assert they reach stdout.
    """
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    (tmp_vault / "drafts" / "human.md").write_text("Entirely human prose.\n")
    assert ledger.snapshot(
        cfg, "drafts/human.md", "human", cfg.agents["human"], "hook"
    )

    assert main(["disclose", "drafts/human.md"], vault=tmp_vault) == 0
    out = capsys.readouterr().out
    assert "drafts/human.md" in out
    assert "No hooked-agent contribution is recorded" in out
    assert "pasted" in out.lower()
    assert "ideation" in out.lower()

    assert main(["disclose", "drafts/human.md", "--json"], vault=tmp_vault) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["has_story"] is False


def test_disclose_reads_the_decline_log_from_the_vault(tmp_vault, capsys):
    """`attr status` already reads `.attribution/bash-sweep-skips.log`; the
    disclosure has to read the same file, which means `cmd_disclose` must hand
    the vault path down. Each decline is a window where an agent's Bash edit
    went unclaimed and the audit presumption reads it as the author's own.
    """
    ledger = baseline(tmp_vault)
    cfg = Config.load(tmp_vault)
    path = tmp_vault / "drafts" / "a.md"
    path.write_text("Claude wrote this careful opening sentence.\n", encoding="utf-8")
    assert ledger.snapshot(cfg, "drafts/a.md", "claude", cfg.agents["claude"], "hook")

    log = tmp_vault / ".attribution" / "bash-sweep-skips.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(
        "2026-08-20T16:54:52 left unclaimed, not named by the command: "
        "['drafts/a.md']\n",
        encoding="utf-8",
    )

    assert main(["disclose", "drafts/a.md"], vault=tmp_vault) == 0
    out = capsys.readouterr().out
    assert "declined bash sweeps: 1 recorded" in out
    assert "1 names a path inside this disclosed scope" in out

    assert main(["disclose", "drafts/a.md", "--json"], vault=tmp_vault) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["declined_bash_sweeps"]["count"] == 1
    assert payload["declined_bash_sweeps"]["in_scope_paths"] == {"drafts/a.md": 1}


def test_disclose_rejects_missing_path_and_validates_scope(tmp_vault, capsys):
    baseline(tmp_vault)
    assert main(["disclose"], vault=tmp_vault) == 2
    assert "specify a file or --all" in capsys.readouterr().err
    assert main(["disclose", "outside.md"], vault=tmp_vault) == 2
    assert "not in scope" in capsys.readouterr().err
    assert main(["disclose", "drafts/missing.md"], vault=tmp_vault) == 2
    assert "not in the current derived analysis" in capsys.readouterr().err
