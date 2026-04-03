
import pytest
from unittest.mock import MagicMock, patch
from nlit import main
from bib_utils import get_val, get_year, get_author_bib

# --- Fixtures ---

@pytest.fixture
def mock_entry_v1():
    return {'author': 'Smith, John', 'year': '2023', 'title': 'Test Title'}

@pytest.fixture
def mock_entry_v2():
    # Mocking bibtexparser v2 entry behavior (object with .value)
    class Field:
        def __init__(self, value):
            self.value = value
    
    class Entry:
        def __init__(self):
            self.fields_dict = {
                'author': Field('Doe, Jane'),
                'year': Field('2024'),
                'title': Field('Another Title')
            }
        def get(self, key):
             return self.fields_dict.get(key)
             
    return Entry()

# --- Tests ---

def test_get_val(mock_entry_v1, mock_entry_v2):
    # v1
    assert get_val(mock_entry_v1, 'author') == 'Smith, John'
    assert get_val(mock_entry_v1, 'missing', 'default') == 'default'
    
    # v2
    assert get_val(mock_entry_v2, 'author') == 'Doe, Jane'

def test_get_author(mock_entry_v1):
    # Should normalize "Smith, John" -> "John Smith"
    assert get_author_bib(mock_entry_v1) == "John Smith"

def test_get_year(mock_entry_v1):
    assert get_year(mock_entry_v1) == "2023"
    
    mock_entry_v1['year'] = ''
    mock_entry_v1['date'] = '2025-01-01'
    assert get_year(mock_entry_v1) == "2025"

def test_main_cli_automation(mocker):
    # Mock sys.argv
    mocker.patch('sys.argv', ['nlit.py', '--title', 'Test Note', '--author', 'Test Author', '--year', '2023'])
    
    mock_subprocess = mocker.patch('subprocess.run')
    mock_print = mocker.patch('builtins.print')
    
    # Run main
    main()
    
    # Verify subprocess called with expected args
    assert mock_subprocess.called
    args = mock_subprocess.call_args[0][0]
    # author_full contains wikilinks formatting: "\n  - [[Test Author]]"
    # author_name_string should be "Test Author"
    
    # We can check specific args
    cmd_args = args
    found_name_string = False
    for arg in cmd_args:
        if 'author_name_string=Test Author' in arg:
            found_name_string = True
            break
            
    assert found_name_string, f"Did not find author_name_string in args: {cmd_args}"
    
    # Check specific argument construction
    # We know exact structure from usage in nlit.py
    # ... "--extra", f"author_full={formatted_author_full_escaped}", ...
    
    # Just ensure it didn't crash and tried to run zk
