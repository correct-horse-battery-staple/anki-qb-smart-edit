"""How many newlines a piece of markup is actually worth.

Anki's editor writes one line per `<div>`: pressing Enter gives
`</div><div>`, and a *blank* line is a `<div><br></div>`. So leaving one block
element and entering the next is a single line break, not two — a block boundary
guarantees a new line but does not stack on top of the breaks already there.

Getting this wrong splits consecutive lines into separate blocks and then puts a
blank line between them when they are written back out.
"""

from core.html_model import parse

ANKI_LINES = "<div>one</div><div>two</div>"
ANKI_PARAGRAPHS = "<div>one</div><div><br></div><div>two</div>"


def test_consecutive_divs_are_soft_lines_of_one_block():
    doc = parse(ANKI_LINES)

    assert len(doc.blocks) == 1
    assert doc.blocks[0].lines == ["one", "two"]


def test_an_empty_div_between_them_separates_blocks():
    doc = parse(ANKI_PARAGRAPHS)

    assert [b.text for b in doc.blocks] == ["one", "two"]


def test_a_break_before_a_div_is_still_one_newline():
    # <br> ends the line; the div that follows is already at the start of one.
    doc = parse("one<br><div>two</div>")

    assert len(doc.blocks) == 1
    assert doc.blocks[0].lines == ["one", "two"]


def test_two_breaks_before_a_div_still_separate_blocks():
    doc = parse("one<br><br><div>two</div>")

    assert [b.text for b in doc.blocks] == ["one", "two"]


def test_a_div_per_line_note_round_trips_unchanged():
    assert parse(ANKI_LINES).html() == ANKI_LINES
    assert parse(ANKI_PARAGRAPHS).html() == ANKI_PARAGRAPHS


def test_rejoining_blocks_does_not_add_a_blank_line():
    # The bug this file exists for: three lines, no blank lines anywhere.
    source = "<div>one</div><div>two</div><div>three</div>"

    assert parse(source).html() == source


def test_a_block_written_in_divs_keeps_exactly_one_blank_line_before_it():
    doc = parse("plain<br><br><div>divided</div>")

    assert doc.html() == "plain<br><br><div>divided</div>"
