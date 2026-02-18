
import sys
import os

# Add scripts dir to path
sys.path.append(os.getcwd())

from zllm import create_literature_note

# clean up previous test note
expected_file = "../sources/@Clark-1998-the-extended-mind.md"
if os.path.exists(expected_file):
    os.remove(expected_file)

print("Testing create_literature_note (refactored)...")
result = create_literature_note(
    title="The Extended Mind",
    author="Clark and Chalmers",
    year="1998"
)
print("Result:", result)

if "Error" in result:
    print("FAILED: Function returned error")
    sys.exit(1)

# Check if file exists
if os.path.exists(expected_file):
    print(f"SUCCESS: File created at {expected_file}")
    # clean up
    os.remove(expected_file)
else:
    print(f"FAILURE: File not found at {expected_file}")
    sys.exit(1)
