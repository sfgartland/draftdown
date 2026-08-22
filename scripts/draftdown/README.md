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

## Counting policy

`CountPolicy` names which buckets total. `JOURNAL` (body + named footnotes) is
the default because it matches how most word bands are written.

## Two bucket vocabularies

They are related but distinct, and are deliberately not unified:

| Set | Names | Where |
|---|---|---|
| `COUNT_BUCKETS` | `body`, `proper_footnotes`, `inline_footnotes`, `draftnotes`, `keepnotes` | `compute_breakdown` keys — plural |
| `SPAN_BUCKETS` | `body`, `proper_footnote`, `draftnote`, `keepnote`, `apparatus` | `ProseSpan.bucket` — singular |

`CountPolicy` accepts `COUNT_BUCKETS` names only, and raises `ValueError` on a
singular one rather than silently counting zero.

## SEMANTIC_VERSION

`draftdown.SEMANTIC_VERSION` is a stability promise to tools that build on span
classification. It changes only when `classify_prose_spans` can produce
different output for the same input — never for refactors, docstring fixes or
new APIs. Downstream analysis tools can safely fold it into a cache key.

## Requirements

Python 3.10+. No dependencies.

## Licence

MIT.
