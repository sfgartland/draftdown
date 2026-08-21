"""Offset-preserving tokenizer for the DraftDown attribution dialect."""

from __future__ import annotations

from bisect import bisect_right

import hashlib
import re

from attribution.models import Token, TokenizedDocument, Unit
from draftdown import _WORD_RE, _fenced_regions, classify_prose_spans

_TOKEN_RE = re.compile(
    r"\[\[[^\]\n]+\]\]|\[\^[^\]\n]+\]|@[\w./:–—-]*[\w/:–—-]|"
    + _WORD_RE.pattern
    + r"|[^\w\s]",
    re.UNICODE,
)
_LINE_BREAK = r"(?:\r\n|\r|\n)"
_BLANK_LINE_RE = re.compile(_LINE_BREAK + r"[ \t]*" + _LINE_BREAK)
# `pp` must precede `p`, which cannot match it: there is no word boundary
# between the two letters.  `no.` is deliberately absent -- the English word ends
# sentences far more often here than the number abbreviation appears.
_ABBREVIATION_RE = re.compile(
    r"(?:\b(?:cf|pp|p|ff|ibid|esp|vol)\.|\b(?:e\.g|i\.e)\.|\b\d+[a-z]\d+\.)$", re.I
)
_INLINE_DRAFTNOTE_PREFIX_RE = re.compile(r"(?<!`)`draftnote(?=\s)", re.I)

PROSE_BUCKETS: frozenset[str] = frozenset(("body", "proper_footnote"))


def prose_indices(
    tokens: tuple[Token, ...], start: int, end: int
) -> tuple[int, ...]:
    """The indices in `[start, end)` whose bucket is submitted prose.

    Apparatus -- comments, draftnotes, inline footnotes, fences -- is transparent:
    spanned by a unit but excluded from its identity, so editing a comment never
    perturbs the enclosing sentence.
    """
    return tuple(
        index for index in range(start, end) if tokens[index].bucket in PROSE_BUCKETS
    )


def _hash_unit(tokens: tuple[Token, ...], start: int, end: int) -> str:
    normalized = "\x1f".join(
        tokens[index].norm for index in prose_indices(tokens, start, end)
    )
    return hashlib.blake2b(normalized.encode("utf-8"), digest_size=16).hexdigest()


def _token_bucket(start: int, end: int, buckets: list[str]) -> str:
    counts: dict[str, int] = {}
    for bucket in buckets[start:end]:
        counts[bucket] = counts.get(bucket, 0) + 1
    prose = {key: value for key, value in counts.items() if key != "apparatus"}
    selected = prose or counts
    return min(selected, key=lambda key: (-selected[key], key))


def _functional_word_spans(text: str) -> set[tuple[int, int]]:
    """Return syntax words which must not count as lexical prose."""
    spans: set[tuple[int, int]] = set()
    fenced = _fenced_regions(text)
    for outer_start, outer_end, body_start, body_end, _ in fenced:
        spans.update(
            match.span() for match in _WORD_RE.finditer(text, outer_start, body_start)
        )
        spans.update(
            match.span() for match in _WORD_RE.finditer(text, body_end, outer_end)
        )

    ordinary_fences = [
        (outer_start, outer_end)
        for outer_start, outer_end, _, _, language in fenced
        if language not in ("draftnote", "keepnote")
    ]
    spans.update(
        (match.start() + 1, match.end())
        for match in _INLINE_DRAFTNOTE_PREFIX_RE.finditer(text)
        if not any(start <= match.start() < end for start, end in ordinary_fences)
    )
    return spans


def _ellipsis_run_ends_sentence(text: str, end: int) -> bool:
    """Whether the last `.` of a run of two-or-more dots reads as a boundary.

    Bare end-of-text, or whitespace followed by a capital letter, is terminal
    (`He trailed off.... And then continued.`). Anything else -- no
    whitespace at all right after the run (`off...New sentence`), or
    whitespace then a lowercase continuation (`off... and then`), or a
    closing quote/bracket (`[...]`, `...quoted...")` -- reads as the author
    running straight through the ellipsis, so it stays internal. The
    no-whitespace case is a genuine judgment call, not a derived rule: this
    corpus's authorial style never abuts a real sentence boundary directly
    against the next word with no separating space, so treating that shape
    as continuation costs fewer false splits than the alternative.
    """
    rest = text[end:]
    if not rest:
        return True
    stripped = rest.lstrip(" \t\r\n")
    if stripped == rest:
        return False
    return not stripped or stripped[0].isupper()


