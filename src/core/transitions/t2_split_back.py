"""T2, B -> A: peel the extra prose off the back.

The rule
--------
A front/back note whose back has grown beyond the bare answer: the first
paragraph is the answer, everything after it is extra information that has been
riding along untested.

    Back:  British Empire Panels (1928-1934)
           Frank Brangwyn

           in the Brangwyn Hall, Swansea after being rejected by the House of Lords

The original keeps the answer and loses the rest. Each remaining paragraph
becomes a new card whose front is that paragraph and whose back is the answer —
so the fact you were reading passively becomes a fact you are asked for.

Note that the answer keeps its own soft line breaks: "British Empire Panels" and
"Frank Brangwyn" are two lines of one answer, which is exactly the distinction
the single-versus-blank-line rule exists to make.

T2 is offered before T1, because a clean back is what T1 wants to fold into a
cloze.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import html_model
from ..html_model import Block, Doc, SoftBreak
from ..note_view import NoteView
from ..proposal import Part, Proposal
from ..transition import Output, Verdict


def _split_on_lines(block: Block) -> list[Block]:
    """One block per soft line, or the block itself if it has only one line."""
    lines: list[list] = [[]]
    for item in block.items:
        if isinstance(item, SoftBreak):
            lines.append([])
        else:
            lines[-1].append(item)
    if len(lines) < 2:
        return [block]
    return [block.rewritten(line) for line in lines if line]


@dataclass
class SplitBack:
    """See the module docstring for the rule."""

    min_blocks: int = 2
    # Off by default: one card per paragraph is predictable, and a length
    # threshold is a judgement call worth watching the add-on make first.
    split_long_blocks: bool = False
    long_block_chars: int = 200

    id = "t2"
    label = "Split extra info off the back"
    description = (
        "The first paragraph of the back is the answer; each later paragraph "
        "becomes its own card, asking for that answer."
    )

    def applies(self, note: NoteView) -> Verdict:
        if note.is_cloze:
            return Verdict.no("this is a cloze note, so it has no back to split")
        count = len(html_model.parse(note.back).blocks)
        if count < self.min_blocks:
            return Verdict.no(
                f"the back is {count} paragraph(s); splitting needs at least "
                f"{self.min_blocks}"
            )
        return Verdict.yes()

    def run(self, note: NoteView) -> list[Output]:
        return self.propose(note).outputs()

    def propose(self, note: NoteView) -> Proposal:
        blocks = html_model.parse(note.back).blocks

        def assemble(answer: str, selected: list[str]) -> list[Output]:
            # Trimming the original is the point of the change, not one of the
            # choices: it happens even if no new cards are wanted. It isn't
            # derived from any single slot, so it has no slot_index.
            outputs = [Output(note.with_fields(back=answer), "replace")]
            for index, front in enumerate(selected):
                new = note.with_fields(front=front, back=answer)
                new.note_id = None
                outputs.append(Output(new, "new", slot_index=index))
            return outputs

        parts = [
            Part(Doc(blocks=[piece]).html())
            for block in blocks[1:]
            for piece in self._pieces(block)
        ]
        return Proposal(
            shared=Doc(blocks=blocks[:1]).html(),
            shared_label="Answer, kept on the original card",
            part_label="New card asking for it",
            parts=parts,
            assemble=assemble,
        )

    def _pieces(self, block: Block) -> list[Block]:
        """A long extra paragraph broken up further, if that was asked for.

        The split is on the paragraph's own soft line breaks: they are where the
        author already decided one thought ends, so no sentence-splitting
        guesswork is involved. A long paragraph with no line breaks in it stays
        one card.

        The answer never goes through here, however long it is.
        """
        if not self.split_long_blocks or len(block.text) <= self.long_block_chars:
            return [block]
        return _split_on_lines(block)
