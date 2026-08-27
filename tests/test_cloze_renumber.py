from core import cloze

import samples

# Fisher's key block plus his third block — the pairing T3 will produce, and the
# reason renumbering has to preserve grouping rather than count left to right.
FISHER_KEY_AND_THIRD = (
    "{{c3::<i>The Design of Experiments</i>}} (1935):<br>-was written by&nbsp;"
    "{{c2::Ronald Fisher}}<br><br>-the results were examined with {{c2::Fisher}}'s"
    "&nbsp;{{c6::exact}} test, which models the probability as a&nbsp;"
    "{{c7::hypergeometric}} distribution"
)


def test_ordinals_are_listed_by_first_appearance():
    assert cloze.ordinals_in_order(samples.FISHER_TEXT) == [3, 2, 4, 1, 5, 6, 7, 8]


def test_renumbering_maps_ordinals_onto_a_contiguous_run():
    assert cloze.renumber_map(FISHER_KEY_AND_THIRD) == {3: 1, 2: 2, 6: 3, 7: 4}


def test_repeated_ordinals_stay_grouped_after_renumbering():
    renumbered = cloze.renumber(FISHER_KEY_AND_THIRD)

    assert [m.ordinal for m in cloze.find_markers(renumbered)] == [1, 2, 2, 3, 4]


def test_renumbering_leaves_everything_but_the_ordinal_alone():
    renumbered = cloze.renumber(FISHER_KEY_AND_THIRD)

    assert renumbered.startswith("{{c1::<i>The Design of Experiments</i>}} (1935):<br>")
    assert "&nbsp;{{c3::exact}} test" in renumbered


def test_renumbering_preserves_hints():
    renumbered = cloze.renumber(samples.GAMETOPHYTIC_TEXT)
    hints = [m.hint for m in cloze.find_markers(renumbered) if m.hint]

    assert "this property" in hints
    assert "this enzyme" in hints


def test_renumbering_an_already_contiguous_note_changes_nothing():
    assert cloze.renumber("{{c1::a}} {{c2::b}} {{c1::c}}") == "{{c1::a}} {{c2::b}} {{c1::c}}"


def test_build_writes_a_marker():
    assert cloze.build(1, "Zeeman slowers") == "{{c1::Zeeman slowers}}"
    assert cloze.build(1, "Zeeman slowers", "These devices") == (
        "{{c1::Zeeman slowers::These devices}}"
    )


def test_build_refuses_a_hint_that_would_be_ambiguous():
    # Anki splits on `::` too, so a hint containing one cannot round-trip.
    import pytest

    with pytest.raises(ValueError):
        cloze.build(1, "answer", "a::b")
