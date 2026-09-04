from core import cloze

import samples


def test_finds_a_marker_with_no_hint():
    found = cloze.find_markers("is mentioned in {{c1::Natural History}} by Pliny")

    assert len(found) == 1
    assert found[0].ordinal == 1
    assert found[0].text == "Natural History"
    assert found[0].hint is None


def test_finds_a_marker_with_a_hint():
    found = cloze.find_markers("{{c2::self-incompatibility::this property}}:")

    assert found[0].ordinal == 2
    assert found[0].text == "self-incompatibility"
    assert found[0].hint == "this property"


def test_marker_text_keeps_its_markup():
    found = cloze.find_markers(samples.IAIA_TEXT)

    assert found[1].text == "<i>Natural History</i>"


def test_marker_records_its_span():
    source = "abc {{c1::x}} def"
    found = cloze.find_markers(source)

    assert source[found[0].start : found[0].end] == "{{c1::x}}"


def test_stripping_markers_keeps_the_text_and_drops_the_hint():
    source = "{{c3::<i>Gametophytic</i>}}&nbsp;{{c2::self-incompatibility::this}}:"

    assert cloze.strip_markers(source) == (
        "<i>Gametophytic</i>&nbsp;self-incompatibility:"
    )


def test_stripping_leaves_text_with_no_markers_alone():
    assert cloze.strip_markers("has a frequently miswritten name") == (
        "has a frequently miswritten name"
    )


def test_stripping_ordinals_unwraps_only_the_given_ordinals():
    source = "{{c1::Fisher}} and {{c2::Yates}} and {{c1::Fisher}} again"

    assert cloze.strip_ordinals(source, {1}) == "Fisher and {{c2::Yates}} and Fisher again"


def test_stripping_ordinals_drops_the_hint_of_a_stripped_marker():
    source = "{{c3::self-incompatibility::this property}} matters"

    assert cloze.strip_ordinals(source, {3}) == "self-incompatibility matters"


def test_stripping_ordinals_with_an_empty_set_leaves_everything_alone():
    source = "{{c1::Fisher}} and {{c2::Yates}}"

    assert cloze.strip_ordinals(source, set()) == source
