"""The during-review entry point.

Rewriting the note under the card you are answering is the awkward moment in
this add-on. Anki's reviewer is holding a `Card` object that may not survive the
edit, so after applying we reload it by id: if it still exists the reviewer
shows it again from the question side, and if it does not, we move on.

Redisplaying is a display action, not an answer — the card's scheduling is
untouched either way.
"""

from __future__ import annotations

from typing import Any

from aqt.utils import tooltip

from ..core.config import Config
from .flow import run_on_note


def run_from_reviewer(mw: Any, config: Config) -> None:
    reviewer = mw.reviewer
    card = getattr(reviewer, "card", None)
    if card is None:
        tooltip("QB Smart Edit: no card is being shown.")
        return

    note = card.note()
    card_id = card.id

    run_on_note(
        mw,
        mw,
        note,
        config,
        card=card,
        on_applied=lambda: _after_apply(mw, config, card_id),
    )


def _after_apply(mw: Any, config: Config, card_id: int) -> None:
    if config.reviewer_after_apply == "advance":
        mw.reviewer.nextCard()
        return

    try:
        card = mw.col.get_card(card_id)
    except Exception:
        card = None

    if card is None:
        mw.reviewer.nextCard()
        return

    mw.reviewer.card = card
    mw.reviewer.state = "question"
    mw.reviewer._showQuestion()
