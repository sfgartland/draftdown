# `public/` Boundary and Publishing Design

**Date:** 2026-08-22
**Status:** approved; implements alongside the DraftDown package design
**Related:** `2026-08-22-draftdown-package-design.md`

## 1. Goal

Give `scripts/` a mechanically enforced boundary between code that may be
published and code that may not, so extracting a public repo is a routine
operation rather than an audit each time.

Two rules, in one direction:

1. Anything under `scripts/public/` may import stdlib, its own declared
   dependencies, and other `public/` packages — nothing else.
2. Anything outside `public/` may import freely from `public/`.

The asymmetry is the point: private code depends on public code, never the
reverse, so a public package is always extractable without dragging vault code
behind it.

## 2. Why Now

Both intended inhabitants already satisfy the rule, verified 2026-08-22:

- `draftdown` imports **only stdlib** (`re`, `dataclasses`, `functools`, `typing`).
- `attribution` imports only `draftdown` plus `watchdog`, `sacrebleu` and `gi`.
  No `zk_utils`, no vault paths, no `zk` coupling.

Introducing an invariant at the moment it already holds is the cheap moment. The
guard cannot fail on day one; it exists to prevent drift, not to force a cleanup.

## 3. Layout

`scripts/public/<package>/` is a **well-formed repository root**, so the subtree
prefix maps onto something publishable without rearrangement:

```
scripts/public/
├── README.md                    # states the boundary rule
├── publish.sh                   # subtree split + push, one package per call
├── draftdown/                   # ← subtree prefix; becomes the public repo root
│   ├── pyproject.toml
│   ├── README.md
│   ├── LICENSE                  # MIT
│   ├── draftdown/               # the importable package
│   │   ├── __init__.py
│   │   ├── dialect.py
│   │   ├── transform.py
│   │   ├── counting.py
│   │   ├── spans.py
│   │   └── document.py
│   └── tests/
│       ├── test_draftdown_pipeline.py
│       ├── test_draftdown_package.py
│       ├── test_draftdown_document.py
│       └── test_draftdown_policy.py
└── (palimpsest/ — a later phase)
```

Flat layout, not `src/`: one less level of indirection, and `import draftdown`
works by placing a single directory on the path.

**Tests move with the package.** A published repo without its tests is a poor
repo, and DraftDown's suite is its best documentation. `test_wordcount_toc.py`
stays behind — `wordcount_toc.py` is a vault CLI, not part of the package.

## 4. The Boundary Guard

A pytest test at `scripts/tests/test_public_boundary.py`. It walks every
`.py` file under `scripts/public/`, parses the AST, collects each imported
top-level module, and asserts membership in an allowlist of:

- the standard library (`sys.stdlib_module_names`);
- the package's **own declared dependencies**, read from its `pyproject.toml`;
- other packages under `public/`;
- the package's own internal modules.

**The allowlist is derived, never written.** This is the whole design. Because
permitted third-party imports come from the package's own
`[project].dependencies`, the boundary test and the package metadata cannot
disagree — there is one source of truth, so the rule cannot rot as files are
added. Declaring a new dependency in `pyproject.toml` is what grants permission
to import it, which is also exactly what a downstream `pip install` enforces.

Chosen over `import-linter` (a dev dependency, and a second place to declare the
same facts) and over `ruff`'s `banned-api` (which needs every private module
enumerated, a list that rots on the next new file).

The guard is itself tested: a fixture package that imports something forbidden
must make it fail. A guard that cannot fail is decoration.

## 5. Consumer Wiring

DraftDown is installed editable into the `scripts/` venv and declared a path
dependency in `scripts/pyproject.toml`, so `import draftdown` resolves with no
`sys.path` manipulation — and every test run exercises the real packaging.

Two compatibility measures during the transition:

- `scripts/tests/conftest.py` also appends `scripts/public/draftdown` to
  `sys.path`, so the suite passes whether or not the editable install has run.
- The four `generate_draft.py` copies, three `lint_draft.py` variants,
  `build_exam.py`, `zettel_lsp.py` and `winston_scanner.py` keep their existing
  `sys.path.insert` calls, retargeted one directory deeper. A one-line edit
  each, not a rewrite.

`attribution/store.py` resolves DraftDown's sources for its cache digest and
must follow the move (see §8 of the DraftDown design). Its lookup becomes
location-tolerant rather than hard-coded to one path.

## 6. Publishing

```bash
git subtree split --prefix=scripts/public/draftdown -b draftdown-publish
git push git@github.com:sfgartland/draftdown.git draftdown-publish:main
```

Wrapped in `scripts/public/publish.sh <package>` so the prefix cannot be
mistyped and later publishes are one command. `git subtree` is used rather than
`filter-repo` because publication is ongoing, not a one-off dump.

**History starts at the move.** `subtree split` only sees commits touching the
prefix, so the seventeen commits that predate the move stay in the vault. This
is deliberate: their messages are clean, so nothing is being hidden, but a
public repo opening at "initial public release" is simpler and the vault retains
full provenance. Carrying them across would need a one-off `git filter-repo`
pass following the rename; that option remains open and is not foreclosed by
anything here.

**Commit messages become public.** Every future commit touching
`scripts/public/**` will appear verbatim in the published repo. This is worth
remembering when writing them — it is the one ongoing leak channel the boundary
does not cover, because the boundary governs imports, not prose.

## 7. Out of Scope

Palimpsest does not move yet: it needs the `SEMANTIC_VERSION` seam (P5 of the
DraftDown design) before it can be extracted cleanly. No lint or render work
happens here. This change is the boundary and the pipeline, nothing else.
