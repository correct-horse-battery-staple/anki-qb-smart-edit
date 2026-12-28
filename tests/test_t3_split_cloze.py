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

    # Iaia's last block has no marker of its own, so it folds onto this same
    # group rather than becoming (or starting) a card of its own.
    assert outputs[0].note.text == (
        "{{c1::Iaia}} was a Greek female&nbsp;painter from the time of Terence "
        "known for painting woman's portraits<br><br>is mentioned in "
        "{{c2::<i>Natural History</i>}}&nbsp;by {{c3::Pliny the Elder}} and&nbsp;"
        "{{c4::<i>De mulieribus claris</i>}} by {{c5::Boccaccio}}<br><br>has a "
        "frequently miswritten name"
    )


def test_the_replacing_note_keeps_the_key_facts_clozes():
    # This note inherits the original's id and scheduling, so what the original
    # asked about the key fact keeps being asked somewhere.
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert outputs[0].action == "replace"
    assert outputs[0].note.text.startswith(
        "{{c1::<i>The Design of Experiments</i>}} (1935):<br>-was written by&nbsp;"
        "{{c2::Ronald Fisher}}<br><br>"
    )


def test_an_ordinal_shared_with_the_key_fact_is_plain_text_everywhere_else():
    # {{c2::Fisher}} appears in the key block and again in two later blocks.
    # Once the key fact is demoted to context on the added notes, those other
    # occurrences are the same fact re-asked — they should read as plain text,
    # not a second question.
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    from core import cloze

    # outputs[2]'s block has one fact of its own, so it keeps the key fact
    # clozed and is covered by the single-fact tests instead.
    assert "Fisher" in cloze.strip_markers(outputs[1].note.text)
    assert not any(m.text == "Fisher" for m in cloze.find_markers(outputs[1].note.text))


def test_the_added_notes_carry_the_key_fact_unclozed():
    # On an added note the key fact is context, not the question: re-asking it
    # on every card is the thing the split exists to stop.
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert outputs[1].action == "new"
    assert outputs[1].note.text.startswith(
        "<i>The Design of Experiments</i> (1935):<br>-was written by&nbsp;"
        "Ronald Fisher<br><br>"
    )


def test_a_secondary_block_with_no_cloze_of_its_own_folds_into_the_previous_block():
    # Iaia's third block has no marker of its own, so it has no fact to ask on
    # its own — but it isn't lost: it rides along on the previous block's card
    # as extra unclozed context.
    outputs = T3.run(cloze_note(samples.IAIA_TEXT))

    assert len(outputs) == 1
    assert "miswritten" in outputs[0].note.text


def test_a_leading_block_with_no_cloze_folds_into_the_key_fact():
    # A marker-less block right after the key fact, before any secondary block
    # has claimed a group, folds into the key fact itself — so it rides along
    # as context on every result, not just the one after it.
    note = cloze_note(
        "{{c1::A}}<br><br>no cloze here<br><br>{{c2::B}} fact<br><br>{{c3::C}} fact"
    )

    outputs = T3.run(note)

    assert "no cloze here" in outputs[0].note.text
    assert "no cloze here" in outputs[1].note.text


def test_ordinals_are_renumbered_per_output():
    from core import cloze

    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    for output in outputs:
        ordinals = cloze.ordinals_in_order(output.note.text)
        assert ordinals == list(range(1, len(ordinals) + 1)), output.note.text


def test_a_repeated_ordinal_stays_repeated():
    from core import cloze

    note = cloze_note(
        "key<br><br>{{c5::Fisher}} and {{c9::Yates}} and {{c5::Fisher}} again"
        "<br><br>{{c7::elsewhere}}"
    )

    first = T3.run(note)[0].note.text

    assert [m.ordinal for m in cloze.find_markers(first)] == [1, 2, 1]


def test_an_output_with_no_cloze_at_all_is_dropped():
    note = cloze_note("no cloze here<br><br>none either<br><br>{{c1::but here}}")

    outputs = T3.run(note)

    assert len(outputs) == 1
    assert outputs[0].action == "replace"
    assert outputs[0].note.text.endswith("{{c1::but here}}")


def test_div_markup_is_carried_into_the_outputs():
    # The block that relies on the haploid genotype has no cloze of its own and
    # is dropped; the two that do keep the divs they were wrapped in.
    outputs = T3.run(cloze_note(samples.GAMETOPHYTIC_TEXT))

    assert len(outputs) == 2
    assert outputs[0].note.text.endswith(
        "{{c5::the F-box::this domain}}</div></div>"
    )
    assert "<div>-can use as-of-yet-unknown determinants" in outputs[1].note.text


