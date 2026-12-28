"""What a transition is.

A transition is a pure function from one note to the notes that should replace
it. It never touches the collection, never decides which deck anything lands in
and never saves anything — that is the shell's job (`anki_io.py`). Adding a
fourth transition is one file plus one line in the registry.

`description` is load-bearing: the dialog shows it as the rule it is about to
apply, and `applies()` returns the same kind of prose when it declines, which is
what the editor's indicator puts in its tooltip. The behaviour and its
documentation therefore cannot drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from .note_view import NoteView


@dataclass(frozen=True)
class Verdict:
    """Whether a transition offers itself, and if not, why not."""

    ok: bool
    reason: str = ""

    def __bool__(self) -> bool:
        return self.ok

    @staticmethod
    def yes() -> Verdict:
        return Verdict(True)

    @staticmethod
    def no(reason: str) -> Verdict:
        return Verdict(False, reason)


@dataclass(frozen=True)
class Output:
    """One note a transition produced, and what should be done with it."""

    note: NoteView
    action: str  # "replace" — rewrite the original, keeping id, tags, history
    #              "new"     — add a note
    # Notetype this note should be converted to first, when the transition
    # changes what kind of note it is (T1 turns front/back into cloze). None
    # means leave the notetype alone.
    convert_to: str | None = None
    # Original ordinal -> this note's renumbered ordinal, for every marker
    # that survived onto it. Empty for transitions that don't renumber
    # clozes across a split. See core/transitions/t3_split_cloze.py.
    ordinal_map: dict[int, int] = field(default_factory=dict)
    # Which slot (see core/proposal.py) this note came from, for the review
    # dialog's merge/unmerge controls -- None for an output not derived from
    # any single slot (T2's replacement, built from the shared answer alone).
    slot_index: int | None = None
    # Ordinals on *this* note (already renumbered) whose card must not inherit
    # scheduling, even though ordinal_map says where they came from. T3 uses it
    # for a key fact that stays clozed on an added note: the original's history
    # for that fact belongs to the note being replaced, and cloning it would
    # leave a never-seen card due as if it had been reviewed. The map stays
    # complete regardless -- ordinal_map_is_current compares it against the
    # text, so shortening it would read as a stale map and disable the
    # scheduling transfer for the whole run.
    fresh_ordinals: frozenset[int] = field(default_factory=frozenset)


class Transition(Protocol):
    id: str
    label: str
    description: str

    def applies(self, note: NoteView) -> Verdict: ...

    def propose(self, note: NoteView) -> Any:
        """The change as the dialog draws it. See core/proposal.py."""
        ...

    def run(self, note: NoteView) -> list[Output]:
        """Every note this would write, with nothing unticked. `propose` first."""
        ...
