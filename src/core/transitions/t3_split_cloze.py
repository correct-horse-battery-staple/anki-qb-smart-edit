"""T3, C -> C: split a multi-paragraph cloze note into one note per fact.

The rule
--------
The first block of the Text field is the *key fact*. Every block after it is a
*secondary fact*. Each secondary fact becomes its own note, carrying the key
fact with it, and the cloze ordinals of each result are renumbered from 1.

A secondary block with no cloze marker of its own is still promoted: paired with
the key fact it makes a perfectly good card ("has a frequently miswritten name",
under "{{c1::Iaia}} was a Greek female painter…"). Only a pairing with no marker
anywhere is dropped, because Anki would generate no cards from it.

The first surviving result replaces the original note — same id, same tags, same
scheduling — and the rest are added as new notes.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import cloze, html_model, normalize
from ..html_model import Doc
from ..note_view import NoteView
from ..proposal import Part, Proposal
from ..transition import Output, Verdict


@dataclass
class SplitCloze:
    """See the module docstring for the rule."""

    min_blocks: int = 3

    id = "t3"
    label = "Split a multi-part cloze"
    description = (
        "The first paragraph is the key fact and is repeated on every card; each "
        "later paragraph becomes its own note, with the cloze numbers recalculated."
    )

    def applies(self, note: NoteView) -> Verdict:
        if not note.is_cloze:
            return Verdict.no("this is not a cloze note")
        count = len(html_model.parse(note.text).blocks)
        if count < self.min_blocks:
            return Verdict.no(
                f"the text has {count} paragraph(s); splitting needs at least "
                f"{self.min_blocks}"
            )
        return Verdict.yes()

    def run(self, note: NoteView) -> list[Output]:
        return self.propose(note).outputs()

    def propose(self, note: NoteView) -> Proposal:
        blocks = html_model.parse(note.text).blocks

        def assemble(shared: str, selected: list[str]) -> list[Output]:
            outputs: list[Output] = []
            for html in selected:
                text = normalize.assemble_cloze(shared, html)
                if not cloze.find_markers(text):
                    continue  # Anki would generate no cards from this pairing
                result = note.with_fields(text=text)
                if not outputs:
                    outputs.append(Output(result, "replace"))
                else:
                    result.note_id = None
                    outputs.append(Output(result, "new"))
            return outputs

        return Proposal(
            shared=Doc(blocks=blocks[:1]).html(),
            shared_label="Key fact, repeated on every card",
            part_label="Card",
            parts=[Part(Doc(blocks=[block]).html()) for block in blocks[1:]],
            assemble=assemble,
        )
