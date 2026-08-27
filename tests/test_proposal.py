"""A transition's result as the dialog shows it: one shared part, then choices.

Every transition produces cards that share something — the key fact repeated on
each card, or the answer the original keeps — plus a list of parts, each of which
may or may not become a card. That structure is what the dialog draws, and it is
what lets you tick the cards you want rather than paging through them.
"""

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

    assert proposal.shared.startswith("{{c3::<i>The Design of Experiments</i>}}")
    assert len(proposal.parts) == 3
    assert proposal.parts[0].html.startswith("-introduced the concept")


def test_every_part_starts_selected():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    assert all(part.selected for part in proposal.parts)
    assert len(proposal.outputs()) == 3


def test_unticking_a_part_drops_its_card():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    proposal.parts[1].selected = False

    outputs = proposal.outputs()
    assert len(outputs) == 2
    assert "exact" not in outputs[1].note.text


def test_the_first_selected_part_is_the_one_that_replaces_the_original():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    proposal.parts[0].selected = False

    outputs = proposal.outputs()
    assert [o.action for o in outputs] == ["replace", "new"]
    assert "exact" in outputs[0].note.text


def test_unticking_everything_produces_nothing():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    for part in proposal.parts:
        part.selected = False

    assert proposal.outputs() == []


def test_editing_a_part_shows_up_in_its_card():
    proposal = SplitCloze().propose(cloze_note(samples.IAIA_TEXT))

    proposal.parts[1].html = "was {{c9::left-handed}}"

    assert proposal.outputs()[1].note.text.endswith("was {{c2::left-handed}}")


def test_editing_the_shared_part_shows_up_in_every_card():
    proposal = SplitCloze().propose(cloze_note(samples.IAIA_TEXT))

    proposal.shared = "{{c1::Iaia}} was a painter"

    assert all("was a painter" in o.note.text for o in proposal.outputs())


# --- the normalisation the shared part makes possible ----------------------


def test_the_shared_fact_keeps_the_same_cloze_number_on_every_card():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))

    for output in proposal.outputs():
        markers = cloze.find_markers(output.note.text)
        assert markers[0].ordinal == 1
        assert markers[0].text == "<i>The Design of Experiments</i>"
        assert markers[1].ordinal == 2
        assert markers[1].text == "Ronald Fisher"


def test_the_shared_numbering_does_not_move_when_parts_are_unticked():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))
    before = [cloze.ordinals_in_order(o.note.text)[:2] for o in proposal.outputs()]

    proposal.parts[0].selected = False

    assert all(ordinals == [1, 2] for ordinals in before)
    assert all(
        cloze.ordinals_in_order(o.note.text)[:2] == [1, 2] for o in proposal.outputs()
    )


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


def test_t2_still_trims_the_original_when_no_new_cards_are_wanted():
    # The original losing its extra prose is the point of the change; it is not
    # one of the choices.
    proposal = SplitBack().propose(basic_note("q", samples.BRANGWYN_BACK))

    for part in proposal.parts:
        part.selected = False

    outputs = proposal.outputs()
    assert [o.action for o in outputs] == ["replace"]
    assert outputs[0].note.back == "British Empire Panels (1928-1934)<br>Frank Brangwyn"


def test_t2_new_cards_ask_for_the_shared_answer():
    proposal = SplitBack().propose(basic_note("q", samples.BRANGWYN_BACK))

    outputs = proposal.outputs()

    assert outputs[1].note.back == proposal.shared
    assert outputs[1].note.front.startswith("in the Brangwyn Hall")


# --- T1: one card, nothing shared ------------------------------------------


def test_t1_offers_a_single_part_and_shares_nothing():
    t1 = ToCloze("Cloze", CLOZE_ROLES)

    proposal = t1.propose(basic_note("<b>This number</b> is smallest", "561"))

    assert proposal.shared == ""
    assert len(proposal.parts) == 1
    assert proposal.parts[0].html == "{{c1::561::This number}} is smallest"


def test_t1_produces_nothing_if_its_part_is_unticked():
    t1 = ToCloze("Cloze", CLOZE_ROLES)
    proposal = t1.propose(basic_note("<b>This number</b> is smallest", "561"))

    proposal.parts[0].selected = False

    assert proposal.outputs() == []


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


def test_a_proposal_counts_what_is_selected():
    proposal = SplitCloze().propose(cloze_note(samples.FISHER_TEXT))
    proposal.parts[0].selected = False

    assert proposal.selected_count == 2
