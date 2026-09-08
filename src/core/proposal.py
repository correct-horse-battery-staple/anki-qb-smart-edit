"""A transition's result as the dialog shows it: shared text, then choices.

Every transition here produces cards built the same way: something *shared* —
the key fact repeated on each card, or the answer the original keeps — plus a
list of *parts*, each of which starts as its own candidate card. Saying it that
way lets the dialog show the shared text once and one editable card per part,
instead of making you page through finished results one at a time.

It also buys the cloze numbering guarantee, which is the point of
`normalize.assemble_cloze`: because the shared text is always laid down first,
the facts clozed in it take the lowest numbers, identically on every card, no
matter how the parts are arranged.

A `Slot` is how the dialog arranges parts into cards: one part per slot until
merged, at which point a slot remembers all of its original parts so it can be
unmerged later. Editing lives entirely on the dialog's own Note objects, not
here -- see core/proposal.py's design doc for why.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from . import html_model
from .html_model import Block, Doc
from .transition import Output


@dataclass
class Part:
    """One candidate card, as a transition originally proposed it."""

    html: str


@dataclass
class Slot:
    """One candidate card as the dialog currently has it arranged.

    `parts` is the original, un-merged Part(s) this slot is made of, in
    document order -- length 1 until merged.
    """

    parts: list[Part]

    @property
    def html(self) -> str:
        blocks: list[Block] = []
        for part in self.parts:
            blocks.extend(html_model.parse(part.html).blocks)
        return Doc(blocks=blocks).html()


@dataclass
class Proposal:
    """The shared text, the choices, and how to turn a choice into notes."""

    shared: str
    shared_label: str
    part_label: str
    parts: list[Part] = field(default_factory=list)
    # (shared html, html of each slot) -> the notes to write.
    assemble: Callable[[str, list[str]], list[Output]] = lambda shared, parts: []
    slots: list[Slot] = field(init=False)

    def __post_init__(self) -> None:
        self.slots = [Slot(parts=[part]) for part in self.parts]

    def outputs(self) -> list[Output]:
        """The notes this proposal would write, as currently arranged and edited."""
        return self.assemble(self.shared, [slot.html for slot in self.slots])

    def merge(self, index: int, direction: str) -> None:
        """Combine the slot at `index` with its previous or next neighbor.

        `direction` is "previous" or "next". The merged slot always holds its
        parts in document order, regardless of which index or direction
        started the merge: merging slot i "into next" and merging slot i+1
        "into previous" produce the identical result.
        """
        other = index - 1 if direction == "previous" else index + 1
        if not 0 <= other < len(self.slots):
            raise ValueError(f"no {direction} neighbor to merge slot {index} with")
        lo, hi = sorted((index, other))
        merged = Slot(parts=self.slots[lo].parts + self.slots[hi].parts)
        self.slots[lo : hi + 1] = [merged]

    def unmerge(self, index: int) -> None:
        """Split the slot at `index` back into its original, un-merged parts."""
        slot = self.slots[index]
        if len(slot.parts) < 2:
            raise ValueError(f"slot {index} was never merged")
        self.slots[index : index + 1] = [Slot(parts=[part]) for part in slot.parts]
