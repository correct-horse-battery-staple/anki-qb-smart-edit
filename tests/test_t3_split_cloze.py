"""T3, C -> C: split a multi-paragraph cloze. See docs/proposal.md section 4."""

from core.note_view import FieldRoles, NoteView
from core.transitions.t3_split_cloze import SplitCloze

import samples

CLOZE_ROLES = FieldRoles(text="Text", extra="Back Extra")
BASIC_ROLES = FieldRoles(front="Front", back="Back")

T3 = SplitCloze()


def cloze_note(text, extra="", tags=None):
    return NoteView(
        "Cloze",
        {"Text": text, "Back Extra": extra},
        CLOZE_ROLES,
        tags=list(tags or []),
        note_id=1,
        is_cloze=True,
    )


# --- when it offers itself -------------------------------------------------


def test_does_not_apply_to_a_front_back_note():
    note = NoteView("Basic", {"Front": "q", "Back": "a"}, BASIC_ROLES)

    verdict = T3.applies(note)

    assert not verdict.ok
    assert "cloze" in verdict.reason


def test_does_not_apply_when_anki_says_the_notetype_is_not_cloze():
    # A front/back note with a paragraph-heavy field, and a config that maps a
    # text role onto it. It is still not a cloze note.
    note = NoteView(
        "Basic",
        {"Text": "one<br><br>two<br><br>three"},
        CLOZE_ROLES,
        is_cloze=False,
    )

    verdict = T3.applies(note)

    assert not verdict.ok
    assert "cloze" in verdict.reason


def test_does_not_apply_to_a_cloze_with_only_two_blocks():
    verdict = T3.applies(cloze_note("{{c1::key}}<br><br>{{c2::one fact}}"))

    assert not verdict.ok
    assert "2" in verdict.reason


def test_applies_to_a_cloze_with_three_or_more_blocks():
    assert T3.applies(cloze_note(samples.FISHER_TEXT)).ok
    assert T3.applies(cloze_note(samples.IAIA_TEXT)).ok


# --- what it produces ------------------------------------------------------


def test_one_output_per_secondary_block():
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert len(outputs) == 3


def test_the_first_output_replaces_the_original_and_the_rest_are_new():
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert [o.action for o in outputs] == ["replace", "new", "new"]
    assert outputs[0].note.note_id == 1
    assert outputs[1].note.note_id is None


def test_each_output_is_the_key_fact_plus_one_secondary_block():
    outputs = T3.run(cloze_note(samples.IAIA_TEXT))

    assert outputs[0].note.text == (
        "{{c1::Iaia}} was a Greek female&nbsp;painter from the time of Terence known "
        "for painting woman's portraits<br><br>is mentioned in "
        "{{c2::<i>Natural History</i>}}&nbsp;by {{c3::Pliny the Elder}} and&nbsp;"
        "{{c4::<i>De mulieribus claris</i>}} by {{c5::Boccaccio}}"
    )
    assert outputs[1].note.text == (
        "{{c1::Iaia}} was a Greek female&nbsp;painter from the time of Terence known "
        "for painting woman's portraits<br><br>has a frequently miswritten name"
    )


def test_a_secondary_block_with_no_cloze_of_its_own_is_still_promoted():
    # Iaia's third block has no marker, but paired with the key fact it is a card.
    outputs = T3.run(cloze_note(samples.IAIA_TEXT))

    assert len(outputs) == 2
    assert outputs[1].note.text.endswith("has a frequently miswritten name")


def test_ordinals_are_renumbered_per_output():
    from core import cloze

    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    for output in outputs:
        ordinals = cloze.ordinals_in_order(output.note.text)
        assert ordinals == list(range(1, len(ordinals) + 1)), output.note.text


def test_a_repeated_ordinal_stays_repeated():
    from core import cloze

    # Fisher's key block and his third block both mention {{c2::Fisher}}.
    third = T3.run(cloze_note(samples.FISHER_TEXT))[1].note.text

    assert [m.ordinal for m in cloze.find_markers(third)] == [1, 2, 2, 3, 4]


def test_an_output_with_no_cloze_at_all_is_dropped():
    note = cloze_note("no cloze here<br><br>none either<br><br>{{c1::but here}}")

    outputs = T3.run(note)

    assert len(outputs) == 1
    assert outputs[0].action == "replace"
    assert outputs[0].note.text.endswith("{{c1::but here}}")


def test_div_markup_is_carried_into_the_outputs():
    outputs = T3.run(cloze_note(samples.GAMETOPHYTIC_TEXT))

    assert len(outputs) == 3
    assert "<div>-relies on the haploid genotype</div>" in outputs[0].note.text


def test_extra_field_and_tags_are_inherited():
    note = cloze_note(samples.IAIA_TEXT, extra="Pliny, NH 35", tags=["art", "rome"])

    outputs = T3.run(note)

    assert [o.note.extra for o in outputs] == ["Pliny, NH 35", "Pliny, NH 35"]
    assert [o.note.tags for o in outputs] == [["art", "rome"], ["art", "rome"]]


def test_new_notes_do_not_share_the_originals_tag_list():
    note = cloze_note(samples.IAIA_TEXT, tags=["art"])

    outputs = T3.run(note)
    outputs[1].note.tags.append("added")

    assert note.tags == ["art"]


def test_the_transition_describes_itself():
    assert T3.id == "t3"
    assert T3.label
    assert T3.description
