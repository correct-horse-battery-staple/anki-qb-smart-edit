"""Deciding where a card's scheduling goes after T3 renumbers or relocates it.

Anki keys cards by (note_id, ord). When T3 renumbers a cloze, or moves it to a
new note, the physical card row Anki generates for the new ordinal is not the
row that held the old scheduling -- and on the note being replaced, a new
ordinal can even collide with a *different* old ordinal's row, so trusting
Anki's own card generation to carry history forward is not just incomplete,
it can silently misattribute one fact's history to another. This module has
no opinion on Anki's API; it only decides which (note, ord) gets which
snapshot, and which now-unneeded rows should go.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CardSnapshot:
    """Everything about a card's scheduling except its identity.

    A full clone of Anki's schedulable fields, not a curated subset: a card
    that was suspended, buried, or sitting in a filtered deck should still be
    that way after the split.
    """

    type: int
    queue: int
    due: int
    ivl: int
    factor: int
    reps: int
    lapses: int
    left: int
    odue: int
    odid: int
    flags: int


@dataclass(frozen=True)
class WriteSchedule:
    """Overwrite the card at (note_id, ord) with `snapshot`."""

    note_id: int
    ord: int
    snapshot: CardSnapshot


@dataclass(frozen=True)
class DeleteCard:
    """Remove the card at (note_id, ord): its fact moved elsewhere, or was dropped."""

    note_id: int
    ord: int


ScheduleStep = WriteSchedule | DeleteCard


def build_schedule_plan(
    source_note_id: int,
    source_cards: dict[int, CardSnapshot],
    destinations: list[tuple[int, dict[int, int]]],
) -> list[ScheduleStep]:
    """Where each source card's scheduling should end up, and what to drop.

    `source_cards` is keyed by ord (ordinal - 1) on the note the split started
    from. `destinations` is one (note_id, ordinal_map) pair per result that
    carries any clozes forward, where `ordinal_map` is old ordinal -> new
    ordinal, as produced by `normalize.assemble_cloze`.
    """
    steps: list[ScheduleStep] = []
    destination_positions: set[tuple[int, int]] = set()

    for dest_note_id, ordinal_map in destinations:
        for old_ordinal, new_ordinal in ordinal_map.items():
            source_pos = (source_note_id, old_ordinal - 1)
            dest_pos = (dest_note_id, new_ordinal - 1)
            destination_positions.add(dest_pos)
            if source_pos == dest_pos:
                continue  # already the right card in the right place
            if source_pos[1] not in source_cards:
                raise KeyError(
                    f"ordinal_map references original ordinal {old_ordinal}, "
                    "but no card snapshot exists for it"
                )
            steps.append(
                WriteSchedule(
                    note_id=dest_pos[0],
                    ord=dest_pos[1],
                    snapshot=source_cards[source_pos[1]],
                )
            )

    for ord_ in source_cards:
        if (source_note_id, ord_) not in destination_positions:
            steps.append(DeleteCard(note_id=source_note_id, ord=ord_))

    return steps
