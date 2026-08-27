"""Rules with no sample behind them. See docs/field-html.md §5.

No note in the collection exercises these, so they are unverified against real
data — but they are what the parser promises, so they are pinned here.
"""

from core.html_model import Opaque, parse


def test_strong_counts_as_bold():
    assert parse("<strong>x</strong>").blocks[0].runs[0].bold


def test_em_counts_as_italic():
    assert parse("<em>x</em>").blocks[0].runs[0].italic


def test_an_image_is_an_opaque_run():
    doc = parse('before <img src="a.jpg"> after')
    opaque = [r for r in doc.blocks[0].runs if isinstance(r, Opaque)]

    assert [r.raw for r in opaque] == ['<img src="a.jpg">']


def test_an_image_survives_a_round_trip():
    html = 'before <img src="a.jpg"> after'

    assert parse(html).html() == html


def test_paragraphs_separate_blocks():
    doc = parse("<p>one</p><p>two</p>")

    assert [b.text for b in doc.blocks] == ["one", "two"]


def test_list_items_are_lines_of_one_block():
    # A list renders as consecutive lines, not as paragraphs, so it parses the
    # same way `<div>`-per-line text does.
    doc = parse("<ul><li>one</li><li>two</li></ul>")

    assert len(doc.blocks) == 1
    assert doc.blocks[0].lines == ["one", "two"]


def test_an_unknown_tag_keeps_its_text():
    doc = parse('<span style="color:red">visible</span>')

    assert doc.blocks[0].text == "visible"
