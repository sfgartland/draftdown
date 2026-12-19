# DraftDown

Markdown that knows the difference between your prose and your apparatus.

Notes-to-self, revision marks and editorial comments live in the source file,
stay out of the word count that matters, and are stripped or styled on the way
out — so one file serves both the working draft and the submitted document.

```python
import draftdown

doc = draftdown.parse(open("paper.md").read())

doc.count()                          # body + named footnotes (the default)
doc.count(draftdown.BODY_ONLY)       # journals that exclude footnotes
doc.count(draftdown.EVERYTHING)      # including your own draft notes
doc.breakdown                        # {'body': 4210, 'proper_footnotes': 830, ...}
```

## The formats

Every construct below is ordinary Markdown to any other tool. What DraftDown
adds is knowing which of them are _your argument_ and which are _scaffolding_.

### Draftnotes — scaffolding that never ships

A note to yourself. Excluded from the default word count, and strippable from
the output before rendering.

````markdown
```draftnote
Restructure this section before submission — the Kant material
should come first.
```
````

Inline, for a remark attached to a specific phrase — `` `?` `` is shorthand for
`` `draftnote` ``, and the two are interchangeable:

```markdown
The argument turns on this distinction. `? is this too strong?`
The argument turns on this distinction. `draftnote check Allison p. 212`
```

### Keepnotes — scaffolding that ships

Same shape, opposite intent: excluded from the primary word count, but kept in
the rendered output. For epigraphs, translator's notes, methodological asides —
anything that belongs in the document but shouldn't count against a word band.

````markdown
```keepnote
All translations are my own unless otherwise noted.
```
````

### Footnotes — two kinds, counted differently

The distinction is the point. A **named** footnote is part of the submitted
document, so it counts. An **inline** footnote is a parenthetical aside to
yourself, so it does not.

```markdown
A claim that needs support.[^kant]      <- named: counts

[^kant]: Kant, _KrV_ B131.

A claim with a note to self.^[check this against the B-edition]   <- inline: does not count
```

Named footnotes carry their indented continuation paragraphs, and the reference
marker itself (`[^kant]`) counts as zero words in the body.

### CriticMarkup — revision marks

