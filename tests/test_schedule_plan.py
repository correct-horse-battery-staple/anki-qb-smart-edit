import pytest

from core.schedule_plan import (
    CardSnapshot,
    DeleteCard,
    WriteSchedule,
    build_schedule_plan,
    carried_ordinals,
    empty_card_steps,
    normalize_filtered_deck,
    ordinal_map_is_current,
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


def test_writes_are_ordered_before_deletes():
    snap_a = snapshot()
    snap_b = snapshot(due=99)
    source_cards = {0: snap_a, 5: snap_b}

    steps = build_schedule_plan(
        source_note_id=1,
        source_cards=source_cards,
        destinations=[(2, {1: 1})],  # moves ord 0's fact to note 2; ord 5 is dropped entirely
    )

    write_positions = [i for i, s in enumerate(steps) if isinstance(s, WriteSchedule)]
    delete_positions = [i for i, s in enumerate(steps) if isinstance(s, DeleteCard)]
    assert max(write_positions, default=-1) < min(delete_positions, default=len(steps))


# --- ordinal_map_is_current -------------------------------------------------


def test_ordinal_map_matching_the_texts_actual_ordinals_is_current():
    text = "{{c1::alpha}} {{c2::beta}}"
    assert ordinal_map_is_current(text, {1: 1, 2: 2}) is True


def test_ordinal_map_naming_a_deleted_ordinal_is_not_current():
    # The map still claims ordinal 2 landed somewhere, but the dialog edit
    # removed that cloze from the text entirely.
    text = "{{c1::alpha}}"
    assert ordinal_map_is_current(text, {1: 1, 2: 2}) is False


def test_ordinal_map_missing_an_added_ordinal_is_not_current():
    # The dialog edit added a new cloze that the map was never computed for.
    text = "{{c1::alpha}} {{c2::beta}}"
    assert ordinal_map_is_current(text, {1: 1}) is False


# --- normalize_filtered_deck -------------------------------------------------


def test_normalize_filtered_deck_leaves_a_non_filtered_snapshot_unchanged():
    snap = snapshot(odid=0, odue=0)
    assert normalize_filtered_deck(snap) == snap


def test_normalize_filtered_deck_resolves_a_filtered_snapshot():
    snap = snapshot(due=100, odue=555, odid=42)

    normalized = normalize_filtered_deck(snap)

    assert normalized.due == 555
    assert normalized.odid == 0
    assert normalized.odue == 0


def test_a_card_whose_ordinal_the_text_no_longer_clozes_is_deleted():
    steps = empty_card_steps(
        note_id=1,
        text="{{c1::key}} fact, {{c2::and}} one more",
        ords=[0, 1, 2, 3],
    )

    assert steps == [DeleteCard(note_id=1, ord=2), DeleteCard(note_id=1, ord=3)]


def test_cards_matching_the_texts_ordinals_produce_no_steps():
    steps = empty_card_steps(
        note_id=1,
        text="{{c1::key}} fact, {{c2::and}} one more",
        ords=[0, 1],
    )

    assert steps == []


def test_text_with_no_markers_deletes_nothing_rather_than_emptying_the_note():
    # Every card would be "empty", and removing the last card removes the note.
    steps = empty_card_steps(note_id=1, text="no clozes at all", ords=[0, 1])

    assert steps == []


def test_an_ordinal_the_text_clozes_with_no_card_yet_is_ignored():
    # Anki generates the card for a newly added ordinal; nothing to delete.
    steps = empty_card_steps(note_id=1, text="{{c1::a}} {{c2::b}}", ords=[0])

    assert steps == []


def test_a_repeated_ordinal_keeps_its_single_card():
    steps = empty_card_steps(note_id=1, text="{{c1::a}} and {{c1::a}} again", ords=[0, 1])

    assert steps == [DeleteCard(note_id=1, ord=1)]


def test_a_gap_in_the_texts_ordinals_keeps_the_cards_that_are_still_clozed():
    # Nothing renumbers here: c1 and c3 are what the text asks, so ord 1 goes.
    steps = empty_card_steps(note_id=1, text="{{c1::a}} {{c3::c}}", ords=[0, 1, 2])

    assert steps == [DeleteCard(note_id=1, ord=1)]


def test_carried_ordinals_drops_the_ones_marked_fresh():
    # T3's keeping card: the key fact's ordinals stay in the map so the
    # currency check still passes, but their cards start new.
    assert carried_ordinals({3: 1, 2: 2, 8: 3}, frozenset({1, 2})) == {8: 3}


def test_carried_ordinals_keeps_the_whole_map_when_nothing_is_fresh():
    assert carried_ordinals({6: 1, 7: 2}, frozenset()) == {6: 1, 7: 2}


def test_a_destination_carrying_only_some_ordinals_leaves_the_rest_unscheduled():
    snap_a = snapshot(due=1)
    snap_b = snapshot(due=2)

    steps = build_schedule_plan(
        source_note_id=1,
        source_cards={0: snap_a, 1: snap_b},
        # Added note 2 keeps old ordinal 1 clozed but does not carry it.
        destinations=[(1, {1: 1, 2: 2}), (2, {2: 1})],
    )

    assert [step for step in steps if step.note_id == 2] == [
        WriteSchedule(note_id=2, ord=0, snapshot=snap_b)
    ]
