import subprocess
import os

ZK_ROOT = "/home/severingartland/Study/_Zettlekasten"
content = "# Debug Note\n\nThis content should be in the file."

# Exact structure used in the loop:
# zk new projects --title "..." --print-path
# And our code appends --interactive
cmd = ["zk", "new", "projects", "--title", "Failing Command Test", "--print-path", "--interactive"]

print(f"Command: {' '.join(cmd)}")

try:
    result = subprocess.run(
        cmd, 
        input=content, 
        capture_output=True, 
        text=True, 
        cwd=ZK_ROOT,
        timeout=5 
    )
    
    print("\nReturn Code:", result.returncode)
    print("STDOUT:", result.stdout)
    print("STDERR:", result.stderr)

    path = result.stdout.strip()
    full_path = os.path.join(ZK_ROOT, path)
    if os.path.exists(full_path):
        with open(full_path, 'r') as f:
            c = f.read()
        print("\n--- File Content ---")
        print(c)
        if content in c:
            print("\nRESULT: SUCCESS (Content found)")
        else:
            print("\nRESULT: FAILURE (Content missing)")
        os.remove(full_path)
except Exception as e:
    print(f"Error: {e}")
