"""Tier: BL · Phase 5 · Compare normalized strings while retaining original source intervals."""

import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass

from rapidfuzz import fuzz

from orgmap.bl.verification.constants import DEFAULT_THRESHOLD, PUNCTUATION
from orgmap.shared.models.verification import AlignedQuote, SourceSegment


@dataclass
class Normalized:
    text: str
    starts: list[int]
    ends: list[int]


def _clusters(text: str) -> Iterator[tuple[int, int, str]]:
    """Keep combining sequences together, including composable Hangul Jamo."""
    start = 0
    cluster = ""
    for index, char in enumerate(text):
        normalized = unicodedata.normalize("NFKC", char)
        if cluster and not unicodedata.combining(char):
            joined = unicodedata.normalize("NFKC", cluster + normalized)
            if joined == cluster + normalized:
                yield start, index, cluster
                start = index
                cluster = ""
        cluster = unicodedata.normalize("NFKC", cluster + normalized)
    if cluster:
        yield start, len(text), cluster


def normalize(text: str) -> Normalized:
    letters: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    for start, end, cluster in _clusters(text):
        for char in cluster.translate(PUNCTUATION).casefold():
            if char.isspace():
                if not letters:
                    continue
                if letters[-1] == " ":
                    ends[-1] = end
                    continue
                char = " "
            letters.append(char)
            starts.append(start)
            ends.append(end)
    return Normalized("".join(letters).rstrip(), starts, ends)


def _ordered(segments: list[SourceSegment], index: int) -> list[SourceSegment]:
    target = segments[index]
    return [
        segments[i]
        for i in sorted(
            range(len(segments)),
            key=lambda i: (segments[i].conversation_id != target.conversation_id, abs(i - index)),
        )
    ]


def _span(
    segment: SourceSegment,
    normalized: Normalized,
    first: int,
    last: int,
    msg_id: str,
    score: float | None = None,
) -> AlignedQuote:
    start = normalized.starts[first]
    end = normalized.ends[last - 1]
    return AlignedQuote(
        msg_id=segment.msg_id,
        quote=segment.text[start:end],
        start_char=start,
        end_char=end,
        match="fuzzy"
        if score is not None
        else "exact"
        if segment.msg_id == msg_id
        else "relocated",
        score=score if score is not None else 100.0,
    )


def align_quote(
    segments: list[SourceSegment],
    msg_id: str,
    quote: str,
    threshold: float = DEFAULT_THRESHOLD,
) -> AlignedQuote | None:
    """Reject foreign IDs. Complete the exact pass before accepting any fuzzy match."""
    index = next((i for i, row in enumerate(segments) if row.msg_id == msg_id), None)
    needle = normalize(quote).text
    if index is None or not needle or not 0 < threshold <= 100:
        return None
    best: AlignedQuote | None = None
    for segment in _ordered(segments, index):
        haystack = normalize(segment.text)
        offset = haystack.text.find(needle)
        while offset >= 0:
            exact = _span(segment, haystack, offset, offset + len(needle), msg_id)
            if normalize(exact.quote).text == needle:
                return exact
            offset = haystack.text.find(needle, offset + 1)
        match = fuzz.partial_ratio_alignment(needle, haystack.text, score_cutoff=threshold)
        if not match or match.dest_end <= match.dest_start:
            continue
        candidate = _span(segment, haystack, match.dest_start, match.dest_end, msg_id, match.score)
        # partial_ratio can give 100 to a tiny segment contained in a long invented quote.
        candidate.score = fuzz.ratio(needle, normalize(candidate.quote).text)
        if candidate.score >= threshold and (best is None or candidate.score > best.score):
            best = candidate
    return best
