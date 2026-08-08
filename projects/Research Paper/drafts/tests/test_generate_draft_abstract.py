from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import generate_draft


def test_no_abstract_skips_missing_source(tmp_path):
    missing = tmp_path / "missing-abstract.md"

    assert generate_draft.get_abstract_pandoc_args(True, str(missing)) == ""


def test_default_abstract_requires_source(tmp_path):
    missing = tmp_path / "missing-abstract.md"

    with pytest.raises(OSError, match="missing-abstract.md"):
        generate_draft.get_abstract_pandoc_args(False, str(missing))


def test_default_abstract_returns_shared_pandoc_arguments(tmp_path):
    abstract = tmp_path / "abstract.md"
    abstract.write_text("Abstract body.\n", encoding="utf-8")

    args = generate_draft.get_abstract_pandoc_args(False, str(abstract))

    assert f'-M abstract-file="{abstract}"' in args
    assert '--lua-filter="templates/abstract-page.lua"' in args


def test_cli_help_exposes_no_abstract_flag():
    result = subprocess.run(
        [sys.executable, str(ROOT / "generate_draft.py"), "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )

    assert "--no-abstract" in result.stdout


def test_approved_abstract_is_body_only_and_within_character_cap():
    text = (ROOT / "abstract.md").read_text(encoding="utf-8").strip()

    assert text
    assert not any(line.startswith("#") for line in text.splitlines())
    assert len(text) <= 3500
