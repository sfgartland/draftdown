import sys
import os

# Add template_scripts to path
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "template_scripts"))

from _lib import extract_field_raw

def test_extract_field_raw_basic():
    fm = "---\ndescription: Hello World\n---\nContent"
    assert extract_field_raw(fm, "description") == ["Hello World"]

def test_extract_field_raw_with_commas_non_array():
    fm = "---\ndescription: Hello, World, This is a test\n---\nContent"
    # Should NOT split on commas if is_array=False
    assert extract_field_raw(fm, "description", is_array=False) == ["Hello, World, This is a test"]

def test_extract_field_raw_with_commas_array():
    fm = "---\nauthor: [[De Boer, Karin]], [[Zahavi, Dan]]\n---\nContent"
    # Should split on commas but NOT inside wikilinks
    assert extract_field_raw(fm, "author", is_array=True) == ["[[De Boer, Karin]]", "[[Zahavi, Dan]]"]

def test_extract_field_raw_with_comment():
    fm = "---\ndescription: My description # and a comment\n---\nContent"
    assert extract_field_raw(fm, "description") == ["My description"]

def test_extract_field_raw_array_with_comment():
    fm = "---\nauthor: \n  - [[Karin]] # first\n  - [[Dan]] # second\n---\nContent"
    assert extract_field_raw(fm, "author", is_array=True) == ["[[Karin]]", "[[Dan]]"]

def test_extract_field_raw_block_scalar():
    fm = "---\ndescription: |\n  Line 1\n  Line 2\n---\nContent"
    # It joins lines with a space as a simple heuristic for block scalars
    assert extract_field_raw(fm, "description") == ["Line 1 Line 2"]

def test_extract_field_raw_wikilink_with_hash():
    # [[Link#Heading]] should not be stripped as a comment
    fm = "---\nauthor: [[Author#Notes]]\n---\nContent"
    assert extract_field_raw(fm, "author", is_array=True) == ["[[Author#Notes]]"]

if __name__ == "__main__":
    # Simple manual run
    test_functions = [
        test_extract_field_raw_basic,
        test_extract_field_raw_with_commas_non_array,
        test_extract_field_raw_with_commas_array,
        test_extract_field_raw_with_comment,
        test_extract_field_raw_array_with_comment,
        test_extract_field_raw_block_scalar,
        test_extract_field_raw_wikilink_with_hash
    ]
    
    passed = 0
    for f in test_functions:
        try:
            f()
            print(f"PASSED: {f.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"FAILED: {f.__name__}")
    
    print(f"\n{passed}/{len(test_functions)} tests passed.")
    if passed < len(test_functions):
        sys.exit(1)
