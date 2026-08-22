# DraftDown — Standalone Package Design

**Date:** 2026-08-22
**Status:** design approved, implementation not started

## 1. Goal and Audience

`scripts/draftdown.py` becomes `draftdown`, an installable Python package published
to PyPI (name verified available 2026-08-22) for **academic writers who draft in
Markdown and build through Pandoc**.

The pitch: Markdown that knows the difference between _your prose_ and _your
apparatus_. Notes-to-self, revision marks and editorial comments live in the
source file, are excluded from the word count that matters, and are stripped or
styled on the way out — so one source file serves both the working draft and the
submitted document.

Two commitments follow from choosing external adoption over a reference dump:

- The Pandoc render path ships complete. A user must be able to go from `.md` to
  a styled PDF and `.docx` without assembling filters themselves.
- 1.0 carries a semver promise on the documented API.

## 2. Scope

**In scope.** The dialect parser and span classifier; the word-count engine with a
configurable counting policy; the eleven-rule linter; the render assets (Lua
filter, LaTeX style file, reference `.docx`); a `draftdown` CLI with `count`,
`lint` and `build`; migration of the fourteen in-vault consumers; the Palimpsest
dependency seam.

**Out of scope.** Configurable _syntax_ (§10). The KU Leuven title page, logos and
`titlepage-kuleuven.tex`. The git-revision-history appendix, `--supervisor`,
`--place-year`, `--no-abstract` and the hash-stamped output naming — all of which
stay in the per-project harnesses. Any Zettelkasten or `zk` coupling.

### 2.1 Phasing

This is more than one sitting's work. Five phases, each independently verifiable,
each leaving the vault in a working state:

| Phase | Delivers | Done when |
|---|---|---|
| **P1 — split** | §3 layout, §4 `Document`, wrappers | `test_draftdown_pipeline.py` passes with only import lines changed |
| **P2 — policy** | §5 `CountPolicy`, `Section.count` | `JOURNAL`/`EVERYTHING` reproduce today's tuple exactly |
| **P3 — lint** | §6 rules moved, `lint_draft.py` ×4 deleted | `draftdown lint` reproduces each project's current output |
| **P4 — render** | §7 assets, incl. the authored `reference.docx`, `build` CLI | golden-file tests pass; all six docx styles resolve |
| **P5 — seam** | §8 public names, `SEMANTIC_VERSION`, `origin-v6` | Palimpsest's suite green; vault replays once |

P1–P2 are pure refactor with no behaviour change and can land before any decision
about publishing is final. P4 contains the only genuinely new authorship
(`reference.docx`). P5 is last because it is the only cache-invalidating step.

## 3. Package Layout

`draftdown.py` is 990 lines spanning five distinct responsibilities. It is split
along those seams, and `__init__.py` re-exports the full public surface so the
flat import style every current consumer uses keeps working.

```
draftdown/
├── __init__.py      # public API; re-exports everything below
├── dialect.py       # the RE_* syntax constants — public, documented, versioned
├── spans.py         # ProseSpan, classify_prose_spans, region finders, WORD_RE
├── counting.py      # compute_breakdown, CountPolicy, count
├── document.py      # Document (primary API), Section
├── transform.py     # transform_criticmarkup, prepare_for_pandoc, strip_*
├── lint/
│   ├── __init__.py  # lint(), Diagnostic, Severity
│   └── rules.py     # the eleven rules, rule-registry decorator
├── render/
│   ├── __init__.py  # build(), Profile
│   └── assets/
│       ├── div-to-env.lua
│       ├── draftdown.sty
│       └── reference.docx
└── cli.py           # count · lint · build
```

The split is conservative: functions move, they do not change. The existing
`tests/test_draftdown_pipeline.py` must pass against the reassembled package with
import lines changed and nothing else. That test is the contract for the split.

## 4. The `Document` API

The primary entry point becomes an object rather than fifteen module-level
functions:

