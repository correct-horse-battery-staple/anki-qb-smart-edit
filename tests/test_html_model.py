"""Stage 1 and 2 of the parse: tokens to blocks. See docs/field-html.md §2."""

from core import html_model

import samples


def test_plain_text_is_one_block_of_one_run():
    doc = html_model.parse("hello")

    assert len(doc.blocks) == 1
    assert doc.blocks[0].text == "hello"


def test_inline_tags_become_formatting_flags():
    doc = html_model.parse("plain <b>bold</b> <i>it</i> <u>under</u>")
    runs = doc.blocks[0].runs

    assert [r.text for r in runs] == ["plain ", "bold", " ", "it", " ", "under"]
    assert [r.bold for r in runs] == [False, True, False, False, False, False]
    assert [r.italic for r in runs] == [False, False, False, True, False, False]
    assert [r.underline for r in runs] == [False, False, False, False, False, True]


def test_nested_inline_tags_combine_flags():
    doc = html_model.parse("<b><u>both</u></b>")
    run = doc.blocks[0].runs[0]

    assert run.bold and run.underline


def test_a_single_break_is_a_soft_line_inside_one_block():
    doc = html_model.parse("first<br>second")

    assert len(doc.blocks) == 1
    assert doc.blocks[0].lines == ["first", "second"]


def test_two_breaks_separate_blocks():
    doc = html_model.parse("first<br><br>second")

    assert [b.text for b in doc.blocks] == ["first", "second"]


def test_a_break_inside_an_inline_tag_still_separates_blocks():
    # <b>this value<br></b><br> — the two breaks sit on opposite sides of </b>.
    doc = html_model.parse(samples.DENSITY_FRONT)

    assert len(doc.blocks) == 2
    assert doc.blocks[0].text.endswith("chosen to be this value")
    assert doc.blocks[1].text.startswith("which arises")


def test_whitespace_between_breaks_does_not_interrupt_the_run():
    doc = html_model.parse("first<br>&nbsp;<br>second")

    assert [b.text for b in doc.blocks] == ["first", "second"]


def test_nbsp_survives_inside_a_block():
    doc = html_model.parse("an <u>overdensity</u>&nbsp;is")

    assert doc.blocks[0].text == "an overdensity&nbsp;is"


def test_mathjax_is_one_opaque_run():
    doc = html_model.parse(samples.DENSITY_BACK)
    opaque = [r for r in doc.blocks[0].runs if isinstance(r, html_model.Opaque)]

    assert [r.raw for r in opaque] == ["<anki-mathjax>18\\pi^2</anki-mathjax>"]


def test_an_hr_separates_blocks():
    doc = html_model.parse("first<hr>second")

    assert [b.text for b in doc.blocks] == ["first", "second"]


def test_leading_and_trailing_breaks_are_trimmed_and_empty_blocks_dropped():
    doc = html_model.parse("<br><br>only<br><br><br>")

    assert [b.text for b in doc.blocks] == ["only"]


def test_div_structure_produces_blocks():
    doc = html_model.parse("<div>one</div><div>two</div>")

    assert [b.text for b in doc.blocks] == ["one", "two"]


def test_nested_divs_split_like_consecutive_breaks():
    doc = html_model.parse(samples.GAMETOPHYTIC_TEXT)

    assert len(doc.blocks) == 4
    assert doc.blocks[0].text.endswith(":")
    assert doc.blocks[1].text == "-relies on the haploid genotype"
    assert doc.blocks[2].text.startswith("-can use {{c1::RNase::this enzyme}}")
    assert doc.blocks[3].text.startswith("-can use as-of-yet-unknown")


def test_sample_block_counts():
    counts = {
        samples.ZEEMAN_FRONT: 2,
        samples.WHITNEY_FRONT: 3,
        samples.MATTHEWS_FRONT: 2,
        samples.DENSITY_BACK: 1,
        samples.BRANGWYN_BACK: 2,
        samples.ONEILL_BACK: 2,
        samples.SCHNEEMANN_BACK: 4,
        samples.CHELSEA_BACK: 2,
        samples.IAIA_TEXT: 3,
        samples.FISHER_TEXT: 4,
    }
    for html, expected in counts.items():
        assert len(html_model.parse(html).blocks) == expected, html


def test_soft_lines_inside_a_block_are_kept_together():
    doc = html_model.parse(samples.BRANGWYN_BACK)

    assert doc.blocks[0].lines == [
        "British Empire Panels (1928-1934)",
        "Frank Brangwyn",
    ]
    assert len(doc.blocks[1].lines) == 1


def test_block_knows_its_container_style():
    doc = html_model.parse(samples.GAMETOPHYTIC_TEXT)

    assert doc.blocks[0].style == "br"
    assert doc.blocks[1].style == "div"


def test_document_style_is_the_style_of_most_of_its_blocks():
    assert html_model.parse(samples.GAMETOPHYTIC_TEXT).style == "div"
    assert html_model.parse(samples.FISHER_TEXT).style == "br"
