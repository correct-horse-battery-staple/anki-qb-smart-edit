"""T1, A -> C: fold the answer into a cloze.

The rule
--------
The front carries a bolded *pronoun* — "**This number** is the smallest
Carmichael number" — standing in for the answer on the back. T1 swaps them: the
answer moves into a cloze where the pronoun was, and the pronoun becomes the
cloze's hint.

    Front: <b>This number</b> is the smallest Carmichael number
    Back:  561
    ->     {{c1::561::This number}} is the smallest Carmichael number

Every other marked run on the front — underlined, or bolded after the first —
becomes a cloze of its own, numbered from c2 in document order. Their formatting
is dropped: the underline was marking a future cloze target and has now served
its purpose.

The whole front becomes the Text field, every block of it. If the back has more
than one line, the first line is the answer and the rest goes to Back Extra.

The note is converted in place: same note id, same tags, same scheduling. Only
one note comes out.
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import cloze, html_model
from ..html_model import Block, Doc, Opaque, Run, SoftBreak
from ..note_view import FieldRoles, NoteView
from ..proposal import Part, Proposal
from ..transition import Output, Verdict

Item = Run | Opaque | SoftBreak


def _plain(items: list[Item]) -> str:
    """Items as text with formatting dropped but opaque markup kept."""
    return "".join(item.raw if isinstance(item, Opaque) else item.text for item in items)


def _lines(items: list[Item]) -> list[list[Item]]:
    """Split a block's items on its soft line breaks."""
    lines: list[list[Item]] = [[]]
    for item in items:
        if isinstance(item, SoftBreak):
            lines.append([])
        else:
            lines[-1].append(item)
    return lines


def _is_marked(item: Item) -> bool:
    return isinstance(item, Run) and (item.bold or item.underline)


def _groups(items: list[Item]) -> list[tuple[int, int]]:
    """Spans of adjacent marked runs, as (start, stop) index pairs.

    Adjacent runs are one target: `<b>This <i>number</i></b>` is a single
    pronoun, not two.
    """
    spans = []
    index = 0
    while index < len(items):
        if _is_marked(items[index]):
            start = index
            while index < len(items) and _is_marked(items[index]):
                index += 1
            spans.append((start, index))
        else:
            index += 1
    return spans


def _hint_from(items: list[Item]) -> str:
    """The pronoun, made safe to use as a hint.

    Anki splits a marker on `::` exactly as we do, so a hint containing one
    cannot round-trip; those become spaces rather than being rejected, since the
    pronoun is prose and the reader will not miss the colons.
    """
    return _plain(items).replace("::", " ").replace("&nbsp;", " ").strip()


