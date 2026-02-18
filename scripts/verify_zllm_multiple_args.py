
import sys
import os
import shutil

# Add scripts dir to path
sys.path.append(os.getcwd())

from zllm import run_restricted_command, ZK_ROOT

# clean up previous test note
expected_file = "../sources/test-multiple-args.md"
full_path = os.path.join(ZK_ROOT, "sources/test-multiple-args.md")

if os.path.exists(full_path):
    os.remove(full_path)


print("Testing run_restricted_command with multiple args...")

# We use 'sources' group which requires extra args for filename generation
cmd = 'zk new sources --title "Test Multiple Args" --extra author="Test Author" --extra year="2025" --extra key="testKey"'
content = "# Test Content"

result = run_restricted_command(cmd, content)
print("Result:", result)

if "Error" in result and "created" not in result:
    print("FAILED: Function returned error")
    sys.exit(1)

# Find the file in sources
import glob
files = glob.glob(os.path.join(ZK_ROOT, "sources/*Test-Multiple-Args.md"))
if not files:
    # Try searching case insensitive? or just list
    files = glob.glob(os.path.join(ZK_ROOT, "sources/*test-multiple-args.md"))

if files:
    full_path = files[0]
    print(f"SUCCESS: File created at {full_path}")
    # Read file content to check metadata
    with open(full_path, 'r') as f:
        content = f.read()
        print("File Content Header:")
        print("\n".join(content.splitlines()[:10]))
        
        if "author: Test Author" in content and "year: 2025" in content:
             print("SUCCESS: Metadata correctly verified in file.")
             # clean up
             os.remove(full_path)
        else:
             print("FAILURE: Metadata missing in file.")
             # clean up
             os.remove(full_path)
             sys.exit(1)
else:
    print(f"FAILURE: File not found in sources matching *test-multiple-args.md")
    # debug list
    print("Listing sources:")
    print(os.listdir(os.path.join(ZK_ROOT, "sources")))
    sys.exit(1)
