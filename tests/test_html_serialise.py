"""Serialising back to field HTML. See docs/field-html.md §2, "Serialising back"."""

from core.html_model import Block, Doc, Opaque, Run, SoftBreak, parse

import samples

# Samples whose blocks are separated by breaks that sit outside every inline
# tag: these must come back out exactly as they went in.
BYTE_EXACT = [
    samples.DENSITY_BACK,
    samples.ZEEMAN_FRONT,
    samples.ZEEMAN_BACK,
    samples.WHITNEY_FRONT,
    samples.WHITNEY_BACK,
    samples.MATTHEWS_FRONT,
    samples.MATTHEWS_BACK,
    samples.BRANGWYN_BACK,
    samples.ONEILL_BACK,
    samples.SCHNEEMANN_BACK,
    samples.CHELSEA_BACK,
    samples.IAIA_TEXT,
    samples.FISHER_TEXT,
]

# Samples that need rebalancing: DENSITY_FRONT closes a <b> after the break that
# ends its first block, GAMETOPHYTIC_TEXT opens a <div> in one block and closes
# it in the next.
REBALANCED = [samples.DENSITY_FRONT, samples.GAMETOPHYTIC_TEXT]

ALL = BYTE_EXACT + REBALANCED


def test_untouched_notes_round_trip_byte_for_byte():
    for html in BYTE_EXACT:
        assert parse(html).html() == html


def test_rebalanced_notes_keep_every_block_intact():
    for html in ALL:
        once = parse(html)
        again = parse(once.html())

        assert [b.text for b in again.blocks] == [b.text for b in once.blocks], html


def test_serialising_is_stable_under_a_second_pass():
    for html in ALL:
        once = parse(html).html()

        assert parse(once).html() == once, html


def test_a_rebalanced_block_closes_the_tag_it_left_open():
    # <b>this value<br></b> — the </b> moves inside the block it belongs to.
    first = parse(samples.DENSITY_FRONT).blocks[0]

    assert first.html().endswith("<b>this value</b>")


def test_a_rebalanced_block_reopens_the_tags_it_started_inside():
    third = parse(samples.GAMETOPHYTIC_TEXT).blocks[2]

    assert third.html().startswith("<div><div>-can use")
    assert third.html().endswith("</div></div>")


def test_a_rebuilt_block_emits_its_formatting():
    block = Block(items=[Run("plain "), Run("bold", bold=True), Run("u", underline=True)])

    assert block.html() == "plain <b>bold</b><u>u</u>"


def test_a_rebuilt_block_writes_soft_breaks_as_single_brs():
    block = Block(items=[Run("one"), SoftBreak(), Run("two")])

    assert block.html() == "one<br>two"


def test_a_rebuilt_block_passes_opaque_runs_through():
    block = Block(items=[Run("178 ("), Opaque("<anki-mathjax>18\\pi^2</anki-mathjax>"), Run(")")])

    assert block.html() == "178 (<anki-mathjax>18\\pi^2</anki-mathjax>)"


def test_a_rebuilt_block_keeps_its_container_style():
    block = Block(items=[Run("x")], style="div")

    assert block.html() == "<div>x</div>"


def test_adjacent_runs_with_the_same_formatting_share_one_tag():
    block = Block(items=[Run("a", bold=True), Run("b", bold=True)])

    assert block.html() == "<b>ab</b>"


def test_blocks_are_joined_in_the_documents_dominant_style():
    br_doc = Doc(blocks=[Block(items=[Run("a")]), Block(items=[Run("b")])])
    div_doc = Doc(
        blocks=[Block(items=[Run("a")], style="div"), Block(items=[Run("b")], style="div")]
    )

    assert br_doc.html() == "a<br><br>b"
    assert div_doc.html() == "<div>a</div><div><br></div><div>b</div>"


def test_a_block_moved_to_another_document_keeps_its_markup():
    source = parse(samples.SCHNEEMANN_BACK)
    moved = Doc(blocks=[source.blocks[0], source.blocks[3]])

    assert moved.html() == (
        "Carolee Schneemann (1964)<br><br>inspired by&nbsp;"
        "<i>Window Water Baby Moving</i>&nbsp;(and others) by Stan Brakhage"
    )