```python
import draftdown

doc = draftdown.parse(text)

doc.text          # original source, byte-identical
doc.body          # source with frontmatter removed
doc.spans         # Tuple[ProseSpan, ...] — offset-preserving classification
doc.breakdown     # Dict[str, int] — disjoint per-bucket word counts
doc.sections      # Section tree
doc.count(policy=draftdown.JOURNAL)   # int
doc.lint()        # List[Diagnostic]
doc.render(profile=draftdown.ANNOTATED)  # str, ready for Pandoc
```

**Why an object.** §10 defers configurable syntax to 2.0. With a `Document`, that
addition is `parse(text, dialect=...)` — one new keyword on one constructor.
Threading `dialect=` through fifteen module-level functions later would be exactly
the breaking change the deferral exists to avoid. The object is what makes the
deferral honest rather than a postponed break.

Every existing module-level function is retained as a thin wrapper and documented
as supported in 1.x. Nothing in the vault has to change on day one.

**Name collision.** `lint_draft.py` already defines a `Document` — a lint-specific
parsed view (line array, fence table, prose stream). It also re-implements
frontmatter detection and fence scanning that `draftdown` already does. That class
is folded into the core `Document` as lazily-computed internals; the duplicate
scanners are deleted. This consolidation is part of the work, not a follow-up.

## 5. Counting Policy

Today `count_words` hardcodes `body + proper_footnotes` as the primary total.
That is a real editorial policy and a good default, but it is wrong for anyone
whose word band excludes footnotes.

```python
@dataclass(frozen=True)
class CountPolicy:
    counted: frozenset[str]      # COUNT_BUCKETS names totalled
    count_headings: bool = True

JOURNAL    = CountPolicy(frozenset({"body", "proper_footnotes"}))  # default
BODY_ONLY  = CountPolicy(frozenset({"body"}))
EVERYTHING = CountPolicy(COUNT_BUCKETS)
```

**Two bucket vocabularies exist and must not be conflated.** This is pre-existing
and easy to trip over:

| | Names | Where |
|---|---|---|
| `COUNT_BUCKETS` | `body`, `proper_footnotes`, `inline_footnotes`, `draftnotes`, `keepnotes` | `compute_breakdown` keys — _plural_ |
| `SPAN_BUCKETS` | `body`, `proper_footnote`, `draftnote`, `keepnote`, `apparatus` | `ProseSpan.bucket` — _singular_, plus `apparatus`, which has no counting counterpart |

`CountPolicy.counted` names `COUNT_BUCKETS` members only, and validates against
that set on construction so a singular typo fails loudly rather than silently
counting zero.

The two are deliberately **not** unified in 1.0. The singular span names are
load-bearing downstream — Palimpsest's `PROSE_BUCKETS` is
`frozenset(("body", "proper_footnote"))` — so renaming them is a semantic change
to attribution, not a tidy-up. Both sets are exported as documented constants;
unification is a 2.0 question if it is ever worth the churn.

`doc.count(policy)` sums the buckets the policy names. `count_words(text)` stays,
returning the `(filtered, unfiltered)` tuple it returns today, implemented as
`JOURNAL` and `EVERYTHING`.

**`Section` is affected.** Its `own_word_count` / `total_word_count` properties
hardcode the same policy through `count_words(...)[0]`. They gain
`Section.count(policy, recursive=True)`, and the four existing properties remain
as `JOURNAL`-bound aliases.

**Placement is deliberate.** Policy operates strictly _above_
`classify_prose_spans`: classification assigns buckets, policy decides which
buckets total. Nothing in §8 sees a policy. This is what keeps configurability
from reaching Palimpsest's attribution semantics.

## 6. Lint

The eleven rules in `lint_draft.py` are already general — every one checks dialect
validity (unclosed fences, CriticMarkup balance, footnote-in-footnote, backticks
inside block notes, stray space before punctuation), none reference any paper.
They move in unchanged, keeping the `@rule` registry decorator and the frozen
`Diagnostic` with its stable `code` identifiers.

`Diagnostic.source` changes from `"draftlint"` to `"draftdown"`. The terminal
colour helpers (`supports_color`, `_style`) move to `cli.py`; the library returns
data and never formats.

## 7. Render Assets and the CLI

### 7.1 Assets

- **`div-to-env.lua`** — ships as-is. Byte-identical across three of four
  projects; the Research Paper variant is diffed and the union taken.
