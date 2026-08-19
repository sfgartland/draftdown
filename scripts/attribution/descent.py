"""Pure descent signals (spec §6.2).

Every function here is a total function of its arguments: no filesystem, no
git, no config.  Thresholds are deliberately absent — they belong to the
report layer so retuning never forces a rebuild.
"""

from __future__ import annotations

from sacrebleu.metrics import TER

# Small built-in list; the spec calls for order-insensitive *content* word
# overlap, so function words would otherwise inflate every comparison.
STOPWORDS: frozenset[str] = frozenset(
    """
    a an the and or but if then than that this these those of in on at to for
    with without from by as is are was were be been being it its it's he she
    they them his her their we our you your i me my not no nor so such can
    could would should may might must do does did have has had there here
    which who whom whose what when where why how all any both each few more
    most other some only own same too very just also
    """.split()
)

_TER = TER()


def content_norms(norms: tuple[str, ...]) -> tuple[str, ...]:
    """The content-word subsequence, order and duplicates preserved.

    Function words are what a rewrite cannot avoid reusing, so counting them
    inflates survival exactly where the standard needs it to fall.
    """
    return tuple(norm for norm in norms if norm not in STOPWORDS)


def survival(agent_token_count: int, total_token_count: int) -> float:
    """Fraction of the sentence's tokens whose origin is an agent."""
    if total_token_count <= 0:
        return 0.0
    return agent_token_count / total_token_count


def edit_similarity(
    current_norms: tuple[str, ...], root_norms: tuple[str, ...]
) -> float:
    """1 − TER of the current sentence against its taint root, clamped.

    TER counts insertions, deletions, substitutions and *block shifts* as one
    operation each (Snover et al.), which is why a reordered sentence stays
    recognisably descended while a rewritten one does not.
    """
    if not root_norms:
        return 0.0
    if current_norms == root_norms:
        return 1.0
    score = _TER.sentence_score(" ".join(current_norms), [" ".join(root_norms)])
    return max(0.0, min(1.0, 1.0 - score.score / 100.0))


def vocabulary_overlap(
    current_norms: tuple[str, ...], root_norms: tuple[str, ...]
) -> float:
    """Jaccard similarity of content words; catches restructured paraphrase."""
    current = {word for word in current_norms if word not in STOPWORDS}
    root = {word for word in root_norms if word not in STOPWORDS}
    union = current | root
    if not union:
        return 0.0
    return len(current & root) / len(union)
