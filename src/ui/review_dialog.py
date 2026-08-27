"""The accept/reject dialog: look the results over, edit them, then apply.

The editing widget is Anki's own editor, so formatting, cloze buttons and media
handling come for free. It is constructed in ADD_CARDS mode deliberately: in
that mode the editor never writes to the collection by itself (see
`editor_legacy.py`, `if not self.addMode: self._save_current_note()`), which is
what lets the dialog hold unsaved notes and write nothing until Apply.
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

        nav = QHBoxLayout()
        self.previous_button = QPushButton("◀")
        self.next_button = QPushButton("▶")
        self.position_label = QLabel()
        self.action_label = QLabel()
        qconnect(self.previous_button.clicked, lambda: self._step(-1))
        qconnect(self.next_button.clicked, lambda: self._step(1))
        nav.addWidget(self.previous_button)
        nav.addWidget(self.position_label)
        nav.addWidget(self.next_button)
        nav.addStretch()
        nav.addWidget(self.action_label)
        layout.addLayout(nav)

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
        self.apply_button.setText(f"Apply ({len(self.outputs)})")
        qconnect(buttons.accepted, self._accept)
        qconnect(buttons.rejected, self.reject)
        layout.addWidget(buttons)

        self.resize(700, 600)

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
        self.previous_button.setEnabled(self.index > 0)
        self.next_button.setEnabled(self.index < len(self.notes) - 1)
        self.editor.set_note(note)

    def _flush(self, then: Callable[[], None]) -> None:
        """Push the webview's contents into the in-memory note, then continue.

        In ADD_CARDS mode this does not touch the collection.
        """
        self.editor.call_after_note_saved(then)

    # --- finishing ---------------------------------------------------------

    def _accept(self) -> None:
        self._flush(self._collect_and_close)

    def _collect_and_close(self) -> None:
        for output, note in zip(self.outputs, self.notes):
            output.note.fields = dict(note.items())
            output.note.tags = list(note.tags)
        outputs = list(self.outputs)
        self.accept()
        self.on_accept(outputs)

    def done(self, result: int) -> None:
        saveGeom(self, GEOM_KEY)
        self.editor.cleanup()
        super().done(result)
