"""Role-resolved access to a note's fields. Nothing here knows about Anki."""

import pytest

from core.note_view import FieldRoles, NoteView

CLOZE_ROLES = FieldRoles(text="Text", extra="Back Extra")
BASIC_ROLES = FieldRoles(front="Front", back="Back")


def test_a_field_is_read_by_role():
    note = NoteView("Cloze", {"Text": "hello", "Back Extra": "source"}, CLOZE_ROLES)

    assert note.text == "hello"
    assert note.extra == "source"


def test_an_unmapped_role_reads_as_empty():
    note = NoteView("Basic", {"Front": "q", "Back": "a"}, BASIC_ROLES)

    assert note.text == ""


def test_a_mapped_but_missing_field_reads_as_empty():
    note = NoteView("Cloze", {"Text": "hello"}, CLOZE_ROLES)

    assert note.extra == ""


def test_whether_a_note_is_cloze_comes_from_anki_not_from_the_field_roles():
    # Config decides which field plays which role; only Anki knows whether the
    # notetype actually generates cloze cards. A front/back note must never be
    # treated as a cloze note because someone mapped a text role onto it.
    assert NoteView("Cloze", {"Text": ""}, CLOZE_ROLES, is_cloze=True).is_cloze
    assert not NoteView("Odd basic", {"Text": ""}, CLOZE_ROLES, is_cloze=False).is_cloze


def test_a_note_is_not_cloze_unless_it_is_said_to_be():
    assert not NoteView("Basic", {"Front": ""}, BASIC_ROLES).is_cloze


def test_with_fields_carries_the_cloze_flag():
    note = NoteView("Cloze", {"Text": "a"}, CLOZE_ROLES, is_cloze=True)

    assert note.with_fields(text="b").is_cloze


def test_with_fields_returns_a_copy_leaving_the_original_alone():
    note = NoteView("Cloze", {"Text": "before"}, CLOZE_ROLES, tags=["art"])

    changed = note.with_fields(text="after")

    assert changed.text == "after"
    assert note.text == "before"
    assert changed.tags == ["art"]
    assert changed.tags is not note.tags


def test_with_fields_rejects_a_role_the_notetype_does_not_have():
    note = NoteView("Basic", {"Front": "q"}, BASIC_ROLES)

    with pytest.raises(KeyError):
        note.with_fields(text="x")


def test_fields_not_mentioned_are_carried_over_untouched():
    note = NoteView("Cloze", {"Text": "t", "Back Extra": "e"}, CLOZE_ROLES)

    assert note.with_fields(text="new").fields["Back Extra"] == "e"
