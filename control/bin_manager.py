import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from config import BIN_POSITIONS_PATH


@dataclass(frozen=True)
class BinAssignment:
    box_id: int
    x: int
    y: int


class BinManager:
    """Assign same color+shape objects to the same storage box."""

    def __init__(self, positions_path: Path = BIN_POSITIONS_PATH) -> None:
        self.positions = self._load_positions(positions_path)
        self.category_to_box: Dict[str, int] = {}

    def assign(self, category: str) -> BinAssignment:
        if category not in self.category_to_box:
            next_id = len(self.category_to_box) + 1
            if next_id > len(self.positions):
                raise RuntimeError("not enough storage boxes for detected categories")
            self.category_to_box[category] = next_id

        box_id = self.category_to_box[category]
        pos = self.positions[str(box_id)]
        return BinAssignment(box_id=box_id, x=int(pos["x"]), y=int(pos["y"]))

    def _load_positions(self, path: Path) -> Dict[str, Dict[str, int]]:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
