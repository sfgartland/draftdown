from pathlib import Path

from attribution.config import Config


def test_load_reads_scope_agents_and_default_thresholds(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.vault == tmp_vault
    assert cfg.scope == ("drafts/**/*.md", "projects/*/term-paper/**/*.md")
    assert cfg.agents["claude"] == "Claude <claude@attribution>"
    assert cfg.thresholds == {"surv": 0.20, "edit": 0.50, "vocab": 0.50}


def test_in_scope_matches_globstar_and_rejects_outside(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.in_scope(tmp_vault / "drafts" / "a.md")
    assert cfg.in_scope(tmp_vault / "drafts" / "deep" / "nested" / "a.md")
    assert not cfg.in_scope(tmp_vault / "drafts" / "a.txt")
    assert not cfg.in_scope(tmp_vault / "sources" / "a.md")
    assert not cfg.in_scope(Path("/elsewhere/drafts/a.md"))


def test_single_star_does_not_cross_slashes(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.in_scope(tmp_vault / "projects" / "Course X" / "term-paper" / "d.md")
    assert not cfg.in_scope(
        tmp_vault / "projects" / "a" / "b" / "term-paper" / "d.md"
    )  # '*' must not match 'a/b'


def test_rel_returns_posix_relative_path(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.rel(tmp_vault / "drafts" / "a.md") == "drafts/a.md"
