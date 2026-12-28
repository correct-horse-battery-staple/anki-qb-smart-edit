"""A transition's result as the dialog shows it: shared text, then choices."""

import pytest

from core import cloze
from core.note_view import FieldRoles, NoteView
from core.transitions.t1_to_cloze import ToCloze
from core.transitions.t2_split_back import SplitBack
from core.transitions.t3_split_cloze import SplitCloze

import samples

BASIC_ROLES = FieldRoles(front="Front", back="Back")
CLOZE_ROLES = FieldRoles(text="Text", extra="Back Extra")


def cloze_note(text, extra=""):
    return NoteView(
        "Cloze",
        {"Text": text, "Back Extra": extra},
        CLOZE_ROLES,
        note_id=1,
        is_cloze=True,
    )


def basic_note(front, back):
    return NoteView("Basic", {"Front": front, "Back": back}, BASIC_ROLES, note_id=1)


# --- T3: the key fact is shared, each later paragraph is a choice -----------


def test_t3_shares_the_key_fact_and_offers_the_rest():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    assert proposal.shared.startswith(
        "{{c3::<i>The Design of Experiments</i>}} (1935):"
    )
    assert len(proposal.parts) == 3
    assert proposal.parts[0].html.startswith("-introduced the concept")


def test_every_part_starts_as_its_own_unmerged_slot():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    assert len(proposal.slots) == 3
    assert all(len(slot.parts) == 1 for slot in proposal.slots)
    assert len(proposal.outputs()) == 3


def test_editing_a_part_shows_up_in_its_card():
    # Editing a Part in place (as the transition originally proposed it, not
    # through a Slot) shows up in the assembled output -- Slots hold a
    # reference to the same Part objects, not copies.
    proposal = SplitCloze().propose(
        cloze_note("{{c1::key}}<br><br>{{c2::first}} fact<br><br>{{c3::second}} fact")
    )

    proposal.parts[1].html = "was {{c9::left-handed}}"

    assert proposal.outputs()[1].note.text.endswith("was {{c2::left-handed}}")


def test_editing_the_shared_part_shows_up_in_every_card():
    proposal = SplitCloze().propose(cloze_note(samples.IAIA_TEXT))

    proposal.shared = "{{c1::Iaia}} was a painter"

    assert all("was a painter" in o.note.text for o in proposal.outputs())


# --- the normalisation the shared part makes possible ----------------------


def test_the_shared_fact_is_unclozed_on_a_card_that_asks_more_than_one_fact():
    # outputs[2]'s block asks one thing of its own and so keeps the shared fact
    # clozed; see test_t3_split_cloze.py for that exception.
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    outputs = proposal.outputs()

    assert outputs[0].note.text.startswith(
        "{{c1::<i>The Design of Experiments</i>}} (1935):<br>-was written by&nbsp;"
        "{{c2::Ronald Fisher}}<br><br>"
    )
    assert outputs[1].note.text.startswith(
        "<i>The Design of Experiments</i> (1935):<br>-was written by&nbsp;"
        "Ronald Fisher<br><br>"
    )


def test_a_cloze_added_to_the_shared_text_is_asked_on_the_replacement_only():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    proposal.shared = "{{c9::Fisher}}'s book"

    outputs = proposal.outputs()
    assert outputs[0].note.text.startswith("{{c1::Fisher}}'s book<br><br>")
    assert all(o.note.text.startswith("Fisher's book<br><br>") for o in outputs[1:])


def test_the_numbering_of_a_card_does_not_move_when_other_slots_are_merged():
    # The shared text is read first on every card, so a card's ordinals depend
    # on its own slot alone -- merging slots after it cannot move them.
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))
    before = cloze.ordinals_in_order(proposal.outputs()[0].note.text)

    proposal.merge(1, "next")  # combines slots 1 and 2, leaving slot 0 alone

    after = cloze.ordinals_in_order(proposal.outputs()[0].note.text)
    assert after == before


def test_every_card_is_numbered_contiguously_from_one():
    proposal = SplitCloze().propose(cloze_note(samples.GAMETOPHYTIC_TEXT))

    for output in proposal.outputs():
        ordinals = cloze.ordinals_in_order(output.note.text)
        assert ordinals == list(range(1, len(ordinals) + 1))


# --- T2: the answer is shared, each extra paragraph is a choice -------------


def test_t2_shares_the_answer_and_offers_the_extra_paragraphs():
    proposal = SplitBack().propose(basic_note("q", samples.SCHNEEMANN_BACK))

    assert proposal.shared == "Carolee Schneemann (1964)"
    assert len(proposal.parts) == 3


