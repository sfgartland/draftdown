import subprocess
import time


def test_persistence():
    print("\n--- Testing Persistence ---")
    # 1. Start, Switch to Flash, Exit
    print("Step 1: Switch to Flash and Exit")
    process = subprocess.Popen(
        ["python3", "zack.py"],
        cwd="/home/severingartland/Study/_Zettlekasten/scripts",
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    time.sleep(1)
    process.stdin.write("/flash\n")
    process.stdin.flush()
    time.sleep(1)
    process.terminate()
    process.wait()
    
    # 2. Start again, Check if Flash
    print("Step 2: Restart and Check")
    process = subprocess.Popen(
        ["python3", "zack.py"],
        cwd="/home/severingartland/Study/_Zettlekasten/scripts",
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    time.sleep(3)
    # Read output
    # checking stdout is tricky as it might block if we don't close stdin?
    # Let's just terminate and read communicate
    process.terminate()
    stdout, stderr = process.communicate()
    
    if "Initial Model: google/gemini-3-flash-preview" in stdout:
        print("SUCCESS: Persisted Flash.")
    else:
        print(f"FAILURE: Did not persist Flash.\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}")

    # 3. Switch back to Pro for good measure
    print("Step 3: Switch back to Pro")
    process = subprocess.Popen(
        ["python3", "zack.py"],
        cwd="/home/severingartland/Study/_Zettlekasten/scripts",
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    time.sleep(1)
    process.stdin.write("/pro\n")
    process.stdin.flush()
    time.sleep(1)
    process.terminate()
    process.wait()

if __name__ == "__main__":
    # test_model_switching() # Skip the basic one
    test_persistence()
