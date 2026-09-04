from core import normalize


def test_assemble_cloze_returns_the_renumbered_text():
    text, _ = normalize.assemble_cloze("{{c3::A}}", "{{c7::B}} and {{c3::A}} again")

    assert text == "{{c1::A}}<br><br>{{c2::B}} and {{c1::A}} again"


def test_assemble_cloze_returns_the_old_to_new_ordinal_map():
    _, ordinal_map = normalize.assemble_cloze("{{c3::A}}", "{{c7::B}} and {{c3::A}} again")

    assert ordinal_map == {3: 1, 7: 2}
