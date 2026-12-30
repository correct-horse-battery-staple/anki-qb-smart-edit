"""The accept/reject dialog: look the results over, edit them, then apply.

The editing widget is Anki's own editor, so formatting, cloze buttons and media
handling come for free. It is constructed in ADD_CARDS mode deliberately: in
that mode the editor never writes to the collection by itself (see
`editor_legacy.py`, `if not self.addMode: self._save_current_note()`), which is
what lets the dialog hold unsaved notes and write nothing until Apply.

The dialog holds the live `Proposal`, not a finished list of results:
merging two results combines their content into one editable card, and
unmerging splits a merged result back into its original parts. Every
arrangement of slots always produces a note for each slot -- there is no way
to simply discard a slot's content, only to fold it into a neighbor.

A merge or unmerge only rebuilds the note(s) at the position(s) it actually
changed (`_replace_range`); every other note -- edited or not -- is left
alone. That is what lets you edit one card, then freely merge or unmerge
elsewhere, without losing that edit: only merging or unmerging the edited
card itself discards its edit, since that card's content is re-derived fresh.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import aqt
from anki.notes import Note
from aqt.qt import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    qconnect,
)
from aqt.utils import restoreGeom, saveGeom, tooltip

from ..core.proposal import Proposal
from ..core.transition import Output

GEOM_KEY = "smart_edit_review"


def _editor_class() -> Any:
    """The legacy editor if this Anki still has it, the new one otherwise."""
    return getattr(aqt.editor, "Editor", None) or aqt.editor.NewEditor


class ReviewDialog(QDialog):
    """Shows one unsaved note per slot, with arrows to move between them."""

    def __init__(
        self,
        mw: Any,
        parent: QWidget,
        transition: Any,
        proposal: Proposal,
        notetypes_for: Callable[[list[Output]], list[dict[str, Any]] | None],
        on_accept: Callable[[list[Output]], None],
    ) -> None:
        super().__init__(parent)
        # Marks every editor this dialog owns, so the add-on does not offer
        # itself inside its own review dialog. Read via getattr in __init__.py,
        # which keeps that check from importing this module.
        self.smart_edit_owned = True
        self.mw = mw
        self.transition = transition
        self.proposal = proposal
        self.notetypes_for = notetypes_for
        self.on_accept = on_accept
        self.index = 0

        self.setWindowTitle(f"QB Smart Edit — {transition.label}")
        self._build()
        restoreGeom(self, GEOM_KEY)

        # Nothing to preserve yet: build every note from scratch.
        outputs = self.proposal.outputs()
        notetypes = self.notetypes_for(outputs)
        if notetypes is None:
            # flow.py already validated this before opening the dialog, so
            # this should be unreachable; fail loudly rather than open a
            # broken dialog if it somehow isn't.
            raise ValueError("no valid notetypes for the initial proposal")
        self.outputs = outputs
        self.notes = [
            self._new_note(output, notetype)
            for output, notetype in zip(outputs, notetypes)
        ]
        self._show_current()

    # --- construction ------------------------------------------------------

    def _build(self) -> None:
        layout = QVBoxLayout(self)

        rule = QLabel(self.transition.description)
        rule.setWordWrap(True)
        layout.addWidget(rule)

        self.nav = QWidget()
        nav = QHBoxLayout(self.nav)
        nav.setContentsMargins(0, 0, 0, 0)
        self.previous_button = QPushButton("◀")
        self.next_button = QPushButton("▶")
        self.position_label = QLabel()
        self.merge_previous_button = QPushButton("⇤ Merge into previous")
        self.merge_next_button = QPushButton("Merge into next ⇒")
        self.unmerge_button = QPushButton("Unmerge")
        self.action_label = QLabel()
        qconnect(self.previous_button.clicked, lambda: self._step(-1))
        qconnect(self.next_button.clicked, lambda: self._step(1))
        qconnect(self.merge_previous_button.clicked, lambda: self._merge("previous"))
        qconnect(self.merge_next_button.clicked, lambda: self._merge("next"))
        qconnect(self.unmerge_button.clicked, self._unmerge)
        nav.addWidget(self.previous_button)
        nav.addWidget(self.position_label)
        nav.addWidget(self.next_button)
        nav.addSpacing(16)
        nav.addWidget(self.merge_previous_button)
        nav.addWidget(self.merge_next_button)
        nav.addWidget(self.unmerge_button)
        nav.addStretch()
        nav.addWidget(self.action_label)
        layout.addWidget(self.nav)

        editor_widget = QWidget(self)
        layout.addWidget(editor_widget, stretch=1)
        self.editor = _editor_class()(
            self.mw,
            editor_widget,
            self,
            editor_mode=aqt.editor.EditorMode.ADD_CARDS,
        )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        self.apply_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        qconnect(buttons.accepted, self._accept)
        qconnect(buttons.rejected, self.reject)
        layout.addWidget(buttons)

        self.resize(700, 620)

    def _new_note(self, output: Output, notetype: dict[str, Any]) -> Note:
        note = self.mw.col.new_note(notetype)
        for name, value in output.note.fields.items():
            if name in note:
                note[name] = value
        note.tags = list(output.note.tags)
        return note

    # --- navigation --------------------------------------------------------

    def _step(self, delta: int) -> None:
        target = self.index + delta
        if not 0 <= target < len(self.notes):
            return
        # Flush this note's edits before moving, or they are lost.
        self._flush(lambda: self._go_to(target))

    def _go_to(self, index: int) -> None:
        self.index = index
        self._show_current()

    def _show_current(self) -> None:
        note = self.notes[self.index]
        output = self.outputs[self.index]
        slot_index = output.slot_index
        self.position_label.setText(f"Result {self.index + 1} of {len(self.notes)}")
        self.action_label.setText(
            "replaces the original" if output.action == "replace" else "new note"
        )
        self.previous_button.setEnabled(self.index > 0)
        self.next_button.setEnabled(self.index < len(self.notes) - 1)
        # Merge/unmerge operate in slot-space, not display-space: a slot index
        # of None (T2's replacement, built from the shared answer alone, not
        # any single slot) can never be merged or unmerged. Checking slot-space
        # boundaries here (not display-adjacency) is what keeps this agreeing
        # with what _merge/_unmerge actually do -- see their docstrings.
        self.merge_previous_button.setEnabled(
            slot_index is not None and slot_index > 0
        )
        self.merge_next_button.setEnabled(
            slot_index is not None and slot_index < len(self.proposal.slots) - 1
        )
        self.unmerge_button.setEnabled(
            slot_index is not None and len(self.proposal.slots[slot_index].parts) > 1
        )
        self.editor.set_note(note)

    def _flush(self, then: Callable[[], None]) -> None:
        """Push the webview's contents into the in-memory note, then continue.

        In ADD_CARDS mode this does not touch the collection.
        """
        self.editor.call_after_note_saved(then)

    # --- merging -------------------------------------------------------------

    def _merge(self, direction: str) -> None:
        """Merge the slot behind the current card with its slot-space neighbor.

        The display range being replaced ([lo, old_hi), the two consecutive
        *display* positions currently showing the two slots involved) is
        always self.index and its display-adjacent neighbor, regardless of
        what slot_index either one carries -- merging two slots always
        collapses their two outputs, wherever they are, into one output at
        the lower of the two display positions. Only the *operation* --
        which two slots -- needs slot_index; the range to splice does not.
        """
        index = self.index
        slot_index = self.outputs[index].slot_index
        if slot_index is None:
            return  # button should have been disabled; ignore defensively
        if direction == "previous":
            lo, old_hi = index - 1, index + 1
        else:
            lo, old_hi = index, index + 2
        try:
            self.proposal.merge(slot_index, direction)
        except ValueError:
            return  # button should have been disabled; ignore defensively
        self._replace_range(lo, old_hi, focus_index=lo)

    def _unmerge(self) -> None:
        index = self.index
        slot_index = self.outputs[index].slot_index
        if slot_index is None:
            return  # button should have been disabled; ignore defensively
        try:
            self.proposal.unmerge(slot_index)
        except ValueError:
            return  # button should have been disabled; ignore defensively
        self._replace_range(index, index + 1, focus_index=index)

    def _replace_range(self, lo: int, old_hi: int, focus_index: int) -> None:
        """Rebuild the notes covering the slots a merge or unmerge just changed.

        self.outputs is always replaced wholesale with the freshly recomputed
        Proposal.outputs() -- it is cheap, stateless data (never edited
        directly; _collect_and_close always overwrites output.note.fields from
        the corresponding Note before using it), so every slot_index is
        correct by construction, everywhere, on every call. Only self.notes
        needs the careful splice: `[lo, old_hi)` is the range in the
        *previous* self.notes that the operation replaced, and the new span's
        size is derived from the overall length change rather than assumed
        (a merge always removes exactly one slot's worth, an unmerge adds
        however many parts it split into, and either can occasionally produce
        one fewer output than slots if the result has no marker of its own).
        Everything in self.notes outside `[lo, old_hi)`, edited or not, is
        left untouched -- Python's slice assignment grows or shrinks the list
        to fit automatically.
        """
        outputs = self.proposal.outputs()
        notetypes = self.notetypes_for(outputs)
        if notetypes is None:
            tooltip(
                "QB Smart Edit: a notetype this change needs is no longer available.",
                parent=self,
            )
            return
        new_span = (old_hi - lo) + (len(outputs) - len(self.notes))
        new_outputs = outputs[lo : lo + new_span]
        new_notetypes = notetypes[lo : lo + new_span]
        self.outputs = outputs
        self.notes[lo:old_hi] = [
            self._new_note(output, notetype)
            for output, notetype in zip(new_outputs, new_notetypes)
        ]
        assert self.notes, "a merge/unmerge must never leave zero results"
        self.index = min(focus_index, len(self.notes) - 1)
        self._show_current()

    # --- finishing ---------------------------------------------------------

    def _accept(self) -> None:
        self._flush(self._collect_and_close)

    def _collect_and_close(self) -> None:
        for output, note in zip(self.outputs, self.notes):
            output.note.fields = dict(note.items())
            output.note.tags = list(note.tags)
        self.accept()
        self.on_accept(self.outputs)

    def done(self, result: int) -> None:
        saveGeom(self, GEOM_KEY)
        self.editor.cleanup()
        super().done(result)
