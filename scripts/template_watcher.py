import importlib.util
import os
import re
import shlex
import sys
import threading
import time

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".config", "template_watcher.toml")

# Vault root is determined relative to this script's location (scripts/ -> vault root)
VAULT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_SCRIPTS_DIR = os.path.join(VAULT_ROOT, "scripts", "template_scripts")

# Regex: matches <!--_start: script.py [arg1 arg2 ...]-->...<!--_end-->
# Group 1: full start marker, Group 2: everything after "_start: ", Group 3: end marker
TEMPLATE_RE = re.compile(
    r"(<!--_start:\s*(.+?)-->)[\s\S]*?(<!--_end-->)",
    re.MULTILINE,
)


def load_config() -> dict:
    """Reads .config/template_watcher.toml and returns the parsed config dict."""
    import tomllib
    if not os.path.exists(CONFIG_FILE):
        print(f"Warning: Config not found at {CONFIG_FILE}. No files will be processed.")
        return {}
    with open(CONFIG_FILE, "rb") as f:
        return tomllib.load(f)


def load_whitelist() -> set:
    """Returns the set of whitelisted absolute file paths from the TOML config."""
    cfg = load_config()
    entries = cfg.get("templates", {}).get("whitelist", [])
    result = set()
    for p in entries:
        p = p.strip()
        if not p:
            continue
        if os.path.isabs(p):
            result.add(os.path.normpath(p))
        else:
            result.add(os.path.normpath(os.path.join(VAULT_ROOT, p)))
    return result


def get_watch_directory() -> str:
    cfg = load_config()
    return cfg.get("watcher", {}).get("watch_directory", ".")


def get_debounce_seconds() -> float:
    cfg = load_config()
    return float(cfg.get("watcher", {}).get("debounce_seconds", 0.5))


def resolve_script_path(raw_script: str, file_dir: str) -> str | None:
    """
    Resolve a script path using two strategies:
    1. Relative to the markdown file's directory.
    2. As a bare name inside scripts/template_scripts/.
    Returns the resolved absolute path, or None if not found.
    """
    # Strategy 1: relative to the markdown file
    candidate = os.path.normpath(os.path.join(file_dir, raw_script))
    if os.path.isfile(candidate):
        return candidate

    # Strategy 2: bare name inside the template_scripts library dir
    candidate = os.path.join(TEMPLATE_SCRIPTS_DIR, raw_script)
    if os.path.isfile(candidate):
        return candidate

    # Strategy 3: add .py extension and retry the library dir
    if not raw_script.endswith(".py"):
        candidate = os.path.join(TEMPLATE_SCRIPTS_DIR, raw_script + ".py")
        if os.path.isfile(candidate):
            return candidate

    return None


def execute_template_script(script_path: str, args: list[str], caller_filepath: str | None = None) -> str:
    """
    Dynamically loads a Python script and calls its render(*args) function.
    The template_scripts directory is added to sys.path so scripts can do
    `from _lib import ...`.

    All template-related modules are purged from sys.modules before loading
    so that edits to scripts or _lib.py take effect without a restart.
    """
    try:
        # Ensure the template_scripts dir is importable so scripts can use _lib
        if TEMPLATE_SCRIPTS_DIR not in sys.path:
            sys.path.insert(0, TEMPLATE_SCRIPTS_DIR)

        # Purge previously cached template modules so we always get fresh code.
        # This covers _lib, the script itself, and any other helpers in that dir.
        stale_keys = [
            key for key, mod in sys.modules.items()
            if hasattr(mod, "__file__") and mod.__file__ and
               os.path.abspath(mod.__file__).startswith(TEMPLATE_SCRIPTS_DIR)
        ]
        for key in stale_keys:
            del sys.modules[key]

        spec = importlib.util.spec_from_file_location("_dynamic_template", script_path)
        if spec is None or spec.loader is None:
            return f"<!-- template error: could not load {script_path} -->"

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        if not hasattr(module, "render"):
            return f"<!-- template error: {os.path.basename(script_path)} has no render() function -->"

        result = module.render(*args, caller_filepath=caller_filepath)
        return str(result).strip()

    except Exception as e:
        return f"<!-- template error in {os.path.basename(script_path)}: {e} -->"


def process_file(filepath: str):
    """Parses a markdown file, runs embedded template scripts, and updates the content."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return

    file_dir = os.path.dirname(os.path.abspath(filepath))

    def replacer(match):
        start_marker = match.group(1)
        raw_content = match.group(2).strip()  # e.g. "followup.py" or "tags.py todo followup"
        end_marker = match.group(3)

        # Split into script name + optional args (respects quoting)
        try:
            parts = shlex.split(raw_content)
        except ValueError:
            parts = raw_content.split()

        if not parts:
            return f"{start_marker}\n<!-- template error: empty script spec -->\n{end_marker}"

        raw_script = parts[0]
        args = parts[1:]

        script_path = resolve_script_path(raw_script, file_dir)
        if script_path is None:
            return (
                f"{start_marker}\n"
                f"<!-- template error: script not found: {raw_script} -->\n"
                f"{end_marker}"
            )

        output = execute_template_script(script_path, args, caller_filepath=filepath)
        return f"{start_marker}\n{output}\n{end_marker}"

    new_content = TEMPLATE_RE.sub(replacer, content)

    # Only write back if content changed to prevent infinite loops
    if new_content != content:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"Updated: {filepath}")


def process_all_whitelisted():
    """Iterates through the whitelist and processes each file."""
    whitelist = load_whitelist()
    for filepath in whitelist:
        if os.path.exists(filepath):
            process_file(filepath)


class TemplateUpdateHandler(FileSystemEventHandler):
    """Handles file system events with a smart timer-based debouncer."""

    def __init__(self):
        super().__init__()
        self.timer = None

    def on_any_event(self, event):
        # Ignore directory changes and the watcher's own writes
        if event.is_directory:
            return

        if self.timer:
            self.timer.cancel()

        self.timer = threading.Timer(get_debounce_seconds(), self.trigger_update)
        self.timer.start()

    def trigger_update(self):
        print("File changes settled. Updating templates...")
        process_all_whitelisted()


if __name__ == "__main__":
    print("Running initial template processing...")
    process_all_whitelisted()

    watch_dir = get_watch_directory()
    event_handler = TemplateUpdateHandler()
    observer = Observer()
    observer.schedule(event_handler, watch_dir, recursive=True)
    observer.start()

    print(f"Watching directory '{watch_dir}' for changes. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping watcher...")
        observer.stop()
    observer.join()
