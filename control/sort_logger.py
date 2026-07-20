import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from config import LOG_DIR


@dataclass(frozen=True)
class SortRecord:
    index: int
    category: str
    color: str
    shape: str
    confidence: float
    pixel_center: Tuple[float, float]
    target_xy: Tuple[int, int]
    box_id: Optional[int]
    box_xy: Optional[Tuple[int, int]]
    result: str
    reason: str = ""


class SortLogger:
    """Write concise per-object sorting records for debugging and replay."""

    def __init__(self, log_dir: Path = LOG_DIR) -> None:
        log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = log_dir / f"sort_run_{timestamp}.csv"
        self._file = self.path.open("w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        self._writer.writerow([
            "index",
            "category",
            "color",
            "shape",
            "confidence",
            "pixel_u",
            "pixel_v",
            "target_x",
            "target_y",
            "box_id",
            "box_x",
            "box_y",
            "result",
            "reason",
        ])

    def record(self, item: SortRecord) -> None:
        self._writer.writerow([
            item.index,
            item.category,
            item.color,
            item.shape,
            f"{item.confidence:.4f}",
            f"{item.pixel_center[0]:.2f}",
            f"{item.pixel_center[1]:.2f}",
            item.target_xy[0],
            item.target_xy[1],
            item.box_id if item.box_id is not None else "",
            item.box_xy[0] if item.box_xy is not None else "",
            item.box_xy[1] if item.box_xy is not None else "",
            item.result,
            item.reason,
        ])
        self._file.flush()

    def close(self) -> None:
        self._file.close()
