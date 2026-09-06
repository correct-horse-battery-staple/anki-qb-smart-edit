import pytest

from core.schedule_plan import (
    CardSnapshot,
    DeleteCard,
    WriteSchedule,
    build_schedule_plan,
)


def snapshot(**overrides):
    base = dict(
        type=2, queue=2, due=100, ivl=10, factor=2500,
        reps=3, lapses=0, left=0, odue=0, odid=0, flags=0,
    )
    base.update(overrides)
    return CardSnapshot(**base)


def test_an_ordinal_kept_at_the_same_position_produces_no_steps():
    snap = snapshot()
    source_cards = {0: snap}  # ord 0 = old ordinal 1

    steps = build_schedule_plan(
        source_note_id=1,
        source_cards=source_cards,
        destinations=[(1, {1: 1})],  # note 1, ordinal 1 -> 1: same (note, ord)
    )

    assert steps == []


def test_a_renumbered_ordinal_on_the_same_note_moves_its_scheduling():
    # old ordinal 3 (ord 2) becomes new ordinal 1 (ord 0) on the same note.
    snap = snapshot(due=500, ivl=20)
    source_cards = {2: snap}

    steps = build_schedule_plan(
        source_note_id=1,
        source_cards=source_cards,
        destinations=[(1, {3: 1})],
    )

    assert set(steps) == {
        WriteSchedule(note_id=1, ord=0, snapshot=snap),
        DeleteCard(note_id=1, ord=2),
    }


def test_a_renumbered_ordinal_colliding_with_another_slot_is_not_deleted_after_being_written():
    # old ordinal 1 (ord 0) moves to new ordinal 3 (ord 2); old ordinal 3
    # (ord 2) moves to new ordinal 1 (ord 0). Rows (1, 0) and (1, 2) are each
    # simultaneously a source and a destination.
    snap_a = snapshot(due=1)
    snap_b = snapshot(due=2)
    source_cards = {0: snap_a, 2: snap_b}

    steps = build_schedule_plan(
        source_note_id=1,
        source_cards=source_cards,
        destinations=[(1, {1: 3, 3: 1})],
    )

    assert set(steps) == {
        WriteSchedule(note_id=1, ord=2, snapshot=snap_a),
        WriteSchedule(note_id=1, ord=0, snapshot=snap_b),
    }


def test_an_ordinal_moved_to_a_new_note_carries_its_scheduling_and_drops_the_old_card():
    snap = snapshot(due=42)
    source_cards = {4: snap}  # ord 4 = old ordinal 5

    steps = build_schedule_plan(
        source_note_id=1,
        source_cards=source_cards,
        destinations=[(2, {5: 1})],  # lands on new note 2 as ordinal 1
    )

    assert set(steps) == {
        WriteSchedule(note_id=2, ord=0, snapshot=snap),
        DeleteCard(note_id=1, ord=4),
    }


def test_an_ordinal_with_no_destination_anywhere_is_deleted():
    snap = snapshot()
    source_cards = {6: snap}

    steps = build_schedule_plan(
        source_note_id=1,
        source_cards=source_cards,
        destinations=[],
    )

    assert steps == [DeleteCard(note_id=1, ord=6)]


def test_two_ordinals_landing_on_the_same_destination_note_both_get_written():
    snap_a = snapshot(due=1)
    snap_b = snapshot(due=2)
    source_cards = {0: snap_a, 1: snap_b}

    steps = build_schedule_plan(
        source_note_id=1,
        source_cards=source_cards,
        destinations=[(2, {1: 1, 2: 2})],
    )

    assert set(steps) == {
        WriteSchedule(note_id=2, ord=0, snapshot=snap_a),
        WriteSchedule(note_id=2, ord=1, snapshot=snap_b),
        DeleteCard(note_id=1, ord=0),
        DeleteCard(note_id=1, ord=1),
    }


def test_a_missing_source_snapshot_raises():
    with pytest.raises(KeyError):
        build_schedule_plan(
            source_note_id=1,
            source_cards={},
            destinations=[(1, {1: 2})],
        )


def test_an_identity_mapped_ordinal_with_missing_snapshot_raises():
    """Missing snapshot should raise even for identity mappings (source_pos == dest_pos)."""
    with pytest.raises(KeyError):
        build_schedule_plan(
            source_note_id=1,
            source_cards={},
            destinations=[(1, {1: 1})],  # identity: note 1, ordinal 1 -> 1
        )
