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
