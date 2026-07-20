from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class Detection:
    shape: str
    color: str
    confidence: float
    bbox: Tuple[int, int, int, int]
    raw_shape: Optional[str] = None
    color_score: float = 0.0
    color_scores: Dict[str, float] = field(default_factory=dict)

    @property
    def pixel_center(self) -> Tuple[float, float]:
        x1, y1, x2, y2 = self.bbox
        return (x1 + x2) / 2.0, (y1 + y2) / 2.0

    @property
    def category(self) -> str:
        return f"{self.color}_{self.shape}"


class FakeDetector:
    """Detector stub for running the task pipeline before YOLO is integrated."""

    def detect(self, frame: Optional[object] = None) -> List[Detection]:
        return [
            Detection("cube", "red", 0.95, (70, 80, 112, 122), color_score=1.0),
            Detection("cylinder", "blue", 0.92, (180, 105, 222, 147), color_score=1.0),
            Detection("cone", "yellow", 0.88, (122, 185, 164, 227), color_score=1.0),
            Detection("cube", "red", 0.86, (230, 72, 272, 114), color_score=1.0),
            Detection("cylinder", "blue", 0.84, (64, 190, 106, 232), color_score=1.0),
            Detection("cube", "green", 0.81, (238, 178, 280, 220), color_score=1.0),
        ]
