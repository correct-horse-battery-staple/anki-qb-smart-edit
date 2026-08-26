"""Entry point loaded by Anki when the add-on is enabled.

Anki imports this module once at startup, so keep the work here to registering
hooks and menu actions; anything heavier belongs in a lazily imported module.
"""

from __future__ import annotations

from typing import Any

from aqt import mw
from aqt.qt import QAction, qconnect
from aqt.utils import showInfo

from .consts import ADDON_NAME


def get_config() -> dict[str, Any]:
    return mw.addonManager.getConfig(__name__) or {}


def on_menu_action() -> None:
    config = get_config()
    showInfo(config.get("greeting", "Hello from the add-on!"), title=ADDON_NAME)


def setup_menu() -> None:
    if not get_config().get("show_menu_item", True):
        return
    action = QAction(ADDON_NAME, mw)
    qconnect(action.triggered, on_menu_action)
    mw.form.menuTools.addAction(action)


# mw is None when the module is imported outside of the Anki GUI (e.g. tests).
if mw is not None:
    setup_menu()
