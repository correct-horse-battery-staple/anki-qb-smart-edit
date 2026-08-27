"""One module per transition, plus the order they are offered in.

The order matters: T2 cleans a note's back, and a clean back is what T1 wants to
fold into a cloze, so T2 is offered first when both apply.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .t3_split_cloze import SplitCloze

if TYPE_CHECKING:  # pragma: no cover
    from ..config import Config
    from ..transition import Transition


def build_registry(config: Config) -> list[Transition]:
    """Every transition, in the order they are offered."""
    return [SplitCloze(min_blocks=config.t3_min_blocks)]


__all__ = ["build_registry", "SplitCloze"]
