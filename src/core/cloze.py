"""Cloze markers: {{c<N>::<text>}} and {{c<N>::<text>::<hint>}}.

See docs/field-html.md §4. Marker text may contain HTML markup, so nothing here
tries to interpret it; the only structure that matters is the ordinal, the split
between text and hint, and the span the marker occupies in its source string.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_MARKER_RE = re.compile(r"\{\{c(\d+)::(.*?)\}\}", re.DOTALL)


@dataclass(frozen=True)
class Marker:
    """One `{{cN::…}}` occurrence, with the span it came from."""

    ordinal: int
    text: str
    hint: str | None
    start: int
    end: int


def find_markers(source: str) -> list[Marker]:
    """Every marker in `source`, in document order."""
    markers = []
    for match in _MARKER_RE.finditer(source):
        body = match.group(2)
        # The hint is what follows the *last* `::`; a hint containing `::` is
        # ambiguous to Anki itself, so this matches Anki's own reading.
        text, sep, hint = body.rpartition("::")
        if not sep:
            text, hint = body, None
        markers.append(
            Marker(
                ordinal=int(match.group(1)),
                text=text,
                hint=hint,
                start=match.start(),
                end=match.end(),
            )
        )
    return markers


def ordinals_in_order(source: str) -> list[int]:
    """The distinct ordinals in `source`, in order of first appearance."""
    seen: list[int] = []
    for marker in find_markers(source):
        if marker.ordinal not in seen:
            seen.append(marker.ordinal)
    return seen


def renumber_map(source: str) -> dict[int, int]:
    """Map `source`'s ordinals onto 1..n, in order of first appearance.

    Ordinals that were shared stay shared: the map is per distinct ordinal, not
    per marker, which is what keeps a repeated `{{c2::Fisher}}` on one card.
    """
    return {old: new for new, old in enumerate(ordinals_in_order(source), start=1)}


def renumber(source: str) -> str:
    """Rewrite every ordinal in `source` onto a contiguous run starting at 1.

    Only the ordinal changes; text, hints and surrounding markup are untouched.
    """
    mapping = renumber_map(source)
    out = []
    cursor = 0
    for marker in find_markers(source):
        out.append(source[cursor : marker.start])
        out.append(build(mapping[marker.ordinal], marker.text, marker.hint))
        cursor = marker.end
    out.append(source[cursor:])
    return "".join(out)


def strip_markers(source: str) -> str:
    """Unwrap every marker in `source`, keeping its text and dropping its hint.

    The result is the same prose with nothing hidden, which is what a block
    demoted to context on someone else's card should look like.
    """
    out = []
    cursor = 0
    for marker in find_markers(source):
        out.append(source[cursor : marker.start])
        out.append(marker.text)
        cursor = marker.end
    out.append(source[cursor:])
    return "".join(out)


def strip_ordinals(source: str, ordinals: set[int]) -> str:
    """Unwrap only the markers whose ordinal is in `ordinals`; leave the rest.

    Same idea as `strip_markers`, scoped to specific ordinals: a fact demoted
    to context should stop being asked everywhere it was clozed, not only
    where it first appears.
    """
    out = []
    cursor = 0
    for marker in find_markers(source):
        out.append(source[cursor : marker.start])
        if marker.ordinal in ordinals:
            out.append(marker.text)
        else:
            out.append(source[marker.start : marker.end])
        cursor = marker.end
    out.append(source[cursor:])
    return "".join(out)


def build(ordinal: int, text: str, hint: str | None = None) -> str:
    """Render one marker."""
    if hint is None:
        return "{{c%d::%s}}" % (ordinal, text)
    if "::" in hint:
        raise ValueError(f"cloze hint may not contain '::': {hint!r}")
    return "{{c%d::%s::%s}}" % (ordinal, text, hint)