- **`draftdown.sty`** — extracted from `template_*-draft1.tex:154–235`: the
  `draftnote` / `keepnote` tcolorboxes, the D-counter with `\draftfootnote` and
  `\draftinline`, and the four `\critic*` commands. That block has no KU Leuven
  entanglement. It becomes a documented LaTeX package users `\usepackage`.
- **`reference.docx`** — **must be authored, not copied.** The current file
  defines only `Keepnote` of the six custom styles the filter assigns; `Draftnote`,
  `DraftnoteFootnote`, `CriticInsertion`, `CriticDeletion`, `CriticHighlight` and
  `CriticComment` are all absent, so Pandoc silently drops the styling and docx
  draftnotes render as ordinary text. _This also fixes a live bug in the vault's
  own docx builds._

  Construction, so the asset is reproducible rather than a binary someone once
  clicked together: start from `pandoc --print-default-data-file reference.docx`,
  unzip it, add the six `<w:style>` definitions to `word/styles.xml` by hand
  (paragraph styles for `Draftnote`/`Keepnote`, character styles for the four
  `Critic*` and `DraftnoteFootnote`), blank `docProps/core.xml`, and re-zip. The
  edit script is checked into the repo next to the asset so the `.docx` can be
  regenerated from a stock Pandoc default at any time. The current
  `reference_repaper.docx` is **not** the starting point — it carries
  `dc:title "The Matter of Cyber-time"` and the author's name in its metadata.

### 7.2 CLI

```
draftdown count <file> [--policy journal|body|all] [--toc] [--json]
draftdown lint  <file> [--json]
draftdown build <file> [--profile annotated|clean|final]
                       [--format pdf|docx|md] [-o OUT]
                       [--no-blocknotes] [--no-inlinenotes] [--accept-changes]
                       [--no-lint] [--csl CSL] [--bibliography BIB]
```

Profiles are named compositions of four independent transforms — strip block
notes, strip inline notes, accept CriticMarkup, suppress draft furniture:

| Profile | Block notes | Inline notes | CriticMarkup | Use |
|---|---|---|---|---|
| `annotated` | rendered as boxes | rendered as D-footnotes | rendered coloured | working draft |
| `clean` | stripped | stripped | accepted | sharing with a reader |
| `final` | stripped | stripped | accepted | submission |

`clean` and `final` differ only in draft furniture (timestamps in the running
header), which is why both exist. Individual flags override the profile, so the
profile is a preset and never a separate code path.

`build` shells out to `pandoc`; it is not a pip dependency. Missing `pandoc`
produces a clear actionable error, and `build` lints first unless `--no-lint`.

## 8. The Palimpsest Seam

Palimpsest touches DraftDown in two places, both of which break when DraftDown
becomes an installed package.

**`tokenizer.py:11`** — `from draftdown import _WORD_RE, _fenced_regions,
classify_prose_spans`. Two of three are private. They are promoted to public names
in `spans.py`: `WORD_RE` and `fenced_regions`. The private aliases remain in 1.x
so the import keeps working during migration.

**`store.py:70`** — `_hashed_sources()` includes `package.parent / "draftdown.py"`
as a filesystem sibling and hashes its bytes. Once DraftDown is pip-installed that
path does not exist. Hashing bytes is also too sensitive: a docstring fix in
DraftDown would evict every cache and force a full replay.

DraftDown declares:

```python
SEMANTIC_VERSION = "1"   # bumped only when classification output can change
```

`_hashed_sources()` drops the DraftDown path; `build_cache_key` folds
`draftdown.SEMANTIC_VERSION` into the key alongside `ENGINE_VERSION`. The
constant's contract is documented in DraftDown's own README as a stability
promise to downstream analysis tools, not an internal detail.

**This is a cache-invalidating change.** Palimpsest bumps to `origin-v6` in the
same commit, and the vault replays once. (`origin-v5` is already in use — it was
taken by the apparatus-transparency change.)

**Constraint carried into 2.0 (§10):** if a `Dialect` object ever becomes
configurable, its identity must enter `build_cache_key` too, or two users with the
same document and different dialects get silently divergent attribution from a
cache that cannot tell them apart.

