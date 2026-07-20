import json
from dataclasses import dataclass
from pathlib import Path

from config import CONTEST_POLICY_PATH
from vision.detector import Detection


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str


class ContestPolicy:
    """Runtime safety and contest strategy rules before executing a pick."""

    def __init__(self, path: Path = CONTEST_POLICY_PATH) -> None:
        self.path = path
        self.config = self._load(path)

    @property
    def max_items(self) -> int:
        return int(self.config.get("max_items", 12))

    @property
    def max_boxes(self) -> int:
        return int(self.config.get("max_boxes", 6))

    @property
    def stop_when_no_box(self) -> bool:
        return bool(self.config.get("stop_when_no_box", False))

    @property
    def stop_on_hardware_error(self) -> bool:
        return bool(self.config.get("stop_on_hardware_error", True))

    def evaluate_detection(self, detection: Detection) -> PolicyDecision:
        if self.config.get("skip_unknown_color", True) and detection.color == "unknown":
            return PolicyDecision(False, "color_unknown")

        min_color_score = float(self.config.get("min_color_score", 0.3))
        if self.config.get("skip_low_color_score", True) and detection.color_score < min_color_score:
            return PolicyDecision(False, "low_color_score")

        return PolicyDecision(True, "ok")

    def _load(self, path: Path) -> dict:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
