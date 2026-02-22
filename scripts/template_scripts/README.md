# Template Scripts

This directory contains Python scripts that are dynamically executed by `template_watcher.py` to inject live content into Markdown notes.

## Template Syntax

In any whitelisted Markdown file, add a block like this:

```markdown
<!--_start: script_name.py [arg1 arg2 ...]-->
<!--_end-->
```

The watcher will execute the script and inject its output between the markers. Content between the markers is replaced on every run.

### Script resolution order

1. Path relative to the `.md` file's directory
2. Bare name (or name + `.py`) inside `scripts/template_scripts/`

### Examples

```markdown
<!-- Uses followup.py from this library -->
<!--_start: followup.py-->
<!--_end-->

<!-- Tags script with arguments -->
<!--_start: tags.py todo reading-->
<!--_end-->

<!-- Script alongside the note itself -->
<!--_start: ./my_custom_render.py-->
<!--_end-->
```

---

## Script Contract

Every script must define a `render(*args)` function that returns a string:

```python
def render(*args: str) -> str:
    ...
    return "## My Output\n- item 1\n- item 2"
```

- `args` contains the space-separated tokens after the script name in the `<!--_start:-->` tag.
- The return value is injected as-is between the markers.

---

## Shared Library

[`_lib.py`](./_lib.py) provides reusable helpers. Import it in your scripts:

```python
from _lib import zk_list_by_tag, zk_list
```

### `zk_list_by_tag(tag, fmt=...)`

Lists notes matching a single tag. Returns a markdown string.

### `zk_list(*, tag, tags, fmt, extra_args)`

Full wrapper around `zk list`. Pass `tags=[...]` to filter by multiple tags simultaneously.

---

## Bundled Scripts

| Script | Description | Args |
|---|---|---|
| `followup.py` | Lists `todo` and `followup` notes under headings | *(none)* |
| `tags.py` | Lists notes for each provided tag under a heading | `tag [tag ...]` |

---

## Adding a New Script

1. Create `your_script.py` in this directory.
2. Implement `def render(*args) -> str`.
3. Optionally `from _lib import ...` for helpers.
4. Reference it in a whitelisted Markdown file: `<!--_start: your_script.py-->`.
