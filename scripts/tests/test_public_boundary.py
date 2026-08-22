"""The public/ boundary: what may be published must not depend on what may not.

One rule, in one direction. A package under scripts/public/ may import the
standard library, the dependencies it declares in its own pyproject.toml, and
other public/ packages. Code outside public/ may import from public/ freely.

The allowlist is *derived* from each package's declared dependencies rather
than written down here. That is deliberate: it means this test and the
packaging metadata cannot disagree, so the boundary cannot rot as files are
added. Declaring a dependency is what grants permission to import it -- which
is also what a downstream `pip install` will enforce.
"""
import ast
import sys
import tomllib
from pathlib import Path

import pytest

PUBLIC_ROOT = Path(__file__).resolve().parents[1] / "public"
STDLIB = set(sys.stdlib_module_names)


def public_packages():
    """Every directory under public/ holding a pyproject.toml."""
    if not PUBLIC_ROOT.is_dir():
        return []
    return sorted(p.parent for p in PUBLIC_ROOT.glob("*/pyproject.toml"))


def _normalize(requirement):
    """'watchdog>=6.0.0' -> 'watchdog'; 'ruamel.yaml' -> 'ruamel'."""
    for separator in ("[", ">", "<", "=", "!", "~", ";", " "):
        requirement = requirement.split(separator)[0]
    return requirement.strip().replace("-", "_").split(".")[0]


def declared_dependencies(package_dir):
    data = tomllib.loads((package_dir / "pyproject.toml").read_text("utf-8"))
    project = data.get("project", {})
    requirements = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        requirements.extend(extra)
    return {_normalize(r) for r in requirements if _normalize(r)}


def imported_modules(path):
    """Top-level module names imported by one file, with their line numbers."""
    tree = ast.parse(path.read_text("utf-8"), filename=str(path))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((alias.name.split(".")[0], node.lineno))
        elif isinstance(node, ast.ImportFrom):
            # A relative import (level > 0) never leaves the package.
            if node.level == 0 and node.module:
                found.append((node.module.split(".")[0], node.lineno))
    return found


def _allowed_for(package_dir):
    own = {package_dir.name}
    own |= {p.name for p in package_dir.iterdir() if p.is_dir()}
    siblings = {p.name for p in public_packages()}
    return STDLIB | declared_dependencies(package_dir) | own | siblings


def _violations_in(package_dir):
    allowed = _allowed_for(package_dir)
    violations = []
    for source in sorted(package_dir.rglob("*.py")):
        for module, lineno in imported_modules(source):
            if module not in allowed:
                relative = source.relative_to(package_dir.parent)
                violations.append(f"{relative}:{lineno} imports {module!r}")
    return violations


@pytest.mark.parametrize(
    "package_dir", public_packages(), ids=lambda p: p.name
)
def test_public_package_imports_nothing_private(package_dir):
    violations = _violations_in(package_dir)
    assert violations == [], (
        f"{package_dir.name} reaches outside the public boundary:\n  "
        + "\n  ".join(violations)
        + "\n\nEither the import is wrong, or the dependency belongs in "
        f"{package_dir.name}/pyproject.toml."
    )


def test_there_is_at_least_one_public_package():
    """Guards against the parametrised test silently passing on an empty set."""
    assert public_packages(), "no packages found under scripts/public/"


def test_the_guard_actually_catches_a_violation(tmp_path):
    """A guard that cannot fail is decoration."""
    fake = tmp_path / "public" / "offender"
    (fake / "offender").mkdir(parents=True)
    (fake / "pyproject.toml").write_text(
        '[project]\nname = "offender"\ndependencies = []\n', encoding="utf-8"
    )
    (fake / "offender" / "__init__.py").write_text(
        "import zk_utils\n", encoding="utf-8"
    )
    violations = _violations_in(fake)
    assert len(violations) == 1
    assert "zk_utils" in violations[0]


def test_the_guard_permits_a_declared_dependency(tmp_path):
    fake = tmp_path / "public" / "wellbehaved"
    (fake / "wellbehaved").mkdir(parents=True)
    (fake / "pyproject.toml").write_text(
        '[project]\nname = "wellbehaved"\ndependencies = ["watchdog>=6.0.0"]\n',
        encoding="utf-8",
    )
    (fake / "wellbehaved" / "__init__.py").write_text(
        "import watchdog\nimport json\n", encoding="utf-8"
    )
    assert _violations_in(fake) == []
