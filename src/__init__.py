"""QB Smart Edit — the Anki entry point.

Deliberately boring: it wires hooks to the flow in `ui/` and does nothing else.
Anki imports this file once, at startup, so every change needs a restart.
"""

from __future__ import annotations

from typing import Any

from aqt import gui_hooks, mw
from aqt.qt import QAction, qconnect
from aqt.utils import showText, tooltip

from . import anki_io
from .consts import ADDON_NAME
from .core.config import Config
from .ui import indicator
from .ui.flow import run_on_note
from .ui.reviewer import run_from_reviewer


def load_config() -> Config:
    """Read config.json fresh each time, so edits take effect without a restart."""
    return Config(mw.addonManager.getConfig(__name__) or {})


# --- editor ----------------------------------------------------------------


def run_from_editor(editor: Any) -> None:
    """Flush the webview first, then act on the note as it now stands.

    Reading `editor.note` without flushing transforms whatever the note looked
    like before you started typing, which is the classic way an add-on like this
    goes wrong.
    """

    def then() -> None:
        note_id = anki_io.note_id_of(editor)
        if note_id is None:
            tooltip("QB Smart Edit: add this note first, then edit it.")
            return
        note = mw.col.get_note(note_id)
        run_on_note(
            mw,
            editor.parentWindow,
            note,
            load_config(),
            card=getattr(editor, "card", None),
        )

    editor.call_after_note_saved(then)


def is_our_own_editor(editor: Any) -> bool:
    """True for the editor inside our own review dialog.

    QB Smart Edit has nothing to offer there: those notes are unsaved proposals,
    not notes in the collection, so neither the button nor the shortcut should
    appear.
    """
    return getattr(editor.parentWindow, "smart_edit_owned", False)


def on_editor_shortcuts(shortcuts: list[tuple], editor: Any) -> None:
    if is_our_own_editor(editor):
        return
    shortcuts.append((load_config().shortcut, lambda: run_from_editor(editor)))


def on_editor_buttons(buttons: list[str], editor: Any) -> None:
    # Discoverability: the shortcut is the fast path, the button is how you
    # remember the feature exists. addButton flushes the note for us.
    if is_our_own_editor(editor) or not hasattr(editor, "addButton"):
        return
    buttons.append(
        editor.addButton(
            icon=None,
            cmd="smart_edit",
            func=run_from_editor,
            tip=f"{ADDON_NAME} ({load_config().shortcut})",
            label="SE",
        )
    )


# --- reviewer --------------------------------------------------------------


def on_state_shortcuts(state: str, shortcuts: list[tuple]) -> None:
    config = load_config()
    if state == "review" and config.enable_in_reviewer:
        shortcuts.append((config.shortcut, lambda: run_from_reviewer(mw, config)))


# --- debug helper ----------------------------------------------------------


def show_field_html() -> None:
    """Dump the current card's field HTML, for bug reports. Off unless debug_menu is set."""
    card = getattr(mw.reviewer, "card", None)
    if card is None:
        tooltip("QB Smart Edit: start a review to inspect a note.")
        return
    note = card.note()
    dump = "\n\n".join(f"--- {name} ---\n{value}" for name, value in note.items())
    showText(dump, parent=mw, title=f"{ADDON_NAME}: field HTML", copyBtn=True)


def setup_menu() -> None:
    action = QAction(f"{ADDON_NAME}: show field HTML", mw)
    qconnect(action.triggered, show_field_html)
    mw.form.menuTools.addAction(action)


def setup() -> None:
    gui_hooks.editor_did_init_shortcuts.append(on_editor_shortcuts)
    gui_hooks.editor_did_init_buttons.append(on_editor_buttons)
    gui_hooks.state_shortcuts_will_change.append(on_state_shortcuts)
    indicator.setup(load_config)
    if load_config().debug_menu:
        setup_menu()


if mw is not None:
    setup()