Standard [CriticMarkup](http://criticmarkup.com/), for tracked edits:

| Syntax | Meaning |
|---|---|
| `{++added++}` | insertion |
| `{--removed--}` | deletion |
| `{~~old~>new~~}` | substitution |
| `{==flagged==}` | highlight |
| `{>>comment<<}` | comment |

**A counting caveat worth knowing:** unresolved CriticMarkup counts _both_ sides.
`The {--old wording--}{++new wording++} stands.` counts six words, not four.
Accept the changes before trusting a final number:

```python
final = draftdown.transform_criticmarkup(text, mode="strip")
draftdown.parse(final).count()      # 4
```

### Heading word-count annotations

A bracketed number after a heading is treated as an annotation, not prose —
so you can keep running targets in the document without inflating the count:

```markdown
## The Transcendental Deduction [1200/1500]
```

### What lands in which bucket

Verified behaviour, not intent:

| You write | Bucket | In the default count? |
|---|---|---|
| ordinary prose | `body` | yes |
| `[^a]: …` named footnote | `proper_footnotes` | **yes** |
| `^[…]` inline footnote | `inline_footnotes` | no |
| ` ```draftnote ` block | `draftnotes` | no |
| `` `? …` `` / `` `draftnote …` `` | `draftnotes` | no |
| ` ```keepnote ` block | `keepnotes` | no |
| `{++…++}` CriticMarkup | `body` | yes — accept changes first |
| `[1200]` heading annotation | — | no |

Buckets are disjoint, so they always sum to the total.

## Rendering without DraftDown

The note syntax is built on constructs every Markdown renderer already
understands, which is deliberate. A draft opened on GitHub, in Obsidian, or in
any plain viewer stays legible, with notes visibly set apart from prose — you
are never locked into this toolchain to read your own file.

A draftnote is a **fenced code block with an info string**. Plain CommonMark
renders it as a code block, and the info string becomes a class attribute:

```html
<pre class="draftnote"><code>Restructure this section before submission.</code></pre>
```

So a note is visually distinct even with no DraftDown involved — and that
`class="draftnote"` is a styling hook you can use with nothing but CSS.

An inline note is an **inline code span**, so it renders in monospace, clearly
not part of the sentence:

```html
<p>Body prose here. <code>? is this too strong?</code></p>
```

Support across renderers, verified with Pandoc:

| Construct | CommonMark | GitHub (GFM) | Pandoc |
|---|---|---|---|
| ` ```draftnote ` / ` ```keepnote ` | code block | code block | code block |
| `` `? …` `` inline note | inline code | inline code | inline code |
| `[^a]: …` named footnote | literal text | rendered | rendered |
| `^[…]` inline footnote | literal text | literal text | rendered |
| `{++…++}` CriticMarkup | literal text | literal text | literal text |

The two that degrade to literal text — Pandoc inline footnotes and
CriticMarkup — are both intentionally conspicuous when unrendered, which is the
right failure mode for a mark that means "unresolved".

## Rendering with Pandoc

The bundled Lua filter turns the dialect into styled output — draftnotes as
boxed asides in LaTeX or custom-styled Divs in `.docx`, inline notes as
separately-numbered draft footnotes, CriticMarkup as coloured runs:

```python
processed = draftdown.prepare_for_pandoc(text)
filter_path = draftdown.asset_path("div-to-env.lua")
```

```bash
pandoc draft.md --lua-filter "$(python -c 'import draftdown; print(draftdown.asset_path("div-to-env.lua"))')" -o draft.pdf
```

The LaTeX path expects `draftnote` / `keepnote` environments and `\draftfootnote`,
`\draftinline` and `\critic*` commands to be defined in your preamble.

## Editor integration (Helix)

DraftDown's marks are plain text, so wrapping a selection needs no plugin — just
Helix's `:pipe`, which replaces the selection with a command's output. Put this
in `~/.config/helix/config.toml`:

```toml
[keys.select]
# Wrap the selection in CriticMarkup
I = [":pipe python3 -c \"import sys; sys.stdout.write('{++' + sys.stdin.read() + '++}')\""]
D = [":pipe python3 -c \"import sys; sys.stdout.write('{--' + sys.stdin.read() + '--}')\""]
S = [":pipe python3 -c \"import sys; sys.stdout.write('{~~' + sys.stdin.read() + '~>~~}')\""]
C = [":pipe python3 -c \"import sys; sys.stdout.write('{>>' + sys.stdin.read() + '<<}')\""]

# Turn the selection into an inline draftnote
N = [":pipe python3 -c \"import sys; sys.stdout.write('`? ' + sys.stdin.read().strip() + '`')\""]
```

Select the text, then `I` to mark it inserted, `D` deleted, `S` to open a
substitution with an empty replacement slot to type into, `C` for a comment,
`N` to demote a phrase into a note to yourself.

Multi-line selections work — the wrapping preserves interior newlines, so `I`
over a whole paragraph marks the paragraph.

To resolve marks again, accept the lot from the command line:

```python
python3 -c "import draftdown,sys; sys.stdout.write(draftdown.transform_criticmarkup(open(sys.argv[1]).read(), mode='strip'))" draft.md
```

as a binding:

```toml
[keys.select]
A = [":pipe python3 -c \"import draftdown,sys; sys.stdout.write(draftdown.transform_criticmarkup(sys.stdin.read(), mode='strip'))\""]
```

`A` accepts every mark in the selection — insertions kept, deletions dropped,
comments removed. It is all-or-nothing over whatever you select, so select
narrowly to resolve one hunk at a time.

## Counting policy

`CountPolicy` names which buckets total. `JOURNAL` (body + named footnotes) is
the default because it matches how most word bands are written.

```python
draftdown.JOURNAL      # body + proper_footnotes  (default)
draftdown.BODY_ONLY    # body only
draftdown.EVERYTHING   # every bucket

custom = draftdown.CountPolicy(frozenset({"body", "keepnotes"}))
```

Sections count under a policy too:

```python
for section in doc.sections.children:
    print(section.title, section.count(draftdown.JOURNAL, recursive=True))
```

## Two bucket vocabularies

They are related but distinct, and are deliberately not unified:

| Set | Names | Where |
|---|---|---|
| `COUNT_BUCKETS` | `body`, `proper_footnotes`, `inline_footnotes`, `draftnotes`, `keepnotes` | `compute_breakdown` keys — plural |
| `SPAN_BUCKETS` | `body`, `proper_footnote`, `draftnote`, `keepnote`, `apparatus` | `ProseSpan.bucket` — singular |

`CountPolicy` accepts `COUNT_BUCKETS` names only, and raises `ValueError` on a
singular one rather than silently counting zero.

`classify_prose_spans` assigns every _character_ of the source to a span bucket
while preserving offsets, so a tool can map any span back to the exact range it
came from:

```python
for span in doc.spans:
    print(span.start, span.end, span.bucket)
```

## SEMANTIC_VERSION

`draftdown.SEMANTIC_VERSION` is a stability promise to tools that build on span
classification. It changes only when `classify_prose_spans` can produce
different output for the same input — never for refactors, docstring fixes or
new APIs. Downstream analysis tools can safely fold it into a cache key.

## Releases and installing

Releases are tags of the form `vMAJOR.MINOR.PATCH`, made from `main` by `scripts/release`. Each is listed in `CHANGELOG.md`. Work happens on `dev`.

To install a tagged release with uv:

```sh
uv add "draftdown @ git+https://github.com/sfgartland/draftdown@v0.1.0"
```

To pin a tag in `[tool.uv.sources]` of a `pyproject.toml`:

```toml
[tool.uv.sources]
draftdown = { git = "https://github.com/sfgartland/draftdown", tag = "v0.1.0" }
```

## Requirements

Python 3.10+. No dependencies. Pandoc is needed only for rendering, and is
invoked as an external binary rather than installed as a package.

## Licence

MIT.
