"""The accept/reject dialog: what will be made, and which parts of it you want.

The shape of the dialog comes from the shape of the change. Every transition
produces cards that share something — the key fact repeated on each card, or the
answer the original keeps — plus a list of parts, each of which may or may not
become a card. So the shared text is shown once at the top, and each part gets a
box with a tick.

That is the whole interface: no paging between finished results, and the thing
they have in common is stated once instead of being repeated in every one.

Each box shows the text as it will read. `Edit` swaps it for the underlying HTML,
which is what a cloze marker actually lives in, and edits flow straight back into
the proposal.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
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


class BlockView(QWidget):
    """One piece of text: shown as it reads, editable as the HTML underneath."""

    def __init__(self, html: str, on_change: Callable[[str], None]) -> None:
        super().__init__()
        self.on_change = on_change

        self.label = QLabel(html)
        self.label.setTextFormat(Qt.TextFormat.RichText)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.editor = QPlainTextEdit(html)
        self.editor.setVisible(False)
        self.editor.setMaximumHeight(120)
        qconnect(self.editor.textChanged, self._edited)

        self.toggle = QPushButton("Edit")
        self.toggle.setCheckable(True)
        self.toggle.setFixedWidth(60)
        qconnect(self.toggle.toggled, self._set_editing)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.label, stretch=1)
        row.addWidget(self.editor, stretch=1)
        row.addWidget(self.toggle, alignment=Qt.AlignmentFlag.AlignTop)

    def _set_editing(self, editing: bool) -> None:
        self.label.setVisible(not editing)
        self.editor.setVisible(editing)
        self.toggle.setText("Done" if editing else "Edit")

    def _edited(self) -> None:
        html = self.editor.toPlainText()
        self.label.setText(html)
        self.on_change(html)


class ReviewDialog(QDialog):
    """Shows a proposal: its shared text, and a tick box per candidate card."""

    def __init__(
        self,
        parent: QWidget,
        transition: Any,
        proposal: Proposal,
        on_accept: Callable[[list[Output]], None],
    ) -> None:
        super().__init__(parent)
        # Marks editors this dialog owns; see is_our_own_editor in __init__.py.
        self.smart_edit_owned = True
        self.transition = transition
        self.proposal = proposal
        self.on_accept = on_accept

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
            shared = QGroupBox(self.proposal.shared_label)
            box = QVBoxLayout(shared)
            box.addWidget(BlockView(self.proposal.shared, self._shared_changed))
            layout.addWidget(shared)

        layout.addWidget(self._parts_area(), stretch=1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        self.apply_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        qconnect(buttons.accepted, self._accept)
        qconnect(buttons.rejected, self.reject)
        layout.addWidget(buttons)

        self.resize(680, 560)

    def _parts_area(self) -> QWidget:
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.setContentsMargins(0, 0, 0, 0)

        for index, part in enumerate(self.proposal.parts, start=1):
            group = QGroupBox(f"{self.proposal.part_label} {index}")
            group.setCheckable(True)
            group.setChecked(part.selected)
            qconnect(group.toggled, self._make_toggle(part))

            box = QVBoxLayout(group)
            box.addWidget(BlockView(part.html, self._make_setter(part)))
            column.addWidget(group)

        column.addStretch()

        area = QScrollArea()
        area.setWidget(inner)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        return area

    def _make_toggle(self, part: Any) -> Callable[[bool], None]:
        def toggled(checked: bool) -> None:
            part.selected = checked
            self._update_apply()

        return toggled

    def _make_setter(self, part: Any) -> Callable[[str], None]:
        def setter(html: str) -> None:
            part.html = html
            self._update_apply()

        return setter

    def _shared_changed(self, html: str) -> None:
        self.proposal.shared = html
        self._update_apply()

    # --- finishing ---------------------------------------------------------

    def _update_apply(self) -> None:
        """Apply says how many notes will be written, and refuses to write none.

        The count is not the tick count: T2 rewrites the original whether or not
        any new cards are wanted, and a cloze pairing with no markers in it is
        dropped, so the honest number is however many notes the proposal would
        actually produce.
        """
        count = len(self.proposal.outputs())
        self.apply_button.setText(f"Apply ({count} note{'' if count == 1 else 's'})")
        self.apply_button.setEnabled(count > 0)

    def _accept(self) -> None:
        outputs = self.proposal.outputs()
        self.accept()
        if outputs:
            self.on_accept(outputs)

    def done(self, result: int) -> None:
        saveGeom(self, GEOM_KEY)
        super().done(result)
