import csv
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional, Tuple

import cv2

from config import LOG_DIR
from control.bin_manager import BinAssignment
from vision.detector import Detection


COLOR_SCORE_COLUMNS = ["red", "yellow", "blue", "green", "black", "light_blue"]


@dataclass(frozen=True)
class VisionRecord:
    image_name: str
    index: int
    raw_shape: str
    shape: str
    color: str
    category: str
    confidence: float
    bbox: Tuple[int, int, int, int]
    pixel_center: Tuple[float, float]
    robot_xy: Tuple[int, int]
    box: Optional[BinAssignment]
    result: str
    color_score: float
    color_scores: dict


class VisionReporter:
    """Write vision-only CSV reports and annotated images."""

    def __init__(self, log_dir: Path = LOG_DIR) -> None:
        log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_path = log_dir / f"vision_report_{timestamp}.csv"
        self.vis_dir = log_dir / f"vision_vis_{timestamp}"
        self.vis_dir.mkdir(parents=True, exist_ok=True)
        self._file = self.csv_path.open("w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        self._writer.writerow([
            "image_name",
            "index",
            "raw_shape",
            "shape",
            "color",
            "color_score",
            "category",
            "confidence",
            "bbox_x1",
            "bbox_y1",
            "bbox_x2",
            "bbox_y2",
            "pixel_u",
            "pixel_v",
            "robot_x",
            "robot_y",
            "box_id",
            "box_x",
            "box_y",
            "result",
            "color_scores_json",
            *[f"score_{name}" for name in COLOR_SCORE_COLUMNS],
        ])

    def write_records(self, records: Iterable[VisionRecord]) -> None:
        for item in records:
            box_id = item.box.box_id if item.box is not None else ""
            box_x = item.box.x if item.box is not None else ""
            box_y = item.box.y if item.box is not None else ""
            self._writer.writerow([
                item.image_name,
                item.index,
                item.raw_shape,
                item.shape,
                item.color,
                f"{item.color_score:.4f}",
                item.category,
                f"{item.confidence:.4f}",
                item.bbox[0],
                item.bbox[1],
                item.bbox[2],
                item.bbox[3],
                f"{item.pixel_center[0]:.2f}",
                f"{item.pixel_center[1]:.2f}",
                item.robot_xy[0],
                item.robot_xy[1],
                box_id,
                box_x,
                box_y,
                item.result,
                json.dumps(item.color_scores, ensure_ascii=False, sort_keys=True),
                *[f"{item.color_scores.get(name, 0.0):.4f}" for name in COLOR_SCORE_COLUMNS],
            ])
        self._file.flush()

    def save_visualization(self, image_path: Path, frame, records: Iterable[VisionRecord]) -> Path:
        canvas = frame.copy()
        for item in records:
            x1, y1, x2, y2 = item.bbox
            color = (0, 255, 0) if item.result == "ok" else (0, 0, 255)
            box_text = f"box{item.box.box_id}" if item.box is not None else item.result
            label = (
                f"{item.category} {box_text} conf={item.confidence:.2f} "
                f"color={item.color_score:.2f} xy=({item.robot_xy[0]},{item.robot_xy[1]})"
            )
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
            cx, cy = int(round(item.pixel_center[0])), int(round(item.pixel_center[1]))
            cv2.circle(canvas, (cx, cy), 4, color, -1)
            cv2.putText(
                canvas,
                label,
                (x1, max(18, y1 - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                color,
                2,
                cv2.LINE_AA,
            )

        output_path = self.vis_dir / f"{image_path.stem}_vision.jpg"
        cv2.imwrite(str(output_path), canvas)
        return output_path

    def close(self) -> None:
        self._file.close()


def build_vision_record(
    image_name: str,
    index: int,
    detection: Detection,
    robot_xy: Tuple[int, int],
    box: Optional[BinAssignment],
    result: str,
) -> VisionRecord:
    return VisionRecord(
        image_name=image_name,
        index=index,
        raw_shape=detection.raw_shape or detection.shape,
        shape=detection.shape,
        color=detection.color,
        category=detection.category,
        confidence=detection.confidence,
        bbox=detection.bbox,
        pixel_center=detection.pixel_center,
        robot_xy=robot_xy,
        box=box,
        result=result,
        color_score=detection.color_score,
        color_scores=detection.color_scores,
    )
