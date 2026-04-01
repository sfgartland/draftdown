# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Repo Is

A personal Zettelkasten (knowledge management system) for a philosophy MA student at KU Leuven. It combines:
- **`zk`** (the CLI notebook tool) for note management, linking, and search
- **Python scripts** in `scripts/` for creating and enriching notes
- **Markdown notes** organized into `main/` (zettels), `sources/` (literature/lecture notes), `projects/`, and `inbox/`

The `index.md` at root is a live dashboard — its `<!--_start: script_name.py -->` blocks are auto-populated by scripts. Do not edit between `_start`/`_end` sentinels manually.

---

## Navigating the Vault

### The `zk` tool — primary navigation interface

`zk` understands the notebook's link graph and metadata. Always prefer it over plain filesystem tools when doing structured queries.

**Vault snapshot — run these to orient yourself quickly:**
```bash
zk tag list                                    # all tags with note counts
zk list --format oneline --sort modified-      # recently touched notes
zk list sources/ --format oneline --sort modified- --limit 20   # recent source notes
zk list main/ --format "{{path}} | {{title}}"  # all permanent zettels (currently ~9)
zk list --orphan --format oneline              # notes not linked from anywhere
```

**Filter by note type/subtype (via `--metadata`):**
```bash
zk list --metadata "subtype=book"       # 53 book reading notes
zk list --metadata "subtype=lecture"    # 46 lecture notes
zk list --metadata "subtype=seminar"    # 15 seminar notes
zk list --metadata "subtype=author"     # 29 author entity notes (in sources/authors/)
```

**Search by tag:**
```bash
zk list --tag "philosophy/phenomenology"
zk list --tag "research-paper"           # notes tagged for the MA paper
zk list --tag "followup"                 # 26 unresolved follow-up items
zk list --tag "todo"                     # 23 open todos
```

**Navigate the link graph:**
```bash
# What links to this note?
zk list --link-to sources/@Stiegler-1994-technics-and-time-1.md --format oneline

# What does this note link to?
zk list --linked-by projects/Research\ Paper/overview-research-paper.md --format oneline

# What notes might be related (shared links)?
zk list --related sources/@Stiegler-1994-technics-and-time-1.md --format oneline

# Notes whose title is mentioned (by text) in a given note:
zk list --mentioned-by sources/@Stiegler-1994-technics-and-time-1.md --format oneline

# Notes that mention the title of a given note (text search across vault):
zk list --mention sources/@Stiegler-1994-technics-and-time-1.md --format oneline
```

**Date filtering:**
```bash
zk list --modified-after "last week" --format oneline sources/
zk list --created-after "2026-01-01" --format oneline
```

**Interactive fzf selection (opens editor on pick):**
```bash
zk edit --interactive            # fuzzy-search all notes and open
zk edit --interactive sources/   # fuzzy-search within sources/
```

**See the link structure of a directory or tag set:**
```bash
zk tree projects/Research\ Paper/         # link graph of all notes in a project folder
zk tree --tag "research-paper"            # link graph for a tag set (oneline is compact)
zk tree main/                             # see how zettels link to each other
zk tree --depth 1 sources/@Stiegler-1994-technics-and-time-1.md  # one hop from a note
```
`zk tree` shows parent → child link relationships with optional link descriptions (the text next to a `[[link]]` in the source note). Use it to understand *how* notes are connected without reading their content.

**Read a connected subgraph of notes in one shot (`retrieve`):**
```bash
# Dump full content of a note plus everything it links to (depth 1)
zk retrieve projects/Research\ Paper/overview-research-paper.md -d 1

# Read all notes tagged research-paper and their direct children
zk retrieve --tag "research-paper" -d 1

# Read a source note and all notes that link back to it
zk retrieve --link-to sources/@Stiegler-1994-technics-and-time-1.md -d 1
```
`zk retrieve` is the most efficient way for an LLM to read multiple connected notes — it dumps full note content in link-tree order, so you get a project overview + all its linked notes in a single command rather than reading files one by one. The `-d` (depth) flag controls how many hops to follow; `0` means only the matched notes themselves, `1` includes their direct children.

