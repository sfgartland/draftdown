
import pytest
from unittest.mock import MagicMock
from zllm import (
    create_literature_note,
    run_restricted_command,
    open_note,
    read_note,
    make_clickable,
    ZK_ROOT
)
import os

def test_create_literature_note_success(mock_subprocess_run, mock_console):
    mock_subprocess_run.return_value.returncode = 0
    mock_subprocess_run.return_value.stdout = "Created new note"
    
    result = create_literature_note("My Title", "John Doe", "2023")
    
    assert "successfully" in result
    mock_subprocess_run.assert_called_once()
    args = mock_subprocess_run.call_args[0][0]
    assert args[0] == "zk"
    assert args[1] == "new"
    assert "literature.md" in args

def test_create_literature_note_failure(mock_subprocess_run, mock_console):
    mock_subprocess_run.return_value.returncode = 1
    mock_subprocess_run.return_value.stderr = "Error creating note"
    
    result = create_literature_note("My Title", "John Doe", "2023")
    
    assert "Error creating literature note" in result
    assert "Error creating note" in result

def test_run_restricted_command_allowed(mock_subprocess_run, mock_console):
    mock_subprocess_run.return_value.returncode = 0
    mock_subprocess_run.return_value.stdout = "Output"
    
    result = run_restricted_command("zk list --limit 5")
    
    assert result == "Output"
    mock_subprocess_run.assert_called_once()
    
def test_run_restricted_command_forbidden_chars():
    result = run_restricted_command("zk list; rm -rf /")
    assert "Error: shell character" in result

def test_run_restricted_command_interactive_blocked():
    result = run_restricted_command("zk edit")
    assert "Error: Command 'zk edit' is forbidden" in result

def test_run_restricted_command_interactive_allowed_with_content(mock_subprocess_run, mock_console):
    mock_subprocess_run.return_value.returncode = 0
    
    # "zk edit" is still blocked even with content because we don't support interactive editing via LLM
    # But let's check "zk new --interactive" which might be used (though we force non-interactive mostly)
    # The code explicitly blocks "zk edit" even with content.
    
    result = run_restricted_command("zk new --title 'test'", content="# Content")
    assert mock_subprocess_run.called
    
def test_run_restricted_command_multiple_args(mock_subprocess_run, mock_console):
    # This tests the bug fix for deduplication
    mock_subprocess_run.return_value.returncode = 0
    
    cmd = 'zk new --extra a=1 --extra b=2'
    run_restricted_command(cmd)
    
    args = mock_subprocess_run.call_args[0][0]
    # Check that both extra flags are present
    assert args.count("--extra") == 2

def test_open_note_success(mock_subprocess_run, mock_console):
    # Mock behavior for multiple calls
    # 1. zk list to find path (if needed)
    # 2. zk edit to open note
    
    # We can use side_effect to return different values for sequential calls if needed
    # But open_note logic tries to resolve path.
    # If we pass a filename "some_note.md", it assumes relative if exists, or searches.
    # Let's mock os.path.exists to False so it searches, then mock zk list result.
    
    # Actually, simpler: mock returncode=0 and stdout="some_note.md"
    # This works for both zk list (returns path) and zk edit (returns nothing/success)
    mock_subprocess_run.return_value.returncode = 0
    mock_subprocess_run.return_value.stdout = "some_note.md\n"
    
    result = open_note("some_note.md")
    assert "Opened 'some_note.md'" in result

def test_read_note_absolute_path(mocker):
    mocker.patch("os.path.exists", return_value=True)
    mocker.patch("os.path.isabs", return_value=True)
    mock_open = mocker.patch("builtins.open", mocker.mock_open(read_data="Note Content"))
    
    result = read_note("/abs/path/to/note.md")
    assert result == "Note Content"

def test_make_clickable():
    text = "Check file /home/user/file.txt"
    clickable = make_clickable(text)
    assert "[/home/user/file.txt](file:///home/user/file.txt)" in clickable
