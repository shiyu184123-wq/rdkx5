import json
from pathlib import Path
from typing import Dict, Optional

from config import DISPLAY_STATE_PATH


class DisplayState:
    """Persist runtime display data for the future RDK HDMI UI."""

    def __init__(self, path: Path = DISPLAY_STATE_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.current_index = 0
        self.current_item = ""
        self.current_box: Optional[int] = None
        self.sorted_total = 0
        self.skipped_total = 0
        self.box_counts: Dict[str, int] = {}
        self.last_result = "idle"
        self.last_reason = ""
        self.write()

    def update_success(self, index: int, category: str, box_id: int) -> None:
        self.current_index = index
        self.current_item = category
        self.current_box = box_id
        self.sorted_total += 1
        self.box_counts[str(box_id)] = self.box_counts.get(str(box_id), 0) + 1
        self.last_result = "success"
        self.last_reason = ""
        self.write()

    def update_skip(self, index: int, category: str, reason: str) -> None:
        self.current_index = index
        self.current_item = category
        self.current_box = None
        self.skipped_total += 1
        self.last_result = "skipped"
        self.last_reason = reason
        self.write()

    def update_error(self, index: int, category: str, reason: str) -> None:
        self.current_index = index
        self.current_item = category
        self.current_box = None
        self.last_result = "error"
        self.last_reason = reason
        self.write()

    def write(self) -> None:
        payload = {
            "current_index": self.current_index,
            "current_item": self.current_item,
            "current_box": self.current_box,
            "sorted_total": self.sorted_total,
            "skipped_total": self.skipped_total,
            "box_counts": self.box_counts,
            "last_result": self.last_result,
            "last_reason": self.last_reason,
        }
        with self.path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