## 9. Migration

Fourteen consumers, all currently reaching DraftDown via
`sys.path.insert(0, SCRIPTS_DIR)`.

1. **Install.** `pip install -e` the package into the `scripts/` venv and each
   project's environment.
2. **In-vault library consumers** — `wordcount_toc.py`, `zettel_lsp.py`,
   `winston_scanner.py`, `attribution/tokenizer.py`: delete the `sys.path` hack,
   import normally. `zettel_lsp.py:41` additionally inserts the _Research Paper
   drafts directory_ into `sys.path`, so the LSP currently depends on one specific
   paper's folder existing; that line is deleted outright.
3. **`lint_draft.py` × 4** — deleted. Replaced by `draftdown lint`. Any
   project-specific rule found during migration is upstreamed as a general rule or
   dropped; no per-project linter survives.
4. **`generate_draft.py` × 4 and `build_exam.py`** — reduced to thin wrappers that
   call `draftdown.render.build()` and add only their own KU Leuven title page,
   git-history appendix and output naming. The four copies currently differ in all
   four hashes; the shared 80% is exactly what moves into the package.

Migration order is deliberate: library consumers first (cheap, proves the import
surface), then the linter (proves the rules generalize), then the builders (the
real test of the profile model), then Palimpsest last with its version bump.

## 10. Deferred: Configurable Syntax

1.0 ships a **fixed dialect**. The `RE_*` constants are public and documented, but
the syntax is a specification users conform to, not a configuration.

Deferred to a possible 2.0: a `Dialect` object making note fences, bucket names
and the inline `?` comment marker user-definable. Deferred rather than rejected,
on the reasoning that there is no evidence yet about what adopters want to change,
and the counting policy (§5) is the knob the target audience actually needs.

The 1.0 design constraint that keeps this open: all syntax constants are read
through `dialect.py`, never inlined at call sites, so 2.0 is
`parse(text, dialect=...)` plus threading one object — not a rewrite.

## 11. Testing

- **Split fidelity.** `test_draftdown_pipeline.py` and `test_wordcount_toc.py`
  move in and must pass with only import lines changed. Non-negotiable gate on §3.
- **Policy.** New tests that `JOURNAL` reproduces today's `count_words()[0]`
  exactly, `EVERYTHING` reproduces `[1]`, and bucket sums stay disjoint.
- **Lint.** Existing rule tests move in; each rule keeps a positive and negative
  fixture.
- **Render.** Golden-file tests: fixture `.md` → `.tex` and `.docx` via the shipped
  assets, compared against checked-in expectations. Skipped with a clear message
  when `pandoc` is absent. Includes an explicit assertion that all six docx custom
  styles resolve — the regression test for §7.1.
- **Palimpsest.** Its full suite passes against the installed package before the
  vault replays.

## 12. Packaging

- **Name:** `draftdown` (PyPI, available).
- **Dependencies:** none. Pure stdlib — `re`, `dataclasses`, `typing`. Pandoc is
  an external binary. This is a selling point and worth protecting.
- **Python:** `>=3.10` (the `X | None` syntax already in use). Note the vault's
  `pyproject.toml` pins `>=3.14`; the package must not inherit that.
- **Assets:** shipped as package data, resolved via `importlib.resources` so
  `draftdown.render.asset_path("draftdown.sty")` works from an installed wheel.
- **Repo:** extracted with `git filter-repo` over `scripts/draftdown.py`,
  `scripts/wordcount_toc.py`, the lint/render sources and their tests, preserving
  history. The 15 tracked `__pycache__`/`.coverage` artifacts are stripped in the
  same pass.

## 13. Open Decisions

1. **Licence** — not chosen. MIT is the low-friction default for a
   zero-dependency library meant for adoption.
2. **`prepare_for_pandoc` naming** — becomes `Document.render(profile=...)`; the
   old name stays as a wrapper. Confirm the wrapper is worth keeping past 1.0.
3. **Docs hosting** — the existing `scripts/docs/grammar-tools.html` covers the
   Helix/CriticMarkup workflow and overlaps the README. Decide whether it becomes
   the package's documentation site or stays vault-local.
