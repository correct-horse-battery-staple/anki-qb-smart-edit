"""What to write, decided before anything is written.

`anki_io` used to hold both the decisions — which notes get the marker tag,
whether a notetype change happens before or after the fields are written — and
the collection calls that carry them out. The decisions are the part worth
testing and the part that has nothing to do with Anki, so they live here as a
plan: a list of steps the executor performs in order, inside one undo entry.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .transition import Output


@dataclass
class Convert:
    """Change an existing note's notetype, keeping its id and scheduling."""

    note_id: int
    notetype: str


@dataclass
class Update:
    """Rewrite an existing note's fields and tags."""

    note_id: int
    fields: dict[str, str]
    tags: list[str] = field(default_factory=list)


@dataclass
class Add:
    """Add a note. `notetype` of None means the notetype of the source note."""

    notetype: str | None
    fields: dict[str, str]
    tags: list[str] = field(default_factory=list)


Step = Convert | Update | Add


def _tagged(tags: list[str], marker_tag: str | None) -> list[str]:
    if marker_tag is None or marker_tag in tags:
        return list(tags)
    return [*tags, marker_tag]


def build_plan(
    outputs: list[Output],
    marker_tag: str | None,
    tag_replaced: bool = True,
) -> list[Step]:
    """The steps that write `outputs`, in the order they must happen."""
    plan: list[Step] = []
    for output in outputs:
        note = output.note
        if output.action == "replace":
            tags = _tagged(note.tags, marker_tag if tag_replaced else None)
            if output.convert_to:
                # Convert first: after a notetype change the note has different
                # fields, and the update must be written to the converted note.
                plan.append(Convert(note_id=note.note_id, notetype=output.convert_to))
            plan.append(Update(note_id=note.note_id, fields=dict(note.fields), tags=tags))
        else:
            plan.append(
                Add(
                    notetype=output.convert_to,
                    fields=dict(note.fields),
                    tags=_tagged(note.tags, marker_tag),
                )
            )
    return plan
