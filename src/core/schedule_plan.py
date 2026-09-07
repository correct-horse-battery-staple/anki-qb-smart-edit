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

import dataclasses
from dataclasses import dataclass

from . import cloze


@dataclass(frozen=True)
class CardSnapshot:
    """Everything about a card's pre-FSRS scheduling, except its identity.

    Covers interval, ease, due date, reps/lapses, suspended/buried state, and
    filtered-deck membership -- a card that was suspended, buried, or sitting
    in a filtered deck should still be that way after the split. Does NOT
    cover FSRS's memory-state fields (not all Anki versions even have them;
    this add-on's floor is min_point_version 231000 / Anki 23.10) or revlog
    rows: Anki has no public API to migrate review-log entries onto a
    different card id, so a transferred card's Card Info review history
    starts empty even though its scheduling state carries over.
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


def normalize_filtered_deck(snapshot: CardSnapshot) -> CardSnapshot:
    """A card's scheduling as it should read once removed from a filtered deck.

    The destination card this snapshot is written onto is never actually placed
    in the source's filtered deck (see docs/anki-api-notes.md) -- cloning `odid`
    verbatim would leave a row whose did/odid disagree about whether it's
    filtered. A card that wasn't in a filtered deck (odid == 0) is returned
    unchanged.
    """
    if not snapshot.odid:
        return snapshot
    return dataclasses.replace(snapshot, due=snapshot.odue, odid=0, odue=0)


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


def ordinal_map_is_current(text: str, ordinal_map: dict[int, int]) -> bool:
    """Whether `ordinal_map`'s new ordinals still match what `text` actually clozes.

    A dialog edit can add, remove, or renumber clozes after `ordinal_map` was
    computed; using a stale map to move scheduling would misattribute it.
    """
    return set(cloze.ordinals_in_order(text)) == set(ordinal_map.values())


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
            if source_pos[1] not in source_cards:
                raise KeyError(
                    f"ordinal_map references original ordinal {old_ordinal}, "
                    "but no card snapshot exists for it"
                )
            if source_pos == dest_pos:
                continue  # already the right card in the right place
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
