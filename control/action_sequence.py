from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class Action:
    name: str
    args: tuple


class ActionSequence:
    """Reserved for scripted pick/place flows after the first scaffold is stable."""

    def __init__(self) -> None:
        self.actions: List[Action] = []

    def add(self, name: str, *args) -> None:
        self.actions.append(Action(name=name, args=args))