**Useful configured aliases** (from `.zk/config.toml`):
```bash
zk ls                  # alias for zk list
zk editlast            # open the most recently modified note
zk recent              # interactively edit notes created in the last two weeks
zk wc [path]           # list notes by word count
zk a [prompt]          # launch the zllm conversational AI (zk + LLM)
zk nlit                # new literature note (calls scripts/nlit.py)
zk nlec                # new lecture note (calls scripts/nlecture.py)
zk nauthor             # create/open an author entity note
zk ncirc               # new reading circle note
zk nmain <title>       # new permanent zettel in main/
```

**Get structured output for scripting:**
```bash
zk list --format jsonl sources/ | head -1   # JSONL (one JSON object per line per note)
# Available template vars: {{path}}, {{title}}, {{tags}}, {{word-count}},
#   {{metadata.<field>}}, {{link}}, {{lead}}, {{body}}, {{created}}, {{modified}}
```

---

### `fd` — filesystem search

Use `fd` for file-pattern searches that don't need the link graph.

```bash
fd --glob "*.md" sources/ --exclude "authors"   # all source reading notes (119 files)
fd --glob "*.md" main/                           # all permanent zettels (9 files)
fd "stiegler" sources/ -t f                      # files with "stiegler" in the filename
fd --glob "*.md" sources/ --changed-within 7d    # files modified in the last week
fd --glob "*.md" inbox/                          # inbox items pending processing
```

---

### `rg` — content search

Use `rg` when you need to search *inside* notes — for concepts, inline todos, missing metadata, etc.

```bash
# Concept search across all source notes
rg "tertiary retention|grammatization" sources/ --glob "*.md" -l

# Find all inline todos and followups across vault
rg "#todo" sources/ --glob "*.md" -l
rg "#followup" sources/ --glob "*.md" --no-heading -n | head -30

# Find notes missing a description (needs AI enrichment via nmeta.py)
rg "^description: ?$" sources/ --glob "*.md" -l

# Find all wikilinks to a specific author or concept
rg "\[\[Bernard Stiegler\]\]" --glob "*.md" -l

# Trace where a citation key is used
rg "Stiegler-1994" --glob "*.md" -l

# Count subtype distribution across sources/
rg "^subtype:" sources/ --glob "*.md" --no-heading -h | sort | uniq -c | sort -rn
```

---

### Combining tools

```bash
# Open all notes tagged #followup in editor
zk edit --tag "followup" --interactive

# Find notes about temporality modified this year, open interactively
zk edit --tag "philosophy/temporality" --modified-after "2026-01-01" --interactive

# Word count of all research paper notes
zk wc projects/Research\ Paper/

# Pipe zk paths to git log (shows history of matched notes)
zk list --format path --delimiter0 --quiet sources/ | xargs -0 git log --oneline --
```

---

## Running Scripts

All scripts run from within the `scripts/` directory using the venv:

```bash
cd scripts/
source .venv/bin/activate
python nlit.py              # new literature note (interactive, pulls from Zotero BibTeX)
python nlecture.py          # new lecture/seminar/conference note
python nauthor.py           # create or open an author entity note
python ncirc.py             # new reading circle note
python nmeta.py <file.md>   # AI metadata enrichment (description + mentioned_thinkers)
python process_handnotes.py # OCR + AI processing of handwritten photos from inbox/handnotes/
python zllm.py              # conversational LLM with zk tool access
pytest                      # run tests
```

Scripts with interactive fzf prompts **hang if run non-interactively**. Use CLI flags to bypass: `--title`, `--author`, `--key`, `--no-edit`, `--dry-run`.

---

## Environment & Config

- **API keys**: `_Zettlekasten/.env` — key used: `OPENROUTER_API_KEY`
- **AI model**: `.config/zllm.toml` under `[ai] model = "..."` — both `zllm.py` and `nmeta.py` route through OpenRouter using the OpenAI SDK interface
- **Zotero BibTeX**: scripts expect `~/ku_leuven_library.bib`
- **`ZK_BINARY`**: defaults to `"zk"`, overridable via env var
- **`ZK_ROOT`**: hardcoded in `zk_utils.py` as `~/Study/_Zettlekasten` — the actual filesystem path may differ (e.g., Windows mount at `~/windows/Users/sfgar/Documents/Study/_Zettlekasten`); a symlink at `~/Study/_Zettlekasten` must exist for scripts to work

---

## Architecture

### Vault Structure

