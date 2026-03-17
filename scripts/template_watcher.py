import importlib.util
import os
import queue
import re
import shlex
import sys
import threading
import time
import subprocess
import glob
import bibtexparser
import inspect

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".config", "template_watcher.toml")

# Vault root is determined relative to this script's location (scripts/ -> vault root)
VAULT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_SCRIPTS_DIR = os.path.join(VAULT_ROOT, "scripts", "template_scripts")
CITED_DOCS_DIR = os.path.join(VAULT_ROOT, "attachments", "cited-documents")

DEPLOY_SCRIPT = os.path.join(VAULT_ROOT, "../quartz/deploy.py")


# Regex: matches <!--_start: script.py [arg1 arg2 ...]-->...<!--_end-->
# Group 1: full start marker, Group 2: script + args, Group 3: block content, Group 4: end marker
TEMPLATE_RE = re.compile(
    r"(<!--_start:\s*(.+?)-->)([\s\S]*?)(<!--_end-->)",
    re.MULTILINE,
)

# Regex for frontmatter citation_key
CITATION_KEY_RE = re.compile(r"^citation_key:\s*(\S+)\s*$", re.MULTILINE)


# Global configuration cache
_CONFIG_CACHE = None

# Track files being written by the script to avoid self-triggering.
# Uses a time-based cooldown instead of a one-shot set because watchdog
# emits multiple filesystem events per single write operation.
_WRITE_COOLDOWN = {}  # {abspath: timestamp}
_COOLDOWN_LOCK = threading.Lock()
_COOLDOWN_SECONDS = 2.0  # Ignore events for this long after our own write

# Worker queue for sequential processing
_update_queue = queue.Queue()

def _worker_loop():
    while True:
        _update_queue.get()
        try:
            process_all_whitelisted()
            sync_all_citations()
            _trigger_deploy()
        except Exception as e:
            print(f"Error in update worker: {e}")
        finally:
            _update_queue.task_done()

threading.Thread(target=_worker_loop, daemon=True).start()

# Guard against concurrent deploy runs



def load_config() -> dict:
    """Reads .config/template_watcher.toml and returns the parsed config dict."""
    global _CONFIG_CACHE
    import tomllib
    if not os.path.exists(CONFIG_FILE):
        print(f"Warning: Config not found at {CONFIG_FILE}. No files will be processed.")
        _CONFIG_CACHE = {}
        return _CONFIG_CACHE

    try:
        with open(CONFIG_FILE, "rb") as f:
            _CONFIG_CACHE = tomllib.load(f)
    except Exception as e:
        print(f"Error loading config: {e}")
        _CONFIG_CACHE = {}

    return _CONFIG_CACHE


def get_config() -> dict:
    """Returns the cached config, loading it if necessary."""
    global _CONFIG_CACHE
    if _CONFIG_CACHE is None:
        return load_config()
    return _CONFIG_CACHE


def get_bib_path() -> str:
    """Gets the bibliography path from .config/zllm.toml or default."""
    zllm_config = os.path.join(VAULT_ROOT, ".config", "zllm.toml")
    if os.path.exists(zllm_config):
        import tomllib
        try:
            with open(zllm_config, "rb") as f:
                cfg = tomllib.load(f)
                path = cfg.get("paths", {}).get("bib_file", "~/ku_leuven_library.bib")
                return os.path.expanduser(path)
        except Exception:
            pass
    return os.path.expanduser("~/ku_leuven_library.bib")


def load_whitelist() -> set:
    """Returns the set of whitelisted absolute file paths from the TOML config."""
    cfg = get_config()
    entries = cfg.get("templates", {}).get("whitelist", [])
    result = set()
    for p in entries:
        p = p.strip()
        if not p:
            continue
            
        if not os.path.isabs(p):
            p = os.path.join(VAULT_ROOT, p)
            
        # Use glob to expand wildcard patterns (also works for direct paths)
        matches = glob.glob(p, recursive=True)
        for match in matches:
            if os.path.isfile(match):
                result.add(os.path.normpath(match))
                
    return result


