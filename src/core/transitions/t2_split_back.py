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
from ..html_model import Doc
from ..note_view import NoteView
from ..transition import Output, Verdict


@dataclass
class SplitBack:
    """See the module docstring for the rule."""

    min_blocks: int = 2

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
        blocks = html_model.parse(note.back).blocks
        answer = Doc(blocks=blocks[:1]).html()

        outputs = [Output(note.with_fields(back=answer), "replace")]
        for block in blocks[1:]:
            new = note.with_fields(front=Doc(blocks=[block]).html(), back=answer)
            new.note_id = None
            outputs.append(Output(new, "new"))
        return outputs