def _ends_sentence(text: str, token: Token, sentence_start: int) -> bool:
    if token.text not in (".", "?", "!"):
        return False
    if token.text != ".":
        return True
    before_is_dot = token.start > 0 and text[token.start - 1] == "."
    after_is_dot = token.end < len(text) and text[token.end] == "."
    if before_is_dot or after_is_dot:
        # Part of a run of two-or-more dots. Every dot but the last is
        # unconditionally internal; the last is terminal only per the rule
        # above.
        if after_is_dot:
            return False
        return _ellipsis_run_ends_sentence(text, token.end)
    fragment = text[sentence_start : token.end].rstrip()
    # The first period in e.g./i.e. is internal even before the whole
    # abbreviation is visible to the left-hand guard.
    if text[token.start : token.start + 3].casefold() == ".g.":
        return False
    if text[max(token.start - 1, 0) : token.start + 3].casefold() == "i.e.":
        return False
    if _ABBREVIATION_RE.search(fragment):
        return False
    return True


def _merge_prose_free_ranges(
    tokens: tuple[Token, ...], ranges: list[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Fold apparatus-only ranges into a prose-bearing neighbour.

    A unit with no prose content -- e.g. a standalone fenced draftnote
    between two blank-line-separated paragraphs -- is not a sentence or
    paragraph under this system's own vocabulary (`PROSE_BUCKETS`, the one
    definition -- `reports._SUBMITTED_BUCKETS` is an alias for it): nothing
    in it is ever submitted,
    so it must never be minted as its own unit with a constant empty-string
    hash. It is folded into the range it trails (extending that range's
    end); apparatus with no preceding prose-bearing range yet (i.e. leading
    apparatus before any prose has appeared) is instead prepended onto the
    first prose-bearing range that follows. If the whole token stream has
    no prose anywhere, no ranges survive -- zero units, not phantom ones.
    """
    merged: list[list[int]] = []
    pending_start: int | None = None
    for begin, end in ranges:
        if not prose_indices(tokens, begin, end):
            if merged:
                merged[-1][1] = end
            elif pending_start is None:
                pending_start = begin
            continue
        if pending_start is not None:
            begin = pending_start
            pending_start = None
        merged.append([begin, end])
    return [(begin, end) for begin, end in merged]


def _units(
    text: str, tokens: tuple[Token, ...]
) -> tuple[tuple[Unit, ...], tuple[Unit, ...]]:
    if not tokens:
        return (), ()
    paragraph_ranges: list[tuple[int, int]] = []
    start = 0
    # Tracked across any intervening apparatus, not just the immediately
    # preceding token: apparatus is transparent, so a comment or footnote
    # marker sitting between two prose runs must not hide a real bucket
    # change (e.g. body directly abutting a `[^a]:` footnote with no blank
    # line), and must not itself look like one (e.g. a comment inside a
    # sentence, where the prose on both sides is the same bucket).
    last_prose_bucket = tokens[0].bucket if tokens[0].bucket in PROSE_BUCKETS else None
    for index in range(1, len(tokens)):
        previous = tokens[index - 1]
        current = tokens[index]
        current_prose = current.bucket in PROSE_BUCKETS
        changed_prose = (
            current_prose
            and last_prose_bucket is not None
            and last_prose_bucket != current.bucket
        )
        if changed_prose or _BLANK_LINE_RE.search(text[previous.end : current.start]):
            paragraph_ranges.append((start, index))
            start = index
        if current_prose:
            last_prose_bucket = current.bucket
    paragraph_ranges.append((start, len(tokens)))
    paragraph_ranges = _merge_prose_free_ranges(tokens, paragraph_ranges)

    paragraphs = tuple(
        Unit("paragraph", begin, end, _hash_unit(tokens, begin, end))
        for begin, end in paragraph_ranges
    )
    sentences: list[Unit] = []
    for paragraph_start, paragraph_end in paragraph_ranges:
        sentence_start = paragraph_start
        source_start = tokens[sentence_start].start
        for index in range(paragraph_start, paragraph_end):
            if tokens[index].bucket not in PROSE_BUCKETS:
                continue
            if _ends_sentence(text, tokens[index], source_start):
                end = index + 1
                sentences.append(
                    Unit(
                        "sentence",
                        sentence_start,
                        end,
                        _hash_unit(tokens, sentence_start, end),
                    )
                )
                sentence_start = end
                if sentence_start < paragraph_end:
                    source_start = tokens[sentence_start].start
        if sentence_start < paragraph_end and prose_indices(
            tokens, sentence_start, paragraph_end
        ):
            sentences.append(
                Unit(
                    "sentence",
                    sentence_start,
                    paragraph_end,
                    _hash_unit(tokens, sentence_start, paragraph_end),
                )
            )
        # else: trailing apparatus with no prose of its own (e.g. a
        # standalone draftnote block, or a comment right after the closing
        # period) is not a sentence under this system's vocabulary. Unlike
        # paragraphs, sentences are not required to partition the token
        # stream, so this is left covered by no sentence unit at all.
        # Minting it as its own unit would produce a phantom with the
        # constant blake2b(b"") hash; folding it backward into the
        # preceding sentence's span would make every downstream consumer
        # that iterates that sentence's token range (reports, viewer,
        # blame) count the apparatus's tokens as the sentence's own -- a
        # clean human sentence sitting next to an LLM-authored draftnote
        # would then read as "mixed". Dropping it is the only option that
        # keeps a sentence's span synonymous with what it actually says.
    return tuple(sentences), paragraphs


def tokenize(text: str) -> TokenizedDocument:
    """Tokenize `text` into a `TokenizedDocument`.

    Each returned `Token.start`/`end` is a zero-based, end-exclusive Python
    Unicode code-point index into `text` (i.e. `text[token.start:token.end]
    == token.text`) — not a UTF-8 byte offset.
    """
    spans = classify_prose_spans(text)
    buckets = ["body"] * len(text)
    for span in spans:
        buckets[span.start : span.end] = [span.bucket] * (span.end - span.start)

    # Bucket runs, so the common token -- wholly inside one run -- resolves by
    # bisect instead of scanning its own character span.
    segment_starts: list[int] = []
    segment_buckets: list[str] = []
    previous_bucket = None
    for index, bucket in enumerate(buckets):
        if bucket != previous_bucket:
            segment_starts.append(index)
            segment_buckets.append(bucket)
            previous_bucket = bucket
    segment_ends = segment_starts[1:] + [len(text)]

    functional_words = _functional_word_spans(text)
    token_records: list[Token] = []
    line = 1
    counted_to = 0
    for match in _TOKEN_RE.finditer(text):
        token_text = match.group(0)
        start, end = match.span()
        lexical = bool(_WORD_RE.fullmatch(token_text)) and (
            (start, end) not in functional_words
        )
        # Count newlines forward from the previous token rather than from the
        # start of the file. Counting from zero each time made line numbering
        # quadratic in document length, which cost 39% of tokenize on the real
        # corpus; tokens are produced in order, so the running count is exact.
        line += text.count("\n", counted_to, start)
        counted_to = start
        segment = bisect_right(segment_starts, start) - 1
        bucket = (
            segment_buckets[segment]
            if end <= segment_ends[segment]
            else _token_bucket(start, end, buckets)
        )
        token_records.append(
            Token(
                text=token_text,
                norm=token_text.casefold() if lexical else token_text,
                start=start,
                end=end,
                line=line,
                bucket=bucket,
                lexical=lexical,
            )
        )
    tokens = tuple(token_records)
    sentences, paragraphs = _units(text, tokens)
    return TokenizedDocument(text, tokens, sentences, paragraphs)
