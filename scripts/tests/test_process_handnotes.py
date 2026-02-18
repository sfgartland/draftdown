
import pytest
from unittest.mock import MagicMock, patch, mock_open
import json
import os
import sys

# Import the module. Since it's a script without .py extension in typical usage but here it is .py
# We can import it.
from process_handnotes import (
    repair_json,
    safe_yaml_dump,
    get_folder_size_str,
    main
)

def test_repair_json():
    # Test cases for JSON repair
    assert repair_json('{"key": "value"}') == '{"key": "value"}'
    
    # Unescaped backslash
    bad_json = '{"text": "matches \\[bracket]"}'
    expected = '{"text": "matches \\\\[bracket]"}'
    assert repair_json(bad_json) == expected
    
    # Logic: it replaces \ that is NOT followed by valid escape char
    # Valid: \n, \t, \", \\
    valid_json = '{"path": "C:\\\\Windows", "text": "Line\\nBreak"}'
    assert repair_json(valid_json) == valid_json

def test_safe_yaml_dump():
    data = {
        "title": 'Title with "quotes"',
        "tags": ["#tag1", "tag2"],
        "mixed": [1, "two"],
        "empty": []
    }
    dump = safe_yaml_dump(data)
    
    assert 'title: "Title with \\"quotes\\""' in dump
    assert 'tags: ["#tag1", "tag2"]' in dump
    # safe_yaml_dump converts all list items to strings wrapped in quotes
    assert 'mixed: ["1", "two"]' in dump
    assert 'empty: []' in dump
    assert dump.startswith("---")
    assert dump.endswith("---")

def test_get_folder_size_str(mocker):
    mocker.patch("os.path.exists", return_value=True)
    mocker.patch("os.walk", return_value=[("/root", [], ["file1", "file2"])])
    mocker.patch("os.path.islink", return_value=False)
    mocker.patch("os.path.getsize", return_value=1024*1024) # 1MB each
    
    size_str = get_folder_size_str("/root")
    assert size_str == "2.00 MB"

def test_main_dry_run(mocker):
    # Mock environment and filesystem
    mocker.patch("os.path.exists", return_value=True)
    mocker.patch("os.makedirs")
    mocker.patch("glob.glob", return_value=["img1.jpg", "img2.jpg"])
    mocker.patch("sys.argv", ["process_handnotes.py", "--dry-run"])
    
    # Mock Console to suppress output
    mock_console = mocker.patch("process_handnotes.console")
    
    # Mock subprocess (even in dry run it might check tags)
    mock_subprocess = mocker.patch("subprocess.run")
    mock_subprocess.return_value.returncode = 0
    mock_subprocess.return_value.stdout = "tag1\ntag2"
    
    # Mock file operations for reading content (dry run simulates reading files?)
    # Dry run mostly prints.
    
    # Run main
    main()
    
    # Verify execution reached end (summary printed)
    assert mock_console.print.called
    assert mock_console.rule.called
    
    # Check if logic for "Processing Note" was entered
    # We can check if prompt generation logic happened or console logs
    pass

def test_main_no_api_key(mocker):
    mocker.patch("sys.argv", ["process_handnotes.py"]) # No dry run
    mocker.patch("process_handnotes.API_KEY", None)
    mock_exit = mocker.patch("sys.exit")
    mock_print = mocker.patch("builtins.print")
    
    main()
    mock_exit.assert_called_with(1)
