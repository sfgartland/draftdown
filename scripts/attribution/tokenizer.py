"""Offset-preserving tokenizer for the DraftDown attribution dialect."""
from __future__ import annotations

import hashlib
import re

from attribution.models import Token, TokenizedDocument, Unit
from draftdown import _WORD_RE, classify_prose_spans

_TOKEN_RE = re.compile(
    r"\[\[[^\]\n]+\]\]|\[\^[^\]\n]+\]|@[\w./:–—-]+|"
    + _WORD_RE.pattern
    + r"|[^\w\s]",
    re.UNICODE,
)
_LINE_BREAK = r"(?:\r\n|\r|\n)"
_BLANK_LINE_RE = re.compile(_LINE_BREAK + r"[ \t]*" + _LINE_BREAK)
_ABBREVIATION_RE = re.compile(r"(?:\b(?:cf|p|ff)\.|\be\.g\.|\b\d+[a-z]\d+\.)$", re.I)
_FENCE_INFO_LINE_RE = re.compile(r"(?m)^[ \t]*(?:`{3,}|~{3,})[^\r\n]*")
_INLINE_DRAFTNOTE_PREFIX_RE = re.compile(r"(?<!`)`draftnote(?=\s)", re.I)


def _hash_unit(tokens: tuple[Token, ...], start: int, end: int) -> str:
    normalized = "\x1f".join(token.norm for token in tokens[start:end])
    return hashlib.blake2b(normalized.encode("utf-8"), digest_size=16).hexdigest()


def _token_bucket(text: str, start: int, end: int, buckets: list[str]) -> str:
    counts: dict[str, int] = {}
    for bucket in buckets[start:end]:
        counts[bucket] = counts.get(bucket, 0) + 1
    prose = {key: value for key, value in counts.items() if key != "apparatus"}
    selected = prose or counts
    return min(selected, key=lambda key: (-selected[key], key))


def _functional_word_spans(text: str) -> set[tuple[int, int]]:
    """Return syntax words which must not count as lexical prose."""
    spans: set[tuple[int, int]] = set()
    for line_match in _FENCE_INFO_LINE_RE.finditer(text):
        spans.update(
            (line_match.start() + match.start(), line_match.start() + match.end())
            for match in _WORD_RE.finditer(line_match.group())
        )
    spans.update(
        (match.start() + 1, match.end())
        for match in _INLINE_DRAFTNOTE_PREFIX_RE.finditer(text)
    )
    return spans


def _next_nonspace(text: str, start: int) -> str:
    for character in text[start:]:
        if not character.isspace():
            return character
    return ""


def _ends_sentence(text: str, token: Token, sentence_start: int) -> bool:
    if token.text not in (".", "?", "!"):
        return False
    if token.text != ".":
        return True
    fragment = text[sentence_start:token.end].rstrip()
    # The first period in e.g. is internal even before the whole abbreviation
    # is visible to the left-hand guard.
    if text[token.start:token.start + 3].casefold() == ".g.":
        return False
    if _ABBREVIATION_RE.search(fragment):
        following = _next_nonspace(text, token.end)
        return bool(following and following.isupper())
    return True


def _units(
    text: str, tokens: tuple[Token, ...]
) -> tuple[tuple[Unit, ...], tuple[Unit, ...]]:
    if not tokens:
        return (), ()
    paragraph_ranges: list[tuple[int, int]] = []
    start = 0
    for index in range(1, len(tokens)):
        previous = tokens[index - 1]
        current = tokens[index]
        if previous.bucket != current.bucket or _BLANK_LINE_RE.search(
            text[previous.end:current.start]
        ):
            paragraph_ranges.append((start, index))
            start = index
    paragraph_ranges.append((start, len(tokens)))

    paragraphs = tuple(
        Unit("paragraph", begin, end, _hash_unit(tokens, begin, end))
        for begin, end in paragraph_ranges
    )
    sentences: list[Unit] = []
    for paragraph_start, paragraph_end in paragraph_ranges:
        sentence_start = paragraph_start
        source_start = tokens[sentence_start].start
        for index in range(paragraph_start, paragraph_end):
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
        if sentence_start < paragraph_end:
            sentences.append(
                Unit(
                    "sentence",
                    sentence_start,
                    paragraph_end,
                    _hash_unit(tokens, sentence_start, paragraph_end),
                )
            )
    return tuple(sentences), paragraphs


def tokenize(text: str) -> TokenizedDocument:
    spans = classify_prose_spans(text)
    buckets = ["body"] * len(text)
    for span in spans:
        buckets[span.start:span.end] = [span.bucket] * (span.end - span.start)

    functional_words = _functional_word_spans(text)
    token_records: list[Token] = []
    for match in _TOKEN_RE.finditer(text):
        token_text = match.group(0)
        lexical = bool(_WORD_RE.fullmatch(token_text)) and (
            match.span() not in functional_words
        )
        token_records.append(
            Token(
                text=token_text,
                norm=token_text.casefold() if lexical else token_text,
                start=match.start(),
                end=match.end(),
                line=text.count("\n", 0, match.start()) + 1,
                bucket=_token_bucket(
                    text, match.start(), match.end(), buckets
                ),
                lexical=lexical,
            )
        )
    tokens = tuple(token_records)
    sentences, paragraphs = _units(text, tokens)
    return TokenizedDocument(text, tokens, sentences, paragraphs)
