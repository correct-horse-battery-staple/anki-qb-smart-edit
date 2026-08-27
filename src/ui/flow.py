"""From a keystroke to a written note: pick a transition, review it, apply it.

The order of the steps is the whole feature:

    read the note -> ask each transition whether it applies -> run the one you
    chose -> show the results -> write them as a single undoable operation

Nothing is written before the dialog is accepted, and everything written by one
acceptance is one undo step.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from anki.notes import Note
from aqt.utils import chooseList, tooltip

from .. import anki_io
from ..core.config import Config
from ..core.transitions import build_registry
from .review_dialog import ReviewDialog


def run_on_note(
    mw: Any,
    parent: Any,
    note: Note,
    config: Config,
    card: Any = None,
    on_applied: Callable[[], None] | None = None,
) -> None:
    """The whole flow for one note. Safe to call from editor or reviewer."""
    view = anki_io.to_view(note, config)
    registry = build_registry(config)

    verdicts = [(transition, transition.applies(view)) for transition in registry]
    applicable = [transition for transition, verdict in verdicts if verdict.ok]

    if not applicable:
        tooltip(_why_not(verdicts), parent=parent)
        return

    if len(applicable) == 1:
        chosen = applicable[0]
    else:
        index = chooseList(
            "Smart Edit — which change?",
            [transition.label for transition in applicable],
            parent=parent,
        )
        chosen = applicable[index]

    proposal = chosen.propose(view)
    if not proposal.outputs():
        tooltip(f"{chosen.label}: nothing to produce.", parent=parent)
        return

    # A transition can convert the note (T1 turns front/back into cloze), and a
    # misconfigured cloze_notetype should be a tooltip now rather than an error
    # part-way through writing.
    missing = _missing_notetype(mw, proposal.outputs())
    if missing:
        tooltip(
            f"Smart Edit: no notetype called “{missing}”. "
            "Set cloze_notetype in the add-on config.",
            parent=parent,
        )
        return

    # The dialog edits fragments through a scratch note, so it needs a notetype
    # to hold them: the one the results end up as, which is not the source
    # notetype when the transition converts.
    edit_notetype = note.note_type()
    first = proposal.outputs()[0]
    if first.convert_to:
        edit_notetype = anki_io.notetype_by_name(mw.col, first.convert_to) or edit_notetype

    def on_accept(outputs: list[Any]) -> None:
        anki_io.apply_outputs(
            parent=parent,
            outputs=outputs,
            transition_id=chosen.id,
            transition_label=chosen.label,
            notetype=note.note_type(),
            deck_id=anki_io.deck_id_for(note, card),
            config=config,
            on_success=lambda _changes: _applied(len(outputs), on_applied),
        )

    dialog = ReviewDialog(mw, parent, chosen, proposal, edit_notetype, on_accept)
    dialog.show()


def _missing_notetype(mw: Any, outputs: list[Any]) -> str | None:
    for output in outputs:
        if output.convert_to and anki_io.notetype_by_name(mw.col, output.convert_to) is None:
            return output.convert_to
    return None


def _applied(count: int, on_applied: Callable[[], None] | None) -> None:
    tooltip(f"Smart Edit: {count} note(s) written.")
    if on_applied is not None:
        on_applied()


def _why_not(verdicts: list[tuple[Any, Any]]) -> str:
    """The tooltip shown when nothing applies: every rule and why it declined.

    Worded so the verdict cannot be misread as a suggestion — listing a cloze
    rule under a front/back note otherwise looks like the add-on thinks the note
    might be one.
    """
    lines = [
        f"&nbsp;&nbsp;✗ {transition.label} — {verdict.reason}"
        for transition, verdict in verdicts
    ]
    return "<b>Smart Edit: no change applies to this note.</b><br>" + "<br>".join(lines)