```
_Zettlekasten/
├── index.md              # live dashboard (auto-populated sections)
├── main/                 # permanent zettels (~9 notes — this layer is intentionally sparse)
├── sources/              # all reading/lecture notes (~119 books, 46 lectures, 15 seminars)
│   └── authors/          # author entity notes (29), linked from mentioned_thinkers
├── inbox/
│   └── handnotes/        # photos of handwritten notes → processed by process_handnotes.py
├── projects/
│   ├── Research Paper/   # MA thesis work (overview, drafts, bibliography, literature notes)
│   ├── ReSem -- Kants early reception/
│   ├── Lecture Course -- Continental Philosophy Caminada/
│   └── _Archive/         # completed/old projects
├── admin/                # KU Leuven schedules (ICS, CSV)
├── logs/                 # daily log notes (sparse, single entry)
├── scripts/              # Python tooling (has its own .venv)
├── attachments/          # PDFs, handwritten note images
└── .zk/                  # zk notebook config and templates
    ├── config.toml       # notebook config, aliases, group definitions
    └── templates/        # literature.md, lecture.md, author.md, main.md, default.md
```

### Note Types and Templates

| Template | Type / Subtype | Created by |
|---|---|---|
| `literature.md` | `source / book` | `nlit.py` |
| `lecture.md` | `source / lecture\|seminar\|conference\|reading-circle` | `nlecture.py`, `ncirc.py` |
| `author.md` | `entity / author` | `nauthor.py` |
| `main.md` | `zettel` | `zk nmain <title>` |
| `default.md` | generic | fallback |

All notes use YAML frontmatter. Key fields: `id` (timestamp), `type`, `subtype`, `tags` (quoted `#`-prefixed strings in `[]`), `mentioned_thinkers` (block list of wikilinks), `status`, `upstream`.

### Source Note Filename Convention

```
sources/@AuthorLast-Year-slug-title.md
```
The `@` prefix is required by the `[group."sources"]` config in `.zk/config.toml`.

### Key Scripts

- **`zk_utils.py`**: shared utilities imported by all scripts — `ZK_ROOT`, `SOURCES_DIR`, `ZK_BINARY`, `select_tags()`, `finalize_field()`, `normalize_authors()`, `slugify()`, `get_zk_notes()`, `load_env()`
- **`nmeta.py`**: calls `gemini-3-flash-preview` via OpenRouter; suggests `description` and `mentioned_thinkers`; shows unified diff then prompts accept/edit/skip/quit
- **`process_handnotes.py`**: OCR pipeline using `gemini-3-pro-preview`; uses Pydantic models (`NoteModel`, `MetadataResult`) for structured AI output validation
- **`zllm.py`**: agentic LLM with `zk` as a tool; configured via `.config/zllm.toml`; memory in `.config/zllm_memory.md`

### Tag Taxonomy (as of March 2026)

Major namespaces in use:
- `philosophy/` — `phenomenology` (41), `transcendental` (40), `kantianism` (42), `social` (41), `political` (34), `german-idealism` (32)
- `ReMA/` — coursework tags (`ReMA/coursework` covers 92 notes)
- `status/` — `seed`, `reading`, `attended`
- `todo`, `followup`, `research-paper/followup` — inline action items

---

## Structural Notes & Known Issues

These are things to be aware of when working in the vault:

1. **Tag typos**: Several one-off malformed tags exist — `kanti`, `phen`, `materi`, `politi`, `lubljiana-school`. These are probably autocorrect/typo errors and represent single notes that got mislabeled. Clean with `rg "^tags:.*kanti" --glob "*.md" -l` etc.

2. **The zettel layer (`main/`) is thin**: Only 9 permanent zettels exist vs. 119 source notes. Most conceptual work is annotated directly into source margins rather than distilled into standalone ideas. New zettels should go in `main/` using `zk nmain`.

3. **Orphaned archive notes**: `zk list --orphan` returns many files from `projects/_Archive/` — these are expected to be unlinked. Genuine orphans to watch for are in `sources/` and `projects/Research Paper/`.

4. **`logs/` is effectively unused**: Only one entry exists. Either retire the directory or integrate daily logs into `index.md`.

5. **The Gemini thesis summary is not linked**: `projects/Research Paper/Thesis topic articulation september 2025/General report from gemini.md` contains useful early thesis history but is not referenced from `overview-research-paper.md`. It should be added under "Project History & Context".

6. **`ReMA/coursework` tag is too coarse**: 92 notes carry this tag, making it useless for filtering. Course-specific tags (e.g., `lecture-course-philosophy-of-god`) are already in use and more precise.
