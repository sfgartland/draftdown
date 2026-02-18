
import pytest
from zk_utils import (
    normalize_authors,
    escape_zk_arg,
    sanitize_filename_part,
    format_wikilinks_for_frontmatter,
    format_author_string,
    slugify
)

def test_normalize_authors():
    assert normalize_authors("Smith, John") == "John Smith"
    assert normalize_authors("Smith, John and Doe, Jane") == "John Smith and Jane Doe"
    assert normalize_authors("Smith, J. and Doe, J.") == "J. Smith and J. Doe"
    assert normalize_authors("{Smith}, John") == "John Smith"
    assert normalize_authors("SingleName") == "SingleName"
    assert normalize_authors("") == "Unknown"

def test_escape_zk_arg():
    assert escape_zk_arg("simple") == "simple"
    assert escape_zk_arg("comma, separated") == "comma\\, separated"
    assert escape_zk_arg(123) == "123"

def test_sanitize_filename_part():
    assert sanitize_filename_part("normal") == "normal"
    assert sanitize_filename_part("with/slash") == "with-slash"
    assert sanitize_filename_part("with\\backslash") == "with-backslash"
    assert sanitize_filename_part("with:colon") == "with-colon"

def test_format_wikilinks_for_frontmatter():
    authors = ["John Smith", "Jane Doe"]
    expected = "\n  - [[John Smith]]\n  - [[Jane Doe]]"
    assert format_wikilinks_for_frontmatter(authors) == expected
    assert format_wikilinks_for_frontmatter([]) == ""

def test_format_author_string():
    assert format_author_string(["A"]) == "A"
    assert format_author_string(["A", "B"]) == "A and B"
    assert format_author_string(["A", "B", "C"]) == "A, B and C"
    assert format_author_string([]) == ""

def test_slugify():
    assert slugify("Hello World") == "hello-world"
    assert slugify("Test: Case") == "test-case"
    assert slugify("   Trim Me   ") == "trim-me"
    assert slugify("Multiple   Spaces") == "multiple-spaces"
