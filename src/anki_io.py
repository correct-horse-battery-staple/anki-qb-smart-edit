"""Everything that touches Anki: reading notes, and the write path.

This module and `ui/` are the only places that import anki or aqt. When Anki's
editor rewrite lands as the default, this is the file that changes.

References into Anki 26.08.1 are in docs/anki-api-notes.md.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from anki.decks import DeckId
from anki.notes import Note, NoteId
from aqt.operations import CollectionOp

from .core.config import Config
from .core.note_view import NoteView
from .core.transition import Output
from .core.write_plan import Convert, Step, Update, build_plan

# anki.consts.MODEL_CLOZE — imported by value so a rename upstream cannot make
# the add-on fail at import time.
CLOZE_NOTETYPE_KIND = 1


def field_names(notetype: dict[str, Any]) -> list[str]:
    return [field["name"] for field in notetype["flds"]]


def to_view(note: Note, config: Config) -> NoteView:
    """The transitions' view of an Anki note."""
    notetype = note.note_type()
    names = field_names(notetype)
    is_cloze = notetype["type"] == CLOZE_NOTETYPE_KIND
    return NoteView(
        notetype=notetype["name"],
        fields={name: note[name] for name in names},
        roles=config.roles_for(notetype["name"], names, is_cloze=is_cloze),
        tags=list(note.tags),
        note_id=int(note.id) or None,
        is_cloze=is_cloze,
    )


def note_id_of(editor: Any) -> NoteId | None:
    """The note an editor is showing, whichever editor it is.

    The legacy editor holds the note itself; the SvelteKit one holds only an id.
    Either way an unsaved note in the Add window has id 0, which is not something
    a transition can act on.
    """
    note = getattr(editor, "note", None)
    if note is not None:
        return NoteId(note.id) if note.id else None
    nid = getattr(editor, "nid", None)
    return NoteId(nid) if nid else None


def deck_id_for(note: Note, card: Any = None) -> DeckId:
    """Where notes derived from `note` should go: alongside the card in hand."""
    if card is not None:
        return card.current_deck_id()
    cards = note.cards()
    if cards:
        return cards[0].current_deck_id()
    return note.col.decks.get_current_id()


def notetype_by_name(col: Any, name: str) -> dict[str, Any] | None:
    return col.models.by_name(name)


def convert_notetype(col: Any, note_id: NoteId, target: dict[str, Any]) -> None:
    """Change one note's notetype, keeping its id, tags and scheduling.

    This is the modern operation, which is undoable and does not force a
    full sync — unlike the legacy `models.change()`, which calls `mod_schema`
    and makes Anki warn about uploading the whole collection.
    """
    current = col.get_note(note_id).note_type()
    if current["id"] == target["id"]:
        return
    info = col.models.change_notetype_info(
        old_notetype_id=current["id"], new_notetype_id=target["id"]
    )
    request = info.input
    request.note_ids.extend([note_id])
    col.models.change_notetype_of_notes(request)


def _write_fields_into(note: Note, fields: dict[str, str]) -> None:
    """Fields the note actually has. A stale config cannot invent one."""
    for name, value in fields.items():
        if name in note:
            note[name] = value


def run_step(col: Any, step: Step, deck_id: DeckId, source_notetype: dict[str, Any]) -> None:
    """Carry out one planned step. See core/write_plan.py for the decisions."""
    if isinstance(step, Convert):
        target = notetype_by_name(col, step.notetype)
        if target is None:
            raise ValueError(f"no notetype called {step.notetype!r}")
        convert_notetype(col, NoteId(step.note_id), target)
    elif isinstance(step, Update):
        note = col.get_note(NoteId(step.note_id))
        _write_fields_into(note, step.fields)
        note.tags = list(step.tags)
        col.update_note(note)
    else:
        notetype = source_notetype
        if step.notetype:
            notetype = notetype_by_name(col, step.notetype)
            if notetype is None:
                raise ValueError(f"no notetype called {step.notetype!r}")
        note = col.new_note(notetype)
        _write_fields_into(note, step.fields)
        note.tags = list(step.tags)
        col.add_note(note, deck_id)


def apply_outputs(
    *,
    parent: Any,
    outputs: list[Output],
    transition_id: str,
    transition_label: str,
    notetype: dict[str, Any],
    deck_id: DeckId,
    config: Config,
    on_success: Callable[[Any], None],
) -> None:
    """Write a transition's results as a single, single-undo operation.

    Adding several notes and updating one would otherwise be several undo steps
    with a half-applied collection in between. Anki lets us open a named undo
    entry, do all the work, and merge everything into it, so one Smart Edit is
    one step in the undo history.
    """
    plan = build_plan(
        outputs,
        marker_tag=config.marker_tag(transition_id),
        tag_replaced=config.tag_replaced,
    )

    def op(col: Any) -> Any:
        position = col.add_custom_undo_entry(f"Smart Edit: {transition_label}")
        for step in plan:
            run_step(col, step, deck_id, notetype)
        return col.merge_undo_entries(position)

    CollectionOp(parent=parent, op=op).success(on_success).run_in_background()
