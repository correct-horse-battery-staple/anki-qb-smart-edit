"""One module per transition, plus the order they are offered in.

The order matters: T2 cleans a note's back, and a clean back is what T1 wants to
fold into a cloze, so T2 is offered first when both apply.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .t1_to_cloze import ToCloze
from .t2_split_back import SplitBack
from .t3_split_cloze import SplitCloze

if TYPE_CHECKING:  # pragma: no cover
    from ..config import Config
    from ..transition import Transition


def build_registry(config: Config) -> list[Transition]:
    """Every transition, in the order they are offered.

    T2 comes before T1 because it cleans a note's back, and a clean back is what
    T1 wants to fold into a cloze. That ordering is the whole of the spec's "T2
    is presented before T1" rule — no special case anywhere in the code.
    """
    return [
        SplitBack(
            split_long_blocks=config.t2_split_long_blocks,
            long_block_chars=config.t2_long_block_chars,
        ),
        ToCloze(
            cloze_notetype=config.cloze_notetype,
            cloze_roles=config.cloze_roles,
            extra_bold=config.t1_extra_bold,
            back_tail=config.t1_back_tail,
        ),
        SplitCloze(min_blocks=config.t3_min_blocks),
    ]


__all__ = ["build_registry", "SplitBack", "SplitCloze", "ToCloze"]
