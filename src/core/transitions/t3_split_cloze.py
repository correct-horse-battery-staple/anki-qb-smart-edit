"""T3, C -> C: split a multi-paragraph cloze note into one note per fact.

The rule
--------
The first block of the Text field starts the *key fact* group. Every block
after it that has a marker of its own starts a new *secondary fact* group; a
block with no marker of its own has no fact to ask and folds onto whichever
group precedes it, key fact included. Each secondary group becomes its own
note, carrying the key fact with it, and the cloze ordinals of each result are
renumbered from 1.

The first surviving result replaces the original note — same id, same tags, same
scheduling — and the rest are added as new notes.

On the added notes the key fact rides along as context, not as a question: its
own markers are unwrapped, so each of those results asks only what its secondary
group clozes. The whole point of the split is that a card tests one fact, and
re-asking the key fact on every card is the opposite of that — so any *other*
occurrence of a key-fact ordinal is unwrapped too, wherever else in the note it
turns up, not just in the key block itself.

The replacement is the exception. It is the note that inherits the original's
cards, so it keeps the key fact's markers exactly as written: what the original
asked about the key fact goes on being asked, on the note already scheduled for
it.

Either way the question a result adds is the one its secondary group clozes, so
a group left with no marker of its own — because it never had one, or because
stripping key-fact ordinals used up the only one it had — is dropped; as an
added note Anki would generate nothing from it at all.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import cloze, html_model, normalize
from ..html_model import Block, Doc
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
        "The first paragraph is the key fact: the note being replaced keeps its "
        "clozes, and the new notes carry it unclozed as context (its cloze numbers "
        "unwrapped wherever else they turn up, too); each later paragraph with a "
        "cloze of its own becomes its own note, with the cloze numbers "
        "recalculated, and a paragraph with none rides along on the one before it."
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
        groups = _group_blocks(blocks)
        key_group, *secondary_groups = groups

        def assemble(shared: str, selected: list[str]) -> list[Output]:
            key_ordinals = set(cloze.ordinals_in_order(shared))
            context = cloze.strip_markers(shared)
            outputs: list[Output] = []
            for index, html in enumerate(selected):
                # The replacement keeps the key fact clozed; every note added
                # after it takes the key fact as context only — and so must
                # lose any other occurrence of a key-fact ordinal too, or the
                # same fact gets re-asked as a second question.
                is_replacement = not outputs
                if not is_replacement:
                    html = cloze.strip_ordinals(html, key_ordinals)
                if not cloze.find_markers(html):
                    continue  # no fact of its own for this card to ask
                key_fact = shared if is_replacement else context
                text, ordinal_map = normalize.assemble_cloze(key_fact, html)
                result = note.with_fields(text=text)
                if not outputs:
                    outputs.append(
                        Output(result, "replace", ordinal_map=ordinal_map, slot_index=index)
                    )
                else:
                    result.note_id = None
                    outputs.append(
                        Output(result, "new", ordinal_map=ordinal_map, slot_index=index)
                    )
            return outputs

        return Proposal(
            shared=Doc(blocks=key_group).html(),
            shared_label="Key fact: clozed on the card being replaced, "
            "context on the rest",
            part_label="Card",
            parts=[Part(Doc(blocks=group).html()) for group in secondary_groups],
            assemble=assemble,
        )


def _group_blocks(blocks: list[Block]) -> list[list[Block]]:
    """Blocks folded onto the group they belong to.

    The first block starts the key group. After that, a block with a marker
    of its own starts a new group; a block with none has no fact to ask and
    rides along on whichever group precedes it — the key group, if nothing
    else has claimed one yet.
    """
    groups = [[blocks[0]]]
    for block in blocks[1:]:
        if cloze.find_markers(block.text):
            groups.append([block])
        else:
            groups[-1].append(block)
    return groups