def get_watch_directory() -> str:
    cfg = get_config()
    return cfg.get("watcher", {}).get("watch_directory", ".")


def get_debounce_seconds() -> float:
    cfg = get_config()
    return float(cfg.get("watcher", {}).get("debounce_seconds", 0.5))


def is_quartz_enabled() -> bool:
    """Checks if quartz deployment is enabled in the config."""
    cfg = get_config()
    return cfg.get("watcher", {}).get("enable_quartz", True)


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


def execute_template_script(script_path: str, args: list[str], caller_filepath: str | None = None, block_content: str | None = None) -> str:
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

        # Dynamically determine arguments supported by the render() function
        sig = inspect.signature(module.render)
        params = sig.parameters
        
        kwargs = {}
        # Only pass caller_filepath if it's in the signature or if the function takes **kwargs
        if "caller_filepath" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            kwargs["caller_filepath"] = caller_filepath
            
        # Only pass block_content if it's in the signature or if the function takes **kwargs
        if "block_content" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            kwargs["block_content"] = block_content

        result = module.render(*args, **kwargs)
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
        block_content = match.group(3)
        end_marker = match.group(4)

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

        output = execute_template_script(script_path, args, caller_filepath=filepath, block_content=block_content)
        return f"{start_marker}\n{output}\n{end_marker}"

    new_content = TEMPLATE_RE.sub(replacer, content)

    # Only write back if content changed to prevent infinite loops
    if new_content != content:
        abspath = os.path.abspath(filepath)
        with _COOLDOWN_LOCK:
            _WRITE_COOLDOWN[abspath] = time.time()
            
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(new_content)
            # Record the write timestamp AFTER successful write so the
            # cooldown window starts from the moment the OS emits events.
            with _COOLDOWN_LOCK:
                _WRITE_COOLDOWN[abspath] = time.time()
            print(f"Updated: {filepath}")
        except Exception as e:
            print(f"Error writing {filepath}: {e}")


def process_all_whitelisted():
    """Iterates through the whitelist and processes each file."""
    whitelist = load_whitelist()
    for filepath in whitelist:
        if os.path.exists(filepath):
            process_file(filepath)


def sync_all_citations():
    """Scans for citation_keys in frontmatter and symlinks files from the .bib library."""
    bib_path = get_bib_path()
    if not os.path.exists(bib_path):
        print(f"Warning: Bib file not found at {bib_path}. Skipping citation sync.")
        return

    print("Syncing citation links...")
    
    # 1. Parse Bib library to map key -> file
    key_to_file = {}
    try:
        library = bibtexparser.parse_file(bib_path)
        for entry in library.entries:
            # Entry objects have a 'fields' list in 2.x
            for field in entry.fields:
                if field.key == 'file':
                    # Sometimes Zotero exports multiple files separated by ;
                    file_path = field.value.split(';')[0].strip()
                    key_to_file[entry.key] = file_path
                    break
    except Exception as e:
        print(f"Error parsing bib file: {e}")
        return

    # 2. Ensure attachments/cited-documents exists
    os.makedirs(CITED_DOCS_DIR, exist_ok=True)

    # 3. Scan all markdown files in the vault (excluding ignored)
    # We use glob to find all .md files.
    md_files = glob.glob(os.path.join(VAULT_ROOT, "**", "*.md"), recursive=True)
    
    found_keys = {} # key -> list of md files (for debugging/info)

    for md_path in md_files:
        # Skip quartz, .git, etc. if they match but usually they are ignored by glob patterns
        if ".git" in md_path or ".obsidian" in md_path or "node_modules" in md_path:
            continue
            
        try:
            with open(md_path, "r", encoding="utf-8") as f:
                # Only read the first 1024 bytes for performance (frontmatter is at top)
                head = f.read(1024)
                match = CITATION_KEY_RE.search(head)
                if match:
                    key = match.group(1)
                    if key in key_to_file:
                        source_path = key_to_file[key]
                        if os.path.exists(source_path):
                            # Determine symlink name
                            ext = os.path.splitext(source_path)[1]
                            link_name = f"{key}{ext}"
                            link_path = os.path.join(CITED_DOCS_DIR, link_name)
                            
                            # Create symlink if it doesn't exist or points elsewhere
                            if not os.path.lexists(link_path):
                                os.symlink(source_path, link_path)
                                print(f"Created symlink: {link_name} -> {source_path}")
                            elif os.path.islink(link_path):
                                current_target = os.readlink(link_path)
                                if current_target != source_path:
                                    os.remove(link_path)
                                    os.symlink(source_path, link_path)
                                    print(f"Updated symlink: {link_name} -> {source_path}")
                        else:
                            print(f"Warning: File for {key} not found at {source_path}")
        except Exception as e:
            # print(f"Error processing {md_path} for citations: {e}")
            pass


