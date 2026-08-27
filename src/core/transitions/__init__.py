"""One module per transition, plus the order they are offered in.

The order matters: T2 cleans a note's back, and a clean back is what T1 wants to
fold into a cloze, so T2 is offered first when both apply.
"""

from .t3_split_cloze import SplitCloze

REGISTRY = [SplitCloze()]

__all__ = ["REGISTRY", "SplitCloze"]
