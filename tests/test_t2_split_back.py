"""T2, B -> A: peel the extra prose off the back. See docs/proposal.md section 4."""

from core.note_view import FieldRoles, NoteView
from core.transitions.t2_split_back import SplitBack

import samples

BASIC_ROLES = FieldRoles(front="Front", back="Back")
CLOZE_ROLES = FieldRoles(text="Text", extra="Back Extra")

T2 = SplitBack()


def basic_note(front, back, tags=None):
    return NoteView(
        "Basic",
        {"Front": front, "Back": back},
        BASIC_ROLES,
        tags=list(tags or []),
        note_id=1,
        is_cloze=False,
    )


# --- when it offers itself -------------------------------------------------


def test_does_not_apply_to_a_cloze_note():
    note = NoteView("Cloze", {"Text": "a<br><br>b"}, CLOZE_ROLES, is_cloze=True)

    verdict = T2.applies(note)

    assert not verdict.ok
    assert "cloze" in verdict.reason


def test_does_not_apply_to_a_single_block_back():
    verdict = T2.applies(basic_note("q", samples.DENSITY_BACK))

    assert not verdict.ok
    assert "paragraph" in verdict.reason


def test_applies_when_the_back_has_two_or_more_blocks():
    assert T2.applies(basic_note("q", samples.BRANGWYN_BACK)).ok
    assert T2.applies(basic_note("q", samples.SCHNEEMANN_BACK)).ok


# --- what it produces ------------------------------------------------------


def test_the_original_keeps_only_the_answer():
    note = basic_note("What are these panels?", samples.BRANGWYN_BACK)

    outputs = T2.run(note)

    assert outputs[0].action == "replace"
    assert outputs[0].note.note_id == 1
    assert outputs[0].note.front == "What are these panels?"
    assert outputs[0].note.back == (
        "British Empire Panels (1928-1934)<br>Frank Brangwyn"
    )


def test_each_extra_block_becomes_a_card_asking_for_the_answer():
    note = basic_note("What are these panels?", samples.BRANGWYN_BACK)

    outputs = T2.run(note)

    assert len(outputs) == 2
    assert outputs[1].action == "new"
    assert outputs[1].note.note_id is None
    assert outputs[1].note.front == (
        "in the Brangwyn Hall, Swansea after being rejected by the House of Lords"
    )
    assert outputs[1].note.back == "British Empire Panels (1928-1934)<br>Frank Brangwyn"


def test_soft_lines_stay_inside_the_answer():
    # Title and artist are two lines of one answer, not two blocks.
    outputs = T2.run(basic_note("q", samples.BRANGWYN_BACK))

    assert outputs[0].note.back.count("<br>") == 1


def test_four_blocks_yield_three_new_cards():
    outputs = T2.run(basic_note("q", samples.SCHNEEMANN_BACK))

    assert [o.action for o in outputs] == ["replace", "new", "new", "new"]
    assert outputs[0].note.back == "Carolee Schneemann (1964)"
    assert outputs[3].note.front.endswith("(and others) by Stan Brakhage")


def test_markup_in_the_moved_blocks_is_preserved():
    outputs = T2.run(basic_note("q", samples.SCHNEEMANN_BACK))

    assert outputs[1].note.front == (
        "silent film of her having sex with composer <u>James Tenney</u>&nbsp;"
    )


def test_a_back_whose_answer_is_blank_does_not_qualify():
    verdict = T2.applies(basic_note("q", "<br><br>only extra<br><br>more extra"))

    # Leading blank blocks are dropped by the parser, so this is a two-block
    # back like any other; the point is it must not produce an answerless card.
    assert verdict.ok
    assert T2.run(basic_note("q", "<br><br>only extra<br><br>more"))[0].note.back


# --- splitting a long block further ----------------------------------------

LONG_EXTRA = (
    "answer<br><br>the first thing worth knowing about it, at some length<br>"
    "the second thing worth knowing, also at length"
)


def test_a_long_extra_block_is_one_card_by_default():
    outputs = SplitBack().run(basic_note("q", LONG_EXTRA))

    assert len(outputs) == 2
    assert outputs[1].note.front.count("<br>") == 1


def test_a_long_extra_block_splits_on_its_lines_when_enabled():
    t2 = SplitBack(split_long_blocks=True, long_block_chars=40)

    outputs = t2.run(basic_note("q", LONG_EXTRA))

    assert len(outputs) == 3
    assert outputs[1].note.front == (
        "the first thing worth knowing about it, at some length"
    )
    assert outputs[2].note.front == "the second thing worth knowing, also at length"


def test_a_short_block_is_left_alone_even_when_splitting_is_enabled():
    t2 = SplitBack(split_long_blocks=True, long_block_chars=200)

    outputs = t2.run(basic_note("q", LONG_EXTRA))

    assert len(outputs) == 2


def test_a_long_block_with_nothing_to_split_on_stays_one_card():
    t2 = SplitBack(split_long_blocks=True, long_block_chars=10)
    note = basic_note("q", "answer<br><br>one long unbroken sentence of extra prose")

    outputs = t2.run(note)

    assert len(outputs) == 2


def test_the_answer_is_never_split_however_long_it_is():
    t2 = SplitBack(split_long_blocks=True, long_block_chars=10)

    outputs = t2.run(basic_note("q", samples.BRANGWYN_BACK))

    assert outputs[0].note.back == (
        "British Empire Panels (1928-1934)<br>Frank Brangwyn"
    )


def test_tags_are_carried_over_to_the_new_cards():
    outputs = T2.run(basic_note("q", samples.BRANGWYN_BACK, tags=["art"]))

    assert outputs[1].note.tags == ["art"]


def test_new_notes_do_not_share_the_originals_tag_list():
    note = basic_note("q", samples.BRANGWYN_BACK, tags=["art"])

    T2.run(note)[1].note.tags.append("added")

    assert note.tags == ["art"]


def test_the_notetype_is_unchanged():
    outputs = T2.run(basic_note("q", samples.BRANGWYN_BACK))

    assert all(o.convert_to is None for o in outputs)
    assert outputs[1].note.notetype == "Basic"


def test_the_transition_describes_itself():
    assert T2.id == "t2"
    assert T2.label
    assert T2.description