@dataclass
class ToCloze:
    """See the module docstring for the rule."""

    cloze_notetype: str
    cloze_roles: FieldRoles
    # "cloze": bold runs after the pronoun become clozes of their own.
    # "ignore": they keep their bold and are left alone. Underlines are clozed
    # either way — that is what an underline means here.
    extra_bold: str = "cloze"
    # "back_extra": a multi-line back puts its first line in the cloze and the
    # rest in Back Extra. "cloze": the whole back goes into the cloze.
    back_tail: str = "back_extra"

    id = "t1"
    label = "Turn the answer into a cloze"
    description = (
        "The bolded pronoun on the front is replaced by a cloze containing the "
        "back, hinted by the pronoun; underlined text becomes further clozes."
    )

    def applies(self, note: NoteView) -> Verdict:
        if note.is_cloze:
            return Verdict.no("this is already a cloze note")
        if not self._pronoun_exists(note):
            return Verdict.no("the front has no bold text to use as the pronoun")
        if not html_model.parse(note.back).blocks:
            return Verdict.no("the back is empty, so there is no answer to fold in")
        return Verdict.yes()

    @staticmethod
    def _pronoun_exists(note: NoteView) -> bool:
        return any(
            isinstance(run, Run) and run.bold
            for block in html_model.parse(note.front).blocks
            for run in block.runs
        )

    def run(self, note: NoteView) -> list[Output]:
        return self.propose(note).outputs()

    def propose(self, note: NoteView) -> Proposal:
        answer, extra = self._split_back(note.back)
        text = self._rewrite_front(note.front, answer)

        def assemble(_shared: str, selected: list[str]) -> list[Output]:
            if not selected:
                return []
            return [
                Output(
                    note=NoteView(
                        notetype=self.cloze_notetype,
                        fields=self._fields(selected[0], extra),
                        roles=self.cloze_roles,
                        tags=list(note.tags),
                        note_id=note.note_id,
                        is_cloze=True,
                    ),
                    action="replace",
                    convert_to=self.cloze_notetype,
                )
            ]

        # Nothing is shared, because there is only ever one card: the note
        # itself, rewritten. The tick box is there to say "no, leave it".
        return Proposal(
            shared="",
            shared_label="",
            part_label="The note, rewritten as a cloze",
            parts=[Part(text)],
            assemble=assemble,
        )

    def _skip(self, items: list[Item]) -> bool:
        """Whether a marked run other than the pronoun should be left alone.

        Only bold-only runs are ever skipped: an underline means "cloze this"
        whatever `extra_bold` says.
        """
        if self.extra_bold != "ignore":
            return False
        return not any(isinstance(item, Run) and item.underline for item in items)

    def _fields(self, text: str, extra: str) -> dict[str, str]:
        fields = {}
        if self.cloze_roles.text:
            fields[self.cloze_roles.text] = text
        if self.cloze_roles.extra:
            fields[self.cloze_roles.extra] = extra
        return fields

    def _split_back(self, back: str) -> tuple[str, str]:
        """The answer, and whatever is left over for Back Extra."""
        blocks = html_model.parse(back).blocks
        if not blocks:
            return "", ""

        if self.back_tail == "cloze":
            # Everything goes into the cloze, line breaks and all.
            lines = [_plain(line) for block in blocks for line in _lines(block.items)]
            return "<br>".join(lines), ""

        first, rest = blocks[0], blocks[1:]
        lines = _lines(first.items)
        answer = _plain(lines[0])

        tail: list[Block] = []
        if len(lines) > 1:
            items: list[Item] = []
            for index, line in enumerate(lines[1:]):
                if index:
                    items.append(SoftBreak())
                items.extend(line)
            tail.append(first.rewritten(items))
        tail.extend(rest)
        return answer, Doc(blocks=tail).html()

    def _rewrite_front(self, front: str, answer: str) -> str:
        doc = html_model.parse(front)

        # The pronoun is the first *bolded* group, which is not necessarily the
        # first marked one — an underline can come before it.
        targets: list[tuple[int, tuple[int, int], bool]] = []
        for block_index, block in enumerate(doc.blocks):
            for span in _groups(block.items):
                is_bold = any(
                    isinstance(item, Run) and item.bold
                    for item in block.items[span[0] : span[1]]
                )
                targets.append((block_index, span, is_bold))

        pronoun = next(index for index, target in enumerate(targets) if target[2])

        markers: dict[int, list[tuple[tuple[int, int], str]]] = {}
        ordinal = 2
        for index, (block_index, span, _bold) in enumerate(targets):
            items = doc.blocks[block_index].items[span[0] : span[1]]
            if index == pronoun:
                marker = cloze.build(1, answer, _hint_from(items) or None)
            elif self._skip(items):
                continue
            else:
                marker = cloze.build(ordinal, _plain(items))
                ordinal += 1
            markers.setdefault(block_index, []).append((span, marker))

        blocks = []
        for block_index, block in enumerate(doc.blocks):
            if block_index not in markers:
                blocks.append(block)  # untouched: keeps its original markup
                continue
            blocks.append(block.rewritten(_apply(block.items, markers[block_index])))
        return Doc(blocks=blocks).html()


def _apply(items: list[Item], markers: list[tuple[tuple[int, int], str]]) -> list[Item]:
    """Replace each marked span with a single unformatted run holding its marker."""
    out: list[Item] = []
    index = 0
    for (start, stop), marker in markers:
        out.extend(items[index:start])
        out.append(Run(marker))
        index = stop
    out.extend(items[index:])
    return out
