"""The accept/reject dialog: what will be made, and which parts of it you want.

The shape of the dialog comes from the shape of the change. Every transition
produces cards that share something — the key fact repeated on each card, or the
answer the original keeps — plus a list of parts, each of which may or may not
become a card. So the shared text is shown once at the top, and each part gets a
box with a tick.

Editing is Anki's own editor, one pane at the bottom, driven by whichever box you
pressed Edit on. A box holds a *fragment* rather than a note, so the pane edits a
scratch note that is never added to the collection: the fragment goes into its
first field, and that field is read back when you move on. The editor is built in
ADD_CARDS mode, which is what stops it writing to the collection by itself (see
`editor_legacy.py`, `if not self.addMode: self._save_current_note()`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import aqt
from aqt.qt import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    Qt,
    QVBoxLayout,
    QWidget,
    qconnect,
)
from aqt.utils import restoreGeom, saveGeom

from ..core.proposal import Proposal
from ..core.transition import Output

GEOM_KEY = "smart_edit_review"


def _editor_class() -> Any:
    """The legacy editor if this Anki still has it, the new one otherwise."""
    return getattr(aqt.editor, "Editor", None) or aqt.editor.NewEditor


class BlockView(QWidget):
    """One piece of text: a preview, and a button that opens it for editing."""

    def __init__(self, html: str, on_edit: Callable[[BlockView], None]) -> None:
        super().__init__()
        self.html = html
        self.on_edit = on_edit

        self.label = QLabel(html)
        self.label.setTextFormat(Qt.TextFormat.RichText)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.button = QPushButton("Edit")
        self.button.setCheckable(True)
        # Sized from its own text rather than a guessed pixel width: Anki's
        # button padding varies with the theme, and a fixed width clips the label.
        self.button.setMinimumWidth(self.button.sizeHint().width() + 24)
        qconnect(self.button.clicked, lambda: self.on_edit(self))

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.label, stretch=1)
        row.addWidget(self.button, alignment=Qt.AlignmentFlag.AlignTop)

    def set_html(self, html: str) -> None:
        self.html = html
        self.label.setText(html)

    def set_editing(self, editing: bool) -> None:
        self.button.setChecked(editing)
        self.button.setText("Done" if editing else "Edit")


class ReviewDialog(QDialog):
    """Shows a proposal: its shared text, and a tick box per candidate card."""

    def __init__(
        self,
        mw: Any,
        parent: QWidget,
        transition: Any,
        proposal: Proposal,
        notetype: dict[str, Any],
        on_accept: Callable[[list[Output]], None],
    ) -> None:
        super().__init__(parent)
        # Marks editors this dialog owns; see is_our_own_editor in __init__.py.
        self.smart_edit_owned = True
        self.mw = mw
        self.transition = transition
        self.proposal = proposal
        self.notetype = notetype
        self.on_accept = on_accept

        # The box currently open in the editor pane, and where its text goes.
        self.editing: BlockView | None = None
        self.write_back: Callable[[str], None] | None = None

        self.setWindowTitle(f"Smart Edit — {transition.label}")
        self._build()
        restoreGeom(self, GEOM_KEY)
        self._update_apply()

    # --- construction ------------------------------------------------------

    def _build(self) -> None:
        layout = QVBoxLayout(self)

        rule = QLabel(self.transition.description)
        rule.setWordWrap(True)
        layout.addWidget(rule)

        if self.proposal.shared:
            group = QGroupBox(self.proposal.shared_label)
            box = QVBoxLayout(group)
            view = BlockView(self.proposal.shared, self._toggle_editing)
            self.shared_view = view
            box.addWidget(view)
            layout.addWidget(group)

        layout.addWidget(self._parts_area(), stretch=1)
        layout.addWidget(self._editor_pane())

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        self.apply_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        qconnect(buttons.accepted, self._accept)
        qconnect(buttons.rejected, self.reject)
        layout.addWidget(buttons)

        self.resize(720, 620)

    def _parts_area(self) -> QWidget:
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.setContentsMargins(0, 0, 0, 0)
        self.part_views: dict[BlockView, Any] = {}

        for index, part in enumerate(self.proposal.parts, start=1):
            group = QGroupBox(f"{self.proposal.part_label} {index}")
            group.setCheckable(True)
            group.setChecked(part.selected)
            qconnect(group.toggled, self._make_toggle(part))

            view = BlockView(part.html, self._toggle_editing)
            self.part_views[view] = part
            QVBoxLayout(group).addWidget(view)
            column.addWidget(group)

        column.addStretch()

        area = QScrollArea()
        area.setWidget(inner)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        return area

    def _editor_pane(self) -> QWidget:
        self.pane = QWidget()
        self.pane.setVisible(False)
        column = QVBoxLayout(self.pane)
        column.setContentsMargins(0, 0, 0, 0)

        self.editing_label = QLabel()
        column.addWidget(self.editing_label)

        host = QWidget()
        column.addWidget(host)
        self.editor = _editor_class()(
            self.mw, host, self, editor_mode=aqt.editor.EditorMode.ADD_CARDS
        )
        self.pane.setMinimumHeight(260)
        return self.pane

    # --- editing -----------------------------------------------------------

    def _field_name(self) -> str:
        return self.notetype["flds"][0]["name"]

    def _toggle_editing(self, view: BlockView) -> None:
        """Open `view` in the editor pane, or close it if it is already open."""
        if self.editing is view:
            self._flush(self._close_editor)
            return
        self._flush(lambda: self._open_editor(view))

    def _open_editor(self, view: BlockView) -> None:
        if self.editing is not None:
            self.editing.set_editing(False)

        self.editing = view
        part = self.part_views.get(view)
        if part is None:
            self.write_back = self._set_shared
            title = self.proposal.shared_label
        else:
            self.write_back = lambda html, part=part: self._set_part(part, html)
            title = self._title_of(view)

        view.set_editing(True)
        self.editing_label.setText(
            f"Editing: {title} — the “{self._field_name()}” field holds its text."
        )

        note = self.mw.col.new_note(self.notetype)
        note[self._field_name()] = view.html
        self.editor.set_note(note)
        self.pane.setVisible(True)

    def _close_editor(self) -> None:
        if self.editing is not None:
            self.editing.set_editing(False)
        self.editing = None
        self.write_back = None
        self.pane.setVisible(False)

    def _flush(self, then: Callable[[], None]) -> None:
        """Push the webview's text into our model, then continue.

        In ADD_CARDS mode this does not touch the collection: it only fills in
        the scratch note the editor is holding, which we then read.
        """
        if self.editing is None:
            then()
            return

        view, write_back = self.editing, self.write_back

        def collect() -> None:
            note = getattr(self.editor, "note", None)
            if note is not None and write_back is not None:
                html = note[self._field_name()]
                view.set_html(html)
                write_back(html)
            self._update_apply()
            then()

        self.editor.call_after_note_saved(collect)

    def _title_of(self, view: BlockView) -> str:
        part = self.part_views.get(view)
        if part is None:
            return self.proposal.shared_label
        index = self.proposal.parts.index(part) + 1
        return f"{self.proposal.part_label} {index}"

    def _set_shared(self, html: str) -> None:
        self.proposal.shared = html

    def _set_part(self, part: Any, html: str) -> None:
        part.html = html

    # --- selection ---------------------------------------------------------

    def _make_toggle(self, part: Any) -> Callable[[bool], None]:
        def toggled(checked: bool) -> None:
            part.selected = checked
            self._update_apply()

        return toggled

    # --- finishing ---------------------------------------------------------

    def _update_apply(self) -> None:
        """Apply says how many notes will be written, and refuses to write none.

        The count is not the tick count: T2 rewrites the original whether or not
        any new cards are wanted, and a cloze pairing with no markers in it is
        dropped, so the honest number is however many notes would be produced.
        """
        count = len(self.proposal.outputs())
        self.apply_button.setText(f"Apply ({count} note{'' if count == 1 else 's'})")
        self.apply_button.setEnabled(count > 0)

    def _accept(self) -> None:
        self._flush(self._finish)

    def _finish(self) -> None:
        outputs = self.proposal.outputs()
        self.accept()
        if outputs:
            self.on_accept(outputs)

    def done(self, result: int) -> None:
        saveGeom(self, GEOM_KEY)
        self.editor.cleanup()
        super().done(result)
