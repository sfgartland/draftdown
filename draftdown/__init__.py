"""DraftDown: a Markdown dialect for academic revision.

Markdown that distinguishes an author's submitted prose from the apparatus
around it -- editorial notes, revision marks, comments -- so word counts,
linting and rendering can each treat the two differently.
"""

# __version__ is the release (it equals pyproject.toml). SEMANTIC_VERSION below
# is a different thing: the counting promise.
__version__ = "0.1.0"

# SEMANTIC_VERSION is a stability promise to downstream analysis tools
# (notably Palimpsest, which folds it into its attribution cache key).
# Bump it ONLY when classify_prose_spans can produce different output for
# the same input. Docstring fixes, refactors and new APIs do not bump it.
SEMANTIC_VERSION = "1"

from draftdown import counting, dialect, document, spans, transform  # noqa: F401,E402
from draftdown.counting import (  # noqa: F401,E402
    BODY_ONLY, COUNT_BUCKETS, EVERYTHING, JOURNAL, CountPolicy,
    _wc, compute_breakdown, count_words,
)
from draftdown.dialect import *  # noqa: F401,F403,E402
from draftdown.dialect import WORD_RE, _WORD_RE  # noqa: F401,E402
from draftdown.document import (  # noqa: F401,E402
    Document, Section, parse, parse_markdown,
)
from draftdown.spans import (  # noqa: F401,E402
    SPAN_BUCKETS, ProseSpan, classify_prose_spans, fenced_regions,
    _fenced_regions,
)
from draftdown.transform import (  # noqa: F401,E402
    prepare_for_pandoc, strip_frontmatter, strip_inline_footnotes,
    transform_criticmarkup,
)


def asset_path(name: str):
    """Absolute path to a bundled render asset, e.g. "div-to-env.lua".

    The Pandoc filter ships with the package so a build never depends on a
    file sitting somewhere else in the caller's tree.
    """
    from pathlib import Path as _Path

    path = _Path(__file__).resolve().parent / "assets" / name
    if not path.is_file():
        raise FileNotFoundError(f"no bundled asset named {name!r}")
    return path
