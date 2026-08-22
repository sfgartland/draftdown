"""DraftDown: a Markdown dialect for academic revision.

Markdown that distinguishes an author's submitted prose from the apparatus
around it -- editorial notes, revision marks, comments -- so word counts,
linting and rendering can each treat the two differently.
"""

# SEMANTIC_VERSION is a stability promise to downstream analysis tools
# (notably Palimpsest, which folds it into its attribution cache key).
# Bump it ONLY when classify_prose_spans can produce different output for
# the same input. Docstring fixes, refactors and new APIs do not bump it.
SEMANTIC_VERSION = "1"

from draftdown._legacy import *  # noqa: F401,F403,E402
# Private names `import *` skips, but which consumers and tests reach for.
# `_wc` is used by tests/test_draftdown_pipeline.py; the other two by
# Palimpsest's tokenizer.
from draftdown._legacy import (  # noqa: F401,E402
    _WORD_RE,
    _fenced_regions,
    _wc,
)

from draftdown import dialect  # noqa: F401,E402
from draftdown.dialect import WORD_RE  # noqa: F401,E402

from draftdown import transform  # noqa: F401,E402

from draftdown import counting  # noqa: F401,E402

from draftdown import spans  # noqa: F401,E402
from draftdown.spans import SPAN_BUCKETS, fenced_regions  # noqa: F401,E402
