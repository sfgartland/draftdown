from zk_utils import get_zk_notes, ZK_ROOT
import json

print(f"ZK_ROOT: {ZK_ROOT}")
# Get raw notes without path filtering first to see KEYS
notes = get_zk_notes(ZK_ROOT)
print(f"Total notes: {len(notes)}")

if notes:
    print("Keys in first note:", notes[0].keys())
    print("Sample content:", json.dumps(notes[0], indent=2))
else:
    print("No notes returned.")
