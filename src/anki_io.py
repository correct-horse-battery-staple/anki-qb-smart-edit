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
from .core.schedule_plan import (
    CardSnapshot,
    DeleteCard,
    ScheduleStep,
    WriteSchedule,
    build_schedule_plan,
    carried_ordinals,
    empty_card_steps,
    normalize_filtered_deck,
    ordinal_map_is_current,
)
from .core.transition import Output
from .core.write_plan import Add, Convert, Step, Update, build_plan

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


# The Card fields CardSnapshot clones. Order matches CardSnapshot's fields.
SCHEDULE_FIELDS = (
    "type", "queue", "due", "ivl", "factor", "reps", "lapses", "left", "odue", "odid", "flags",
)


def snapshot_cards(note: Note) -> dict[int, CardSnapshot]:
    """One CardSnapshot per card on `note`, keyed by its ord."""
    return {
        card.ord: normalize_filtered_deck(
            CardSnapshot(**{field: getattr(card, field) for field in SCHEDULE_FIELDS})
        )
        for card in note.cards()
    }


def _card_at(col: Any, note_id: int, ord: int) -> Any:
    """The card at `ord` on the note `note_id` actually has right now."""
    for card in col.get_note(NoteId(note_id)).cards():
        if card.ord == ord:
            return card
    raise ValueError(f"note {note_id} has no card at ord {ord}")


def apply_schedule_steps(col: Any, steps: list[ScheduleStep]) -> None:
    """Carry out a schedule plan against the real collection."""
    for step in steps:
        if isinstance(step, WriteSchedule):
            card = _card_at(col, step.note_id, step.ord)
            for field in SCHEDULE_FIELDS:
                setattr(card, field, getattr(step.snapshot, field))
            col.update_card(card)
        else:
            card = _card_at(col, step.note_id, step.ord)
            col.remove_cards_and_orphaned_notes([card.id])


def run_step(col: Any, step: Step, deck_id: DeckId, source_notetype: dict[str, Any]) -> NoteId:
    """Carry out one planned step, returning the id of the note it touched.

    See core/write_plan.py for the decisions.
    """
    if isinstance(step, Convert):
        target = notetype_by_name(col, step.notetype)
        if target is None:
            raise ValueError(f"no notetype called {step.notetype!r}")
        convert_notetype(col, NoteId(step.note_id), target)
        return NoteId(step.note_id)
    elif isinstance(step, Update):
        note = col.get_note(NoteId(step.note_id))
        _write_fields_into(note, step.fields)
        note.tags = list(step.tags)
        col.update_note(note)
        return NoteId(step.note_id)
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
        return NoteId(note.id)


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

        # Per the design (docs/superpowers/specs/2026-09-04-...): if the
        # replacement result was unticked, the original note is untouched and
        # this transfer does not run at all.
        replace_output = next((o for o in outputs if o.action == "replace"), None)
        needs_schedule = replace_output is not None and any(o.ordinal_map for o in outputs)
        # A review-dialog edit can add, remove, or renumber clozes after
        # ordinal_map was computed at assemble() time; a stale map would
        # misattribute one fact's scheduling onto another. Bail out to
        # Anki's default card generation for the whole run rather than risk
        # a partial, wrong transfer.
        if needs_schedule and any(
            output.ordinal_map and not ordinal_map_is_current(output.note.text, output.ordinal_map)
            for output in outputs
        ):
            needs_schedule = False
        source_cards = (
            snapshot_cards(col.get_note(NoteId(replace_output.note.note_id)))
            if needs_schedule
            else {}
        )

        added_ids: list[NoteId] = []
        for step in plan:
            note_id = run_step(col, step, deck_id, notetype)
            if isinstance(step, Add):
                added_ids.append(note_id)

        if needs_schedule:
            expected_new = sum(1 for output in outputs if output.action != "replace")
            if len(added_ids) != expected_new:
                raise AssertionError(
                    f"expected {expected_new} added note ids for scheduling transfer, "
                    f"got {len(added_ids)}"
                )
            added_iter = iter(added_ids)
            output_note_ids = [
                NoteId(output.note.note_id) if output.action == "replace" else next(added_iter)
                for output in outputs
            ]
            destinations = [
                (note_id, carried_ordinals(output.ordinal_map, output.fresh_ordinals))
                for note_id, output in zip(output_note_ids, outputs)
                if output.ordinal_map
            ]
            schedule_steps = build_schedule_plan(
                replace_output.note.note_id, source_cards, destinations
            )
            apply_schedule_steps(col, schedule_steps)

        # Last, and regardless of whether the scheduling transfer ran: the
        # replaced note is the only one that can be left holding a card for an
        # ordinal it no longer clozes. Reading its cards now rather than the
        # snapshots taken earlier is what lets this stand alongside the
        # transfer -- anything the schedule plan already deleted is gone from
        # the note, so this finds nothing to repeat.
        if replace_output is not None:
            replaced = col.get_note(NoteId(replace_output.note.note_id))
            apply_schedule_steps(
                col,
                empty_card_steps(
                    note_id=int(replaced.id),
                    text=replace_output.note.text,
                    ords=[card.ord for card in replaced.cards()],
                ),
            )

        return col.merge_undo_entries(position)

    CollectionOp(parent=parent, op=op).success(on_success).run_in_background()
