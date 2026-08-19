from pathlib import Path

from attribution.config import Config, _glob_to_re


def load_config(vault_path: Path) -> Config:
    """Load config from a vault directory."""
    return Config.load(vault_path)


def _vault_with_config(tmp_path: Path, extra_config: str) -> Path:
    """Create a vault with custom [matching] config in .attribution/config.toml.

    Args:
        tmp_path: temporary directory path
        extra_config: additional TOML content to append after scope/agents sections

    Returns:
        path to the temporary vault
    """
    (tmp_path / ".attribution").mkdir()

    base_config = '''\
[scope]
paths = ["drafts/**/*.md", "projects/**/*.md"]
exclude = []
include_ignored = false

[agents]
human = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
'''
    config_text = base_config + extra_config
    (tmp_path / ".attribution" / "config.toml").write_text(config_text)
    (tmp_path / "drafts").mkdir()
    return tmp_path


def test_load_reads_scope_agents_and_default_thresholds(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.vault == tmp_vault
    assert cfg.scope == (
        "drafts/**/*.md",
        "projects/**/*.md",
        "projects/*/term-paper/**/*.md",
    )
    assert cfg.exclude == ("projects/_Archive/**",)
    assert cfg.include_ignored is True
    assert cfg.agents["claude"] == "Claude <claude@attribution>"
    assert cfg.thresholds == {"surv": 0.20, "edit": 0.50, "vocab": 0.50}
    assert cfg.matching == {"copy_min_tokens": 12, "root_min_tokens": 4}


def test_in_scope_matches_globstar_and_rejects_outside(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.in_scope(tmp_vault / "drafts" / "a.md")
    assert cfg.in_scope(tmp_vault / "drafts" / "deep" / "nested" / "a.md")
    assert not cfg.in_scope(tmp_vault / "drafts" / "a.txt")
    assert not cfg.in_scope(tmp_vault / "sources" / "a.md")
    assert not cfg.in_scope(Path("/elsewhere/drafts/a.md"))


def test_single_star_does_not_cross_slashes(tmp_vault):
    pattern = _glob_to_re("projects/*/term-paper/**/*.md")
    assert pattern.match("projects/Course X/term-paper/d.md")
    assert not pattern.match("projects/a/b/term-paper/d.md")


def test_exclusion_wins_over_inclusion(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.in_scope(tmp_vault / "projects" / "Course" / "paper.md")
    assert not cfg.in_scope(tmp_vault / "projects" / "_Archive" / "old.md")


def test_excludes_subtree_for_archive_only(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.excludes_subtree(tmp_vault / "projects" / "_Archive")
    assert not cfg.excludes_subtree(tmp_vault / "projects" / "Course")


def test_covered_files_enumerates_existing_markdown_only(tmp_vault):
    for rel in (
        "drafts/a.md",
        "drafts/generated.md",
        "projects/Course/root.md",
        "projects/_Archive/old.md",
    ):
        path = tmp_vault / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rel, encoding="utf-8")
    (tmp_vault / "drafts" / "not-markdown.txt").write_text("x", encoding="utf-8")
    cfg = Config.load(tmp_vault)
    assert [cfg.rel(path) for path in cfg.covered_files()] == [
        "drafts/a.md",
        "drafts/generated.md",
        "projects/Course/root.md",
    ]


def test_rel_returns_posix_relative_path(tmp_vault):
    cfg = Config.load(tmp_vault)
    assert cfg.rel(tmp_vault / "drafts" / "a.md") == "drafts/a.md"


def test_root_min_tokens_defaults_to_four(tmp_path):
    cfg = load_config(_vault_with_config(tmp_path, ""))
    assert cfg.matching["root_min_tokens"] == 4


def test_root_min_tokens_is_overridable(tmp_path):
    cfg = load_config(
        _vault_with_config(tmp_path, "[matching]\nroot_min_tokens = 9\n")
    )
    assert cfg.matching["root_min_tokens"] == 9
