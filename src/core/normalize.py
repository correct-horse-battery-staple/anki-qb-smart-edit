"""Keeping cloze numbers consistent across the cards one note becomes.

The procedure, in full:

1. Every produced card is assembled in the same order: the **shared** text
   first, then the one part that card is about.
2. The assembled field is renumbered from scratch — ordinals are collected in
   order of first appearance and mapped onto 1, 2, 3, …
3. Ordinals that were shared stay shared: the map is per distinct ordinal, not
   per marker, so a fact clozed twice stays one card.

Step 1 is what makes step 2 stable. Because the shared text always comes first,
its ordinals are always the ones encountered first, so they always map to
1, 2, 3 … in the same order, whatever part follows. A fact clozed in the shared
text therefore keeps its cloze number on every card built from that same shared
text, and that number does not move when other parts are ticked or unticked.

Worked through, with Fisher's note. For the notes T3 *adds*, the shared text
arrives with its own markers unwrapped, and T3 has already stripped any other
occurrence of one of those ordinals out of the part too (see
core/transitions/t3_split_cloze.py), so the numbering comes from what is left
of the part alone:

    shared:  The Design of Experiments (1935):
             -was written by Ronald Fisher
    part 2:  -the results were examined with Fisher's {{c6::exact}} test …

    assembled ordinals in order: 6, 7  ->  map 6->1, 7->2

An added note whose part asks only one fact of its own is the exception: it is
handed the shared text with its markers intact, so its numbering starts from
those instead, exactly as the replacement's does.

The note T3 replaces keeps the key fact clozed, and the same guarantee covers
those markers — as it covers anything you cloze in the shared text by editing it
in the dialog. Being read first, they take the lowest numbers, and no ticking or
unticking of the parts after them can move those numbers.
"""

from __future__ import annotations

from . import cloze, html_model
from .html_model import Doc


def assemble_cloze(shared: str, part: str) -> tuple[str, dict[int, int]]:
    """One card's field, renumbered from 1, and the ordinal map that did it.

    The map is old ordinal (as it stood in `shared`/`part`) -> new ordinal on
    the assembled field, for every ordinal that made it in.
    """
    blocks = html_model.parse(shared).blocks + html_model.parse(part).blocks
    combined = Doc(blocks=blocks).html()
    return cloze.renumber(combined), cloze.renumber_map(combined)
