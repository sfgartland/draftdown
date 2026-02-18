
import pytest
from unittest.mock import MagicMock
from nlecture import get_authors_from_types, get_literature_notes, get_titles_by_author
from nlecture import main
import sys

def test_get_authors_from_types(mock_subprocess_run):
    mock_subprocess_run.return_value.returncode = 0
    mock_subprocess_run.return_value.stdout = "[[Author One]] | Lecture\nAuthor Two | Seminar\n"
    
    authors = get_authors_from_types(["Lecture", "Seminar"])
    
    assert "Author One" in authors
    assert "Author Two" in authors
    
def test_get_literature_notes(mock_subprocess_run):
    mock_subprocess_run.return_value.returncode = 0
    mock_subprocess_run.return_value.stdout = "Title 1 | path/to/1.md | key1 | Author Name\n"
    
    lit = get_literature_notes()
    
    assert "Title 1 (Author Name) [key1]" in lit
    assert lit["Title 1 (Author Name) [key1]"]["path"] == "path/to/1.md"

def test_get_titles_by_author(mock_subprocess_run):
    mock_subprocess_run.return_value.returncode = 0
    mock_subprocess_run.return_value.stdout = "My Title | Author Name | Lecture\nOther Title | Other Author | Seminar\n"
    
    titles = get_titles_by_author("Author Name", ["Lecture"])
    
    assert "My Title" in titles
    assert "Other Title" not in titles

def test_main_cli(mocker):
    # Test CLI automation path
    test_args = ['nlecture.py', 
                 '--subtype', 'Lecture', 
                 '--author', 'Test Author', 
                 '--title', 'Test Lecture',
                 '--no-edit']
    
    mocker.patch('sys.argv', test_args)
    mock_subprocess = mocker.patch('subprocess.run')
    mock_subprocess.return_value.returncode = 0
    mock_subprocess.return_value.stdout = "Created: path/to/note.md"
    
    # Mock post-processing open calls
    mock_open = mocker.patch('builtins.open', mocker.mock_open(read_data="subtype: Lecture\n"))

    main()
    
    # Verify subprocess called correct command
    assert mock_subprocess.called
    args = mock_subprocess.call_args_list[0][0][0] # First call, first arg (cmd list)
    assert args[0] == 'zk'
    assert args[1] == 'new'
    assert '--template' in args
    assert 'lecture.md' in args
