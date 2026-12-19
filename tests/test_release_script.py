import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BASE = "1.4.0"  # the version the fixture pins; tests never use the repo's real version
NEXT = "1.5.0"
LOWER = "1.4.5"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    """A copy of the working files (tracked and new, not ignored) as a fresh repo on dev."""
    dest = tmp_path / "dd copy -- x"
    files = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--cached", "--others", "--exclude-standard"],
        capture_output=True, text=True, check=True).stdout.splitlines()
    for f in files:
        if (ROOT / f).is_file():
            (dest / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / f, dest / f)
    for name, pattern in (("pyproject.toml", r'(?m)^version = "[^"]+"'),
                          ("draftdown/__init__.py", r'(?m)^__version__ = "[^"]+"')):
        text = (dest / name).read_text()
        key = "version" if name == "pyproject.toml" else "__version__"
        (dest / name).write_text(re.sub(pattern, f'{key} = "{BASE}"', text, count=1))
    (dest / "CHANGELOG.md").write_text(f"# Changelog\n\n## {BASE} (2000-01-01)\n\nBase.\n")
    subprocess.run(["git", "init", "-q", "-b", "dev", str(dest)], check=True)
    git(dest, "config", "user.email", "t@example.org")
    git(dest, "config", "user.name", "T")
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", "start")
    return dest


def release(repo, *args):
    env = {**os.environ, "DRAFTDOWN_RELEASE_SKIP_TESTS": "1"}
    return subprocess.run([sys.executable, str(repo / "scripts" / "release"), *args],
                          cwd=repo, capture_output=True, text=True, env=env)


def test_release_refuses_off_dev(repo):
    git(repo, "checkout", "-q", "-b", "main")
    r = release(repo, NEXT)
    assert r.returncode != 0
    assert "releases are cut from dev" in r.stderr


def test_release_refuses_dirty_tree(repo):
    (repo / "stray.txt").write_text("x")
    r = release(repo, NEXT)
    assert r.returncode != 0
    assert "not clean" in r.stderr


def test_release_refuses_lower_version(repo):
    git(repo, "tag", "-a", f"v{NEXT}", "-m", f"release {NEXT}")
    r = release(repo, LOWER)
    assert r.returncode != 0
    assert f"{LOWER} is not after {NEXT}" in r.stderr


def test_release_dry_run_changes_nothing(repo):
    r = release(repo, "--dry-run", NEXT)
    assert r.returncode == 0, r.stderr
    assert NEXT in r.stdout
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "tag") == ""


def test_release_writes_version_changelog_tag(repo):
    git(repo, "tag", "-a", f"v{BASE}", "-m", f"release {BASE}")
    (repo / "new.txt").write_text("x")
    git(repo, "add", "new.txt")
    git(repo, "commit", "-q", "-m", "add the new thing")
    r = release(repo, NEXT)
    assert r.returncode == 0, r.stderr
    assert f'version = "{NEXT}"' in (repo / "pyproject.toml").read_text()
    assert f'__version__ = "{NEXT}"' in (repo / "draftdown" / "__init__.py").read_text()
    today = datetime.now(timezone.utc).date().isoformat()
    log = (repo / "CHANGELOG.md").read_text()
    assert log.startswith(f"# Changelog\n\n## {NEXT} (" + today + ")\n")
    assert "- add the new thing\n" in log
    assert "- start" not in log  # only commits since the last tag
    assert log.index(f"## {NEXT}") < log.index(f"## {BASE}")
    assert git(repo, "log", "-1", "--format=%s") == f"release {NEXT}"
    assert git(repo, "cat-file", "-t", f"v{NEXT}") == "tag"
    assert git(repo, "tag", "-l", "--format=%(contents:subject)", f"v{NEXT}") == f"release {NEXT}"
    assert git(repo, "rev-parse", "main") == git(repo, "rev-parse", "dev")
    assert git(repo, "status", "--porcelain") == ""
    assert f"git push origin main dev v{NEXT}" in r.stdout


def test_release_first_version_equals_current(repo):
    before = git(repo, "rev-parse", "HEAD")
    r = release(repo, BASE)
    assert r.returncode == 0, r.stderr
    assert f'version = "{BASE}"' in (repo / "pyproject.toml").read_text()
    assert (repo / "CHANGELOG.md").read_text().count(f"## {BASE}") == 1
    assert git(repo, "cat-file", "-t", f"v{BASE}") == "tag"
    assert git(repo, "rev-parse", "main") == git(repo, "rev-parse", "dev")
    assert git(repo, "status", "--porcelain") == ""
    assert re.fullmatch(r"[0-9a-f]{40}", before)
