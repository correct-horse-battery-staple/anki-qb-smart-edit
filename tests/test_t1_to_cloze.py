"""T1, A -> C: fold the answer into a cloze. See docs/proposal.md section 4."""

from core import cloze
from core.note_view import FieldRoles, NoteView
from core.transitions.t1_to_cloze import ToCloze

import samples

BASIC_ROLES = FieldRoles(front="Front", back="Back")
CLOZE_ROLES = FieldRoles(text="Text", extra="Back Extra")

T1 = ToCloze(cloze_notetype="Cloze", cloze_roles=CLOZE_ROLES)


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
    note = NoteView("Cloze", {"Text": "{{c1::x}}"}, CLOZE_ROLES, is_cloze=True)

    verdict = T1.applies(note)

    assert not verdict.ok
    assert "cloze" in verdict.reason


def test_does_not_apply_without_bold_on_the_front():
    verdict = T1.applies(basic_note("no bold here", "answer"))

    assert not verdict.ok
    assert "bold" in verdict.reason


def test_does_not_apply_with_an_empty_back():
    verdict = T1.applies(basic_note("<b>This thing</b> is nameless", ""))

    assert not verdict.ok
    assert "back" in verdict.reason


def test_applies_to_a_bolded_front_with_an_answer():
    assert T1.applies(basic_note("<b>This number</b> is smallest", "561")).ok


# --- the conversion --------------------------------------------------------


def test_the_answer_replaces_the_pronoun_and_the_pronoun_becomes_the_hint():
    note = basic_note("<b>This number</b> is the smallest Carmichael number", "561")

    output = T1.run(note)[0]

    assert output.note.text == (
        "{{c1::561::This number}} is the smallest Carmichael number"
    )


def test_the_note_is_converted_to_the_cloze_notetype_in_place():
    output = T1.run(basic_note("<b>This number</b> is smallest", "561"))[0]

    assert output.action == "replace"
    assert output.convert_to == "Cloze"
    assert output.note.note_id == 1
    assert output.note.is_cloze


def test_there_is_exactly_one_output():
    assert len(T1.run(basic_note("<b>This number</b> is smallest", "561"))) == 1


def test_underlined_runs_become_further_clozes_in_document_order():
    note = basic_note(samples.ZEEMAN_FRONT, samples.ZEEMAN_BACK)

    output = T1.run(note)[0]

    assert output.note.text.startswith(
        "{{c1::Zeeman slowers::These devices}} were first built by Harold Metcalf "
        "and {{c2::William Phillips}} in 1982"
    )


def test_formatting_inside_a_new_cloze_is_stripped():
    # The back is "<u>Zeeman slower</u>s": the underline marked a future cloze
    # target and has now served its purpose.
    output = T1.run(basic_note(samples.ZEEMAN_FRONT, samples.ZEEMAN_BACK))[0]

    assert "<u>" not in output.note.text.split("}}")[0]


def test_every_block_of_the_front_is_carried_into_the_text():
    output = T1.run(basic_note(samples.ZEEMAN_FRONT, samples.ZEEMAN_BACK))[0]

    assert output.note.text.endswith("were used to cool a beam of sodium")
    assert "<br><br>" in output.note.text


def test_a_break_inside_the_bolded_run_does_not_end_up_in_the_hint():
    # "<b>this value<br></b>" — the break separates blocks, it is not the hint.
    note = basic_note(samples.DENSITY_FRONT, samples.DENSITY_BACK)

    output = T1.run(note)[0]
    # The underlined "overdensity" comes first in the sentence, so the pronoun's
    # marker is not the first one in the text — find it by ordinal.
    answer = next(m for m in cloze.find_markers(output.note.text) if m.ordinal == 1)

    assert answer.hint == "this value"
    assert answer.text == "~200 (times the critical density)"


def test_the_first_line_of_the_back_is_the_answer_and_the_rest_is_back_extra():
    note = basic_note(samples.MATTHEWS_FRONT, samples.MATTHEWS_BACK)

    output = T1.run(note)[0]

    assert cloze.find_markers(output.note.text)[0].text == "Brian Matthews"
    assert output.note.extra == "Matthews correlation coefficient"


def test_a_single_line_back_leaves_the_extra_field_empty():
    output = T1.run(basic_note("<b>This number</b> is smallest", "561"))[0]

    assert output.note.extra == ""


def test_further_bold_runs_are_treated_like_underlines():
    note = basic_note("<b>This person</b> wrote <b>Hamlet</b>", "Shakespeare")

    output = T1.run(note)[0]

    assert output.note.text == "{{c1::Shakespeare::This person}} wrote {{c2::Hamlet}}"


def test_tags_are_carried_over():
    output = T1.run(basic_note("<b>This</b> x", "y", tags=["maths"]))[0]

    assert output.note.tags == ["maths"]


def test_a_hint_containing_a_colon_pair_is_made_safe():
    note = basic_note("<b>This::thing</b> is odd", "answer")

    output = T1.run(note)[0]

    assert cloze.find_markers(output.note.text)[0].hint == "This thing"


# --- the two behaviour switches --------------------------------------------


def test_extra_bold_can_be_left_alone_instead_of_clozed():
    t1 = ToCloze("Cloze", CLOZE_ROLES, extra_bold="ignore")
    note = basic_note("<b>This person</b> wrote <b>Hamlet</b>", "Shakespeare")

    output = t1.run(note)[0]

    assert output.note.text == "{{c1::Shakespeare::This person}} wrote <b>Hamlet</b>"


def test_ignoring_extra_bold_does_not_spare_underlines():
    t1 = ToCloze("Cloze", CLOZE_ROLES, extra_bold="ignore")

    output = t1.run(basic_note(samples.ZEEMAN_FRONT, samples.ZEEMAN_BACK))[0]

    assert "{{c2::William Phillips}}" in output.note.text


def test_the_whole_back_can_go_into_the_cloze_instead_of_back_extra():
    t1 = ToCloze("Cloze", CLOZE_ROLES, back_tail="cloze")
    note = basic_note(samples.MATTHEWS_FRONT, samples.MATTHEWS_BACK)

    output = t1.run(note)[0]

    assert cloze.find_markers(output.note.text)[0].text == (
        "Brian Matthews<br>Matthews correlation coefficient"
    )
    assert output.note.extra == ""


def test_the_transition_describes_itself():
    assert T1.id == "t1"
    assert T1.label
    assert T1.description
