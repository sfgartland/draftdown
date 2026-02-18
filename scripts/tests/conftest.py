
import pytest
import os
import sys
from unittest.mock import MagicMock

# Add scripts directory to sys.path so we can import modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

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
