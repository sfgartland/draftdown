#!/usr/bin/env bash
# Publish a package under scripts/public/ to its own repository.
#
#   ./publish.sh draftdown [remote-url]
#
# Uses git subtree so publication is repeatable: later runs push only what
# changed. Commit messages touching the package travel with it.
set -euo pipefail

PACKAGE="${1:?usage: publish.sh <package> [remote-url]}"
REMOTE="${2:-git@github.com:sfgartland/${PACKAGE}.git}"

REPO_ROOT="$(git rev-parse --show-toplevel)"
PREFIX="scripts/public/${PACKAGE}"

if [ ! -d "${REPO_ROOT}/${PREFIX}" ]; then
    echo "error: no package at ${PREFIX}" >&2
    exit 1
fi

cd "${REPO_ROOT}"

if [ -n "$(git status --porcelain -- "${PREFIX}")" ]; then
    echo "error: ${PREFIX} has uncommitted changes; commit them first" >&2
    exit 1
fi

BRANCH="publish/${PACKAGE}"
git subtree split --prefix="${PREFIX}" -b "${BRANCH}"
git push "${REMOTE}" "${BRANCH}:main"
git branch -D "${BRANCH}"

echo "published ${PREFIX} -> ${REMOTE} (main)"