def test_extra_field_and_tags_are_inherited():
    note = cloze_note(samples.FISHER_TEXT, extra="Fisher 1935", tags=["art", "rome"])

    outputs = T3.run(note)

    assert [o.note.extra for o in outputs] == ["Fisher 1935"] * 3
    assert [o.note.tags for o in outputs] == [["art", "rome"]] * 3


def test_new_notes_do_not_share_the_originals_tag_list():
    note = cloze_note(samples.FISHER_TEXT, tags=["art"])

    outputs = T3.run(note)
    outputs[1].note.tags.append("added")

    assert note.tags == ["art"]


def test_ordinal_map_points_each_original_ordinal_at_its_new_one():
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    # Replacement: key block (c3, c2) plus the first secondary block
    # (c4, c1, c5), renumbered together in that order.
    assert outputs[0].ordinal_map == {3: 1, 2: 2, 4: 3, 1: 4, 5: 5}
    # Second secondary block: c6 -> exact, c7 -> hypergeometric. c2 (Fisher)
    # is stripped as a duplicate of the key fact, so it maps nowhere here.
    assert outputs[1].ordinal_map == {6: 1, 7: 2}


def test_ordinal_map_is_empty_for_ordinals_that_do_not_survive_onto_a_card():
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    all_mapped = set()
    for output in outputs:
        all_mapped.update(output.ordinal_map)

    # c2 is stripped out of outputs[1], which takes the key fact as context.
    assert 2 not in outputs[1].ordinal_map
    assert all_mapped == {1, 2, 3, 4, 5, 6, 7, 8}


def test_the_transition_describes_itself():
    assert T3.id == "t3"
    assert T3.label
    assert T3.description


# --- a block with one fact of its own keeps the key fact clozed -------------


def test_a_block_with_one_fact_of_its_own_keeps_the_key_facts_clozes():
    # Deliberate exception to "the added notes carry the key fact unclozed":
    # a card whose block asks one thing keeps the key fact as a question too.
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert outputs[2].action == "new"
    assert outputs[2].note.text.startswith(
        "{{c1::<i>The Design of Experiments</i>}} (1935):<br>-was written by&nbsp;"
        "{{c2::Ronald Fisher}}<br><br>"
    )


def test_a_key_ordinal_repeated_inside_a_one_fact_block_stays_clozed():
    # The key fact is not demoted on this card, so the reason for unwrapping
    # its other occurrences does not apply: this Fisher shares c2's card.
    from core import cloze

    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    markers = cloze.find_markers(outputs[2].note.text)
    assert [m.ordinal for m in markers] == [1, 2, 3, 2]
    assert markers[3].text == "Fisher"


def test_a_block_with_two_facts_of_its_own_still_takes_the_key_fact_as_context():
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert outputs[1].note.text.startswith(
        "<i>The Design of Experiments</i> (1935):<br>-was written by&nbsp;"
        "Ronald Fisher<br><br>"
    )


def test_how_many_facts_a_block_has_is_counted_after_key_ordinals_are_stripped():
    # The block has two markers, but one is the key fact's -- one fact of its
    # own, so it keeps the key clozes.
    note = cloze_note(
        "{{c1::key}}<br><br>{{c2::a}} and {{c3::b}}<br><br>{{c1::key}} and {{c4::c}}"
    )

    outputs = T3.run(note)

    assert outputs[1].note.text.startswith("{{c1::key}}<br><br>")


def test_a_block_whose_only_marker_is_a_key_ordinal_is_still_dropped():
    # Stripping used up its only marker, so it has no fact of its own to ask.
    note = cloze_note("{{c1::key}}<br><br>{{c2::a}} {{c3::b}}<br><br>{{c1::key}} again")

    outputs = T3.run(note)

    assert len(outputs) == 1
    assert outputs[0].action == "replace"


# --- fresh_ordinals: which cards must not inherit scheduling ---------------


def test_a_keeping_added_note_marks_the_key_facts_ordinals_fresh():
    # Those cards are the replacement's history, not this note's; they start new.
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert outputs[2].ordinal_map == {3: 1, 2: 2, 8: 3}
    assert outputs[2].fresh_ordinals == frozenset({1, 2})


def test_the_replacement_marks_nothing_fresh():
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert outputs[0].fresh_ordinals == frozenset()


def test_an_added_note_taking_the_key_fact_as_context_marks_nothing_fresh():
    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert outputs[1].fresh_ordinals == frozenset()


def test_a_keeping_notes_ordinal_map_still_covers_every_ordinal_in_its_text():
    # apply_outputs bails on the whole run if a map and its text disagree, so
    # freshness must ride alongside the map rather than shorten it.
    from core.schedule_plan import ordinal_map_is_current

    outputs = T3.run(cloze_note(samples.FISHER_TEXT))

    assert ordinal_map_is_current(outputs[2].note.text, outputs[2].ordinal_map)
