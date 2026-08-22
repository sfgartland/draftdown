
import pytest
import os
import sys
from unittest.mock import MagicMock

# Add scripts directory to sys.path so we can import modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# public/ packages are installed editable into the venv, but adding their repo
# roots here means the suite passes whether or not that install has run.
_PUBLIC = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "public"))
if os.path.isdir(_PUBLIC):
    for _entry in sorted(os.listdir(_PUBLIC)):
        _root = os.path.join(_PUBLIC, _entry)
        if os.path.isfile(os.path.join(_root, "pyproject.toml")):
            sys.path.insert(0, _root)

@pytest.fixture
def mock_subprocess_run(mocker):
    """Mocks subprocess.run"""
    return mocker.patch("subprocess.run")

@pytest.fixture
def mock_console(mocker):
    """Mocks rich.console.Console"""
    return mocker.patch("zllm.console")

@pytest.fixture
def mock_openai_client(mocker):
    """Mocks OpenAI client"""
    return mocker.patch("zllm.client")