class TemplateUpdateHandler(FileSystemEventHandler):
    """Handles file system events with a smart timer-based debouncer."""

    def __init__(self):
        super().__init__()
        self.timer = None

    def on_modified(self, event):
        self._handle_event(event)

    def on_created(self, event):
        self._handle_event(event)

    def on_deleted(self, event):
        self._handle_event(event)

    def on_moved(self, event):
        self._handle_event(event)

    def _handle_event(self, event):
        if event.is_directory:
            return

        abspath = os.path.abspath(event.src_path)

        # Only react to markdown and config file changes
        if not abspath.endswith(('.md', '.toml')):
            return

        # Check cooldown: ignore events for files we recently wrote ourselves
        with _COOLDOWN_LOCK:
            last_write = _WRITE_COOLDOWN.get(abspath)
            if last_write and (time.time() - last_write) < _COOLDOWN_SECONDS:
                return

        # Always reload config if the config file itself changed
        if abspath == os.path.abspath(CONFIG_FILE):
            print("Config file changed. Reloading...")
            load_config()
            # If config changed, we usually want to trigger an update anyway

        if self.timer:
            self.timer.cancel()

        self.timer = threading.Timer(get_debounce_seconds(), self.trigger_update)
        self.timer.start()

    def trigger_update(self):
        print("File changes settled. Queueing update...")
        if _update_queue.empty():
            _update_queue.put(True)


# Guard against concurrent deploy runs — stores the running process for cancellation
_deploy_lock = threading.Lock()
_deploy_process: subprocess.Popen | None = None


def _trigger_deploy():
    """Start a new deployment, cancelling any currently running one."""
    if not is_quartz_enabled():
        return
        
    global _deploy_process
    if not os.path.exists(DEPLOY_SCRIPT):
        return

    with _deploy_lock:
        if _deploy_process is not None and _deploy_process.poll() is None:
            print("New changes detected — cancelling current build...")
            _deploy_process.terminate()
            try:
                _deploy_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                _deploy_process.kill()
                _deploy_process.wait()
            print("Previous build cancelled.")

    def _run():
        global _deploy_process
        try:
            print(f"Starting Quartz deployment via {os.path.basename(DEPLOY_SCRIPT)}...")
            proc = subprocess.Popen(
                [sys.executable, DEPLOY_SCRIPT],
                cwd=os.path.dirname(DEPLOY_SCRIPT),
            )
            with _deploy_lock:
                _deploy_process = proc
            proc.wait()
            if proc.returncode == 0:
                print("Deployment completed successfully.")
            else:
                print(f"Deployment exited with code {proc.returncode}.")
        except Exception as e:
            print(f"Deployment failed: {e}")

    threading.Thread(target=_run, daemon=True).start()

if __name__ == "__main__":
    print("Running initial template processing...")
    process_all_whitelisted()
    sync_all_citations()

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
