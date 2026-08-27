"""Keeping cloze numbers consistent across the cards one note becomes.

The procedure, in full:

1. Every produced card is assembled in the same order: the **shared** text
   first, then the one part that card is about.
2. The assembled field is renumbered from scratch — ordinals are collected in
   order of first appearance and mapped onto 1, 2, 3, …
3. Ordinals that were shared stay shared: the map is per distinct ordinal, not
   per marker, so a fact clozed twice stays one card.

Step 1 is what makes step 2 stable. Because the shared text always comes first
and is identical on every card, its ordinals are always the ones encountered
first, so they always map to 1, 2, 3 … in the same order. A fact clozed in the
shared text therefore has the *same* cloze number on every card produced, and
that number does not move when other parts are ticked or unticked.

Worked through, with Fisher's note:

    shared:  {{c3::The Design of Experiments}} (1935):
             -was written by {{c2::Ronald Fisher}}
    part 2:  -the results were examined with {{c2::Fisher}}'s {{c6::exact}} test …

    assembled ordinals in order: 3, 2, 2, 6, 7  ->  map 3->1, 2->2, 6->3, 7->4

Every other part gives the same first two entries of the map, 3->1 and 2->2,
because it is the same shared text being read first. The title is c1 and Fisher
is c2 on every card that exists, whichever ones you asked for.
"""

from __future__ import annotations

from . import cloze, html_model
from .html_model import Doc


def assemble_cloze(shared: str, part: str) -> str:
    """One card's field: shared text, then this part, renumbered from 1."""
    blocks = html_model.parse(shared).blocks + html_model.parse(part).blocks
    return cloze.renumber(Doc(blocks=blocks).html())
