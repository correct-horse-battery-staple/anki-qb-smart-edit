"""What a transition offers, in the shape the dialog draws.

Every transition here produces cards built the same way: something *shared* —
the key fact repeated on each card, or the answer the original keeps — plus a
list of *parts*, each of which may or may not become a card. Saying it that way
lets the dialog show the shared text once and a tick box per card, instead of
making you page through finished results one at a time.

It also buys the cloze numbering guarantee, which is the point of
`normalize.assemble_cloze`: because the shared text is always laid down first,
the facts clozed in it take the lowest numbers, identically on every card, no
matter which parts are ticked.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .transition import Output


@dataclass
class Part:
    """One candidate card. `html` is editable; `selected` is the tick box."""

    html: str
    selected: bool = True


@dataclass
class Proposal:
    """The shared text, the choices, and how to turn a choice into notes."""

    shared: str
    shared_label: str
    part_label: str
    parts: list[Part] = field(default_factory=list)
    # (shared html, html of each selected part) -> the notes to write.
    assemble: Callable[[str, list[str]], list[Output]] = lambda shared, parts: []

    @property
    def selected_count(self) -> int:
        return sum(1 for part in self.parts if part.selected)

    def selected_html(self) -> list[str]:
        return [part.html for part in self.parts if part.selected]

    def outputs(self) -> list[Output]:
        """The notes this proposal would write, as currently ticked and edited."""
        return self.assemble(self.shared, self.selected_html())
