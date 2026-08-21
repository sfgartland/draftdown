import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # scripts/ on sys.path

import pytest

CONFIG_TOML = '''\
[scope]
paths = ["drafts/**/*.md", "projects/**/*.md", "projects/*/term-paper/**/*.md"]
exclude = ["projects/_Archive/**"]
include_ignored = true

[agents]
unknown = "Unknown <unknown@attribution>"
uncertain = "Uncertain <uncertain@attribution>"
human  = "Severin <human@attribution>"
claude = "Claude <claude@attribution>"
codex  = "Codex <codex@attribution>"

[matching]
copy_min_tokens = 12
'''


@pytest.fixture
def tmp_vault(tmp_path: Path) -> Path:
    (tmp_path / ".attribution").mkdir()
    (tmp_path / ".attribution" / "config.toml").write_text(CONFIG_TOML)
    (tmp_path / "drafts").mkdir()
    return tmp_path
