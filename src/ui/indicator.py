"""The badge in the corner of the editor: does anything apply to this note?

Drawn by injecting a stylesheet and a script into the editor's webview, which
the legacy editor allows through `webview_will_set_content` with the editor as
the context. The SvelteKit editor does not expose that seam, so under it the
badge simply never appears and the toolbar button carries the feature instead.

The tooltip is built from the same `Verdict.reason` strings the flow shows when
you press the shortcut, so the badge and the message cannot disagree.
"""

from __future__ import annotations

import json
import weakref
from typing import Any

from aqt import gui_hooks, mw

from .. import anki_io
from ..core.config import Config
from ..core.transitions import build_registry

# Editors we have injected into, so a typing timer can refresh them. Weak, so a
# closed browser window is not kept alive by this module.
_editors: weakref.WeakSet = weakref.WeakSet()


def _package() -> str:
    return mw.addonManager.addonFromModule(__name__)


def _is_editor_webview(context: Any) -> bool:
    """True for either editor's webview, and nothing else."""
    return hasattr(context, "web") and hasattr(context, "parentWindow")


def on_webview_will_set_content(web_content: Any, context: Any) -> None:
    if not _is_editor_webview(context):
        return
    if getattr(context.parentWindow, "smart_edit_owned", False):
        return  # our own review dialog
    package = _package()
    web_content.css.append(f"/_addons/{package}/web/indicator.css")
    web_content.js.append(f"/_addons/{package}/web/indicator.js")


def refresh(editor: Any, config: Config) -> None:
    """Recompute the badge for whatever this editor is showing."""
    note = getattr(editor, "note", None)
    if note is None:
        return  # SvelteKit editor: no synchronous note, no badge

    view = anki_io.to_view(note, config)
    verdicts = [
        (transition, transition.applies(view)) for transition in build_registry(config)
    ]
    applicable = [transition for transition, verdict in verdicts if verdict.ok]

    if applicable:
        state = "ready"
        label = f"QB Smart Edit: {len(applicable)}"
        tooltip = "Available:\n" + "\n".join(f"• {t.label}" for t in applicable)
    else:
        state = "idle"
        label = "QB Smart Edit"
        tooltip = "Nothing applies to this note:\n" + "\n".join(
            f"✗ {transition.label} — {verdict.reason}" for transition, verdict in verdicts
        )

    editor.web.eval(
        "smartEditIndicator(%s, %s, %s);"
        % (json.dumps(state), json.dumps(label), json.dumps(tooltip))
    )


def on_editor_did_load_note(editor: Any, load_config: Any) -> None:
    config = load_config()
    if not config.show_indicator or getattr(
        editor.parentWindow, "smart_edit_owned", False
    ):
        return
    _editors.add(editor)
    refresh(editor, config)


def on_typing_timer(note: Any, load_config: Any) -> None:
    """Update while you type, so the badge tracks unsaved edits."""
    config = load_config()
    if not config.show_indicator:
        return
    for editor in list(_editors):
        current = getattr(editor, "note", None)
        if current is None or current.id != note.id:
            continue
        try:
            refresh(editor, config)
        except RuntimeError:
            _editors.discard(editor)  # webview already torn down


def setup(load_config: Any) -> None:
    mw.addonManager.setWebExports(__name__, r"web/.*\.(css|js)")
    gui_hooks.webview_will_set_content.append(on_webview_will_set_content)
    gui_hooks.editor_did_load_note.append(
        lambda editor: on_editor_did_load_note(editor, load_config)
    )
    gui_hooks.editor_did_fire_typing_timer.append(
        lambda note: on_typing_timer(note, load_config)
    )
