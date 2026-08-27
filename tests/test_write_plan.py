"""What the write path decides to do, before anything touches the collection."""

from core.note_view import FieldRoles, NoteView
from core.transition import Output
from core.write_plan import Add, Convert, Update, build_plan

BASIC_ROLES = FieldRoles(front="Front", back="Back")
CLOZE_ROLES = FieldRoles(text="Text", extra="Back Extra")


def basic(note_id=None, tags=None):
    return NoteView(
        "Basic",
        {"Front": "q", "Back": "a"},
        BASIC_ROLES,
        tags=list(tags or []),
        note_id=note_id,
    )


def test_a_replaced_note_becomes_an_update():
    plan = build_plan([Output(basic(note_id=7), "replace")], marker_tag=None)

    assert plan == [Update(note_id=7, fields={"Front": "q", "Back": "a"}, tags=[])]


def test_a_new_note_becomes_an_add():
    plan = build_plan([Output(basic(), "new")], marker_tag=None)

    assert plan == [Add(notetype=None, fields={"Front": "q", "Back": "a"}, tags=[])]


def test_a_conversion_is_planned_before_the_fields_are_written():
    # After a notetype change the note has different fields, so the update has
    # to come second and be written to a freshly read note.
    output = Output(basic(note_id=7), "replace", convert_to="Cloze")

    plan = build_plan([output], marker_tag=None)

    assert [type(step) for step in plan] == [Convert, Update]
    assert plan[0] == Convert(note_id=7, notetype="Cloze")


def test_the_marker_tag_goes_on_new_notes():
    plan = build_plan([Output(basic(), "new")], marker_tag="smart-edit::t3")

    assert plan[0].tags == ["smart-edit::t3"]


def test_the_marker_tag_goes_on_the_replaced_note_too():
    plan = build_plan([Output(basic(note_id=7), "replace")], marker_tag="smart-edit::t3")

    assert plan[0].tags == ["smart-edit::t3"]


def test_the_replaced_note_can_be_left_untagged():
    outputs = [Output(basic(note_id=7), "replace"), Output(basic(), "new")]

    plan = build_plan(outputs, marker_tag="smart-edit::t3", tag_replaced=False)

    assert plan[0].tags == []
    assert plan[1].tags == ["smart-edit::t3"]


def test_tagging_can_be_turned_off_entirely():
    outputs = [Output(basic(note_id=7), "replace"), Output(basic(), "new")]

    plan = build_plan(outputs, marker_tag=None)

    assert [step.tags for step in plan] == [[], []]


def test_a_tag_the_note_already_has_is_not_repeated():
    note = basic(note_id=7, tags=["art", "smart-edit::t3"])

    plan = build_plan([Output(note, "replace")], marker_tag="smart-edit::t3")

    assert plan[0].tags == ["art", "smart-edit::t3"]


def test_a_note_that_has_been_through_another_transition_keeps_both_tags():
    note = basic(note_id=7, tags=["smart-edit::t2"])

    plan = build_plan([Output(note, "replace")], marker_tag="smart-edit::t1")

    assert plan[0].tags == ["smart-edit::t2", "smart-edit::t1"]


def test_a_converted_note_carries_its_new_notetype_into_the_add():
    output = Output(
        NoteView("Cloze", {"Text": "t"}, CLOZE_ROLES, is_cloze=True), "new", convert_to="Cloze"
    )

    plan = build_plan([output], marker_tag=None)

    assert plan[0] == Add(notetype="Cloze", fields={"Text": "t"}, tags=[])


def test_a_whole_transition_is_planned_in_order():
    outputs = [
        Output(basic(note_id=7), "replace"),
        Output(basic(), "new"),
        Output(basic(), "new"),
    ]

    plan = build_plan(outputs, marker_tag=None)

    assert [type(step) for step in plan] == [Update, Add, Add]
