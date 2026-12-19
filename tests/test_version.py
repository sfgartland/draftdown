from pathlib import Path

import pytest

import draftdown


def test_version_matches_pyproject():
    tomllib = pytest.importorskip("tomllib")  # Python 3.11+; DraftDown's floor is 3.10
    pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
    expected = tomllib.loads(pyproject.read_text())["project"]["version"]
    assert draftdown.__version__ == expected
