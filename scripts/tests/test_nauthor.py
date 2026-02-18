
import pytest
from unittest.mock import MagicMock
from nauthor import get_zk_authors, create_author_note, main
import os

def test_get_zk_authors(mock_subprocess_run):
    # Mocking two subprocess calls: one for sources, one for authors dir
    
    # We need side_effect to return different results for sequential calls
    mock1 = MagicMock()
    mock1.returncode = 0
    mock1.stdout = "[[Author One]] | null\nAuth Two | null\n"
    
    mock2 = MagicMock()
    mock2.returncode = 0
    mock2.stdout = "Existing Author Note\n"
    
    mock_subprocess_run.side_effect = [mock1, mock2]
    
    authors = get_zk_authors()
    
    assert "Author One" in authors
    assert "Auth Two" in authors
    assert "Existing Author Note" in authors

def test_create_author_note(mock_subprocess_run):
    create_author_note("New Author")
    
    assert mock_subprocess_run.called
    args = mock_subprocess_run.call_args[0][0]
    assert args[0] == "zk"
    assert args[1] == "new"
    assert "sources/authors" in args[2]
    assert "--title" in args
    assert "New Author" in args

def test_main_cli_existing(mocker):
    test_args = ['nauthor.py', '--name', 'Existing Author']
    mocker.patch('sys.argv', test_args)
    
    # Mock get_zk_notes to find existing
    mocker.patch('nauthor.get_zk_notes', return_value=[{'title': 'Existing Author', 'path': 'path/to/existing.md'}])
    
    mock_subprocess = mocker.patch('subprocess.run')
    mock_print = mocker.patch('builtins.print')
    
    main()
    
    # Should print "Author note already exists" and NOT call open/create
    # wait, logic says: if args.name, print exists.
    assert mock_print.called
    # check that we didn't call zk new or zk edit (unless open logic changed)
    # logic: if args.name: print exists. else: open_author_note.
    
    # If we inspect subprocess calls, we should see none or just the ones from get_zk_notes if it called subprocess?
    # get_zk_notes is mocked.
    
    # create_author_note should NOT be called.
    # We can mock create_author_note to verify
    mock_create = mocker.patch('nauthor.create_author_note')
    mock_open = mocker.patch('nauthor.open_author_note')
    
    main()
    
    assert not mock_create.called
    assert not mock_open.called

def test_main_cli_new(mocker):
    test_args = ['nauthor.py', '--name', 'New Author']
    mocker.patch('sys.argv', test_args)
    
    # Mock get_zk_notes to find nothing
    mocker.patch('nauthor.get_zk_notes', return_value=[])
    
    mock_create = mocker.patch('nauthor.create_author_note')
    
    main()
    
    assert mock_create.called
    assert mock_create.call_args[0][0] == 'New Author'