def test_t2_trims_the_original_even_with_nothing_else_selected():
    # The original losing its extra prose happens whether or not any new
    # cards are produced alongside it. The live dialog can no longer reach
    # zero slots (merging never reduces the count below one), so this calls
    # assemble() directly to pin the underlying function's own contract.
    proposal = SplitBack().propose(basic_note("q", samples.BRANGWYN_BACK))

    outputs = proposal.assemble(proposal.shared, [])

    assert [o.action for o in outputs] == ["replace"]
    assert outputs[0].note.back == "British Empire Panels (1928-1934)<br>Frank Brangwyn"


def test_t2_new_cards_ask_for_the_shared_answer():
    proposal = SplitBack().propose(basic_note("q", samples.BRANGWYN_BACK))

    outputs = proposal.outputs()

    assert outputs[1].note.back == proposal.shared
    assert outputs[1].note.front.startswith("in the Brangwyn Hall")


def test_t2_outputs_carry_their_slot_index():
    proposal = SplitBack().propose(basic_note("q", samples.SCHNEEMANN_BACK))

    outputs = proposal.outputs()

    assert outputs[0].slot_index is None  # the replace card, not slot-derived
    assert [o.slot_index for o in outputs[1:]] == [0, 1, 2]


def test_t3_outputs_carry_their_slot_index():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    outputs = proposal.outputs()

    assert [o.slot_index for o in outputs] == [0, 1, 2]


# --- T1: one card, nothing shared ------------------------------------------


def test_t1_offers_a_single_part_and_shares_nothing():
    t1 = ToCloze("Cloze", CLOZE_ROLES)

    proposal = t1.propose(basic_note("<b>This number</b> is smallest", "561"))

    assert proposal.shared == ""
    assert len(proposal.parts) == 1
    assert proposal.parts[0].html == "{{c1::561::This number}} is smallest"


def test_t1_calling_assemble_directly_with_nothing_selected_produces_nothing():
    # T1's single part can no longer be unticked in the live dialog; this
    # pins assemble()'s own underlying contract directly.
    t1 = ToCloze("Cloze", CLOZE_ROLES)
    proposal = t1.propose(basic_note("<b>This number</b> is smallest", "561"))

    assert proposal.assemble(proposal.shared, []) == []


def test_t1_keeps_the_back_extra_it_worked_out():
    t1 = ToCloze("Cloze", CLOZE_ROLES)

    proposal = t1.propose(basic_note(samples.MATTHEWS_FRONT, samples.MATTHEWS_BACK))

    assert proposal.outputs()[0].note.extra == "Matthews correlation coefficient"


# --- what the dialog needs to draw -----------------------------------------


def test_a_proposal_labels_its_shared_part_and_its_choices():
    t3 = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))
    t2 = SplitBack().propose(basic_note("q", samples.BRANGWYN_BACK))

    assert t3.shared_label and t3.part_label
    assert t2.shared_label != t3.shared_label


def test_a_proposal_starts_with_one_slot_per_part():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    assert len(proposal.slots) == len(proposal.parts) == 3


# --- merging and unmerging slots --------------------------------------------


def test_merging_into_next_combines_two_slots_in_document_order():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))
    first, second = proposal.slots[0].parts[0].html, proposal.slots[1].parts[0].html

    proposal.merge(0, "next")

    assert len(proposal.slots) == 2
    assert proposal.slots[0].html == f"{first}<br><br>{second}"


def test_merging_into_previous_produces_the_same_result_as_merging_into_next():
    a = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))
    b = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    a.merge(0, "next")
    b.merge(1, "previous")

    assert a.slots[0].html == b.slots[0].html
    assert len(a.slots) == len(b.slots) == 2


def test_merging_reduces_the_output_count():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    proposal.merge(1, "next")

    assert len(proposal.outputs()) == 2


def test_unmerge_restores_the_original_parts():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))
    first, second = proposal.slots[0].parts[0].html, proposal.slots[1].parts[0].html
    proposal.merge(0, "next")

    proposal.unmerge(0)

    assert len(proposal.slots) == 3
    assert proposal.slots[0].html == first
    assert proposal.slots[1].html == second


def test_merging_past_the_first_slot_raises():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    with pytest.raises(ValueError):
        proposal.merge(0, "previous")


def test_merging_past_the_last_slot_raises():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    with pytest.raises(ValueError):
        proposal.merge(len(proposal.slots) - 1, "next")


def test_unmerging_a_never_merged_slot_raises():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    with pytest.raises(ValueError):
        proposal.unmerge(0)
