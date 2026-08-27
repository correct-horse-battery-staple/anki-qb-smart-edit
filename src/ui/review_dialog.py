"""The accept/reject dialog: look the results over, edit them, then apply.

The editing widget is Anki's own editor, so formatting, cloze buttons and media
handling come for free. It is constructed in ADD_CARDS mode deliberately: in
that mode the editor never writes to the collection by itself (see
`editor_legacy.py`, `if not self.addMode: self._save_current_note()`), which is
what lets the dialog hold unsaved notes and write nothing until Apply.

Each result also carries a tick. Untick one and it is not written: the results a
transition proposes are a suggestion, and the third card off a long note is often
not worth having. Unticking the result marked "replaces the original" leaves the
original note exactly as it was.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import aqt
from anki.notes import Note
from aqt.qt import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    qconnect,
)
from aqt.utils import restoreGeom, saveGeom

from ..core.transition import Output

GEOM_KEY = "smart_edit_review"


def _editor_class() -> Any:
    """The legacy editor if this Anki still has it, the new one otherwise."""
    return getattr(aqt.editor, "Editor", None) or aqt.editor.NewEditor


class ReviewDialog(QDialog):
    """Shows one unsaved note per result, with arrows to move between them."""

    def __init__(
        self,
        mw: Any,
        parent: QWidget,
        transition: Any,
        outputs: list[Output],
        notetypes: list[dict[str, Any]],
        on_accept: Callable[[list[Output]], None],
    ) -> None:
        super().__init__(parent)
        # Marks every editor this dialog owns, so the add-on does not offer
        # itself inside its own review dialog. Read via getattr in __init__.py,
        # which keeps that check from importing this module.
        self.smart_edit_owned = True
        self.mw = mw
        self.transition = transition
        self.outputs = outputs
        self.on_accept = on_accept
        self.index = 0
        self.included = [True] * len(outputs)

        # One unsaved note per result, each of the notetype that result will end
        # up as — which is not the source notetype when the transition converts
        # it. These are never added to the collection; they exist so the editor
        # has something real to edit.
        self.notes: list[Note] = []
        for output, notetype in zip(outputs, notetypes):
            note = mw.col.new_note(notetype)
            for name, value in output.note.fields.items():
                if name in note:
                    note[name] = value
            note.tags = list(output.note.tags)
            self.notes.append(note)

        self.setWindowTitle(f"Smart Edit — {transition.label}")
        self._build()
        restoreGeom(self, GEOM_KEY)
        self._show_current()

    # --- construction ------------------------------------------------------

    def _build(self) -> None:
        layout = QVBoxLayout(self)

        rule = QLabel(self.transition.description)
        rule.setWordWrap(True)
        layout.addWidget(rule)

        # The whole row is about choosing between results, so with one result
        # there is nothing for it to say: no result to move to, and unticking
        # the only card would just be Cancel by another name.
        self.nav = QWidget()
        nav = QHBoxLayout(self.nav)
        nav.setContentsMargins(0, 0, 0, 0)
        self.previous_button = QPushButton("◀")
        self.next_button = QPushButton("▶")
        self.position_label = QLabel()
        self.include_box = QCheckBox("Create this card")
        self.action_label = QLabel()
        qconnect(self.previous_button.clicked, lambda: self._step(-1))
        qconnect(self.next_button.clicked, lambda: self._step(1))
        qconnect(self.include_box.toggled, self._include_toggled)
        nav.addWidget(self.previous_button)
        nav.addWidget(self.position_label)
        nav.addWidget(self.next_button)
        nav.addSpacing(16)
        nav.addWidget(self.include_box)
        nav.addStretch()
        nav.addWidget(self.action_label)
        self.nav.setVisible(len(self.notes) > 1)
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

        self._update_apply()
        self.resize(700, 620)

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
        self.position_label.setText(f"Result {self.index + 1} of {len(self.notes)}")
        self.action_label.setText(
            "replaces the original"
            if self.outputs[self.index].action == "replace"
            else "new note"
        )
        # Set without firing the toggled handler, which would rewrite the state
        # we are only displaying.
        self.include_box.blockSignals(True)
        self.include_box.setChecked(self.included[self.index])
        self.include_box.blockSignals(False)

        self.previous_button.setEnabled(self.index > 0)
        self.next_button.setEnabled(self.index < len(self.notes) - 1)
        self.editor.set_note(note)

    def _flush(self, then: Callable[[], None]) -> None:
        """Push the webview's contents into the in-memory note, then continue.

        In ADD_CARDS mode this does not touch the collection.
        """
        self.editor.call_after_note_saved(then)

    # --- selection ---------------------------------------------------------

    def _include_toggled(self, checked: bool) -> None:
        self.included[self.index] = checked
        self._update_apply()

    def _update_apply(self) -> None:
        count = sum(self.included)
        self.apply_button.setText(f"Apply ({count} note{'' if count == 1 else 's'})")
        self.apply_button.setEnabled(count > 0)

    # --- finishing ---------------------------------------------------------

    def _accept(self) -> None:
        self._flush(self._collect_and_close)

    def _collect_and_close(self) -> None:
        for output, note in zip(self.outputs, self.notes):
            output.note.fields = dict(note.items())
            output.note.tags = list(note.tags)
        outputs = [
            output
            for output, included in zip(self.outputs, self.included)
            if included
        ]
        self.accept()
        if outputs:
            self.on_accept(outputs)

    def done(self, result: int) -> None:
        saveGeom(self, GEOM_KEY)
        self.editor.cleanup()
        super().done(result)
