import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import cv2
import numpy as np

from config import COLOR_THRESHOLDS_PATH


@dataclass(frozen=True)
class ColorClassification:
    color: str
    score: float
    scores: Dict[str, float]


class HSVColorClassifier:
    """Classify object color from a BGR ROI using configurable HSV thresholds."""

    def __init__(
        self,
        thresholds: Dict[str, List[List[int]]] | None = None,
        thresholds_path: Path = COLOR_THRESHOLDS_PATH,
        min_ratio: float = 0.03,
        center_crop_ratio: float = 0.6,
    ) -> None:
        self.thresholds = thresholds or self._load_thresholds(thresholds_path)
        self.min_ratio = min_ratio
        if not 0.1 <= center_crop_ratio <= 1.0:
            raise ValueError("center_crop_ratio must be in range 0.1..1.0")
        self.center_crop_ratio = center_crop_ratio

    def classify(self, image_roi: object) -> str:
        return self.classify_with_scores(image_roi).color

    def classify_with_scores(self, image_roi: object) -> ColorClassification:
        if image_roi is None or image_roi.size == 0:
            return ColorClassification("unknown", 0.0, {})

        image_roi = self._center_crop(image_roi)
        hsv = cv2.cvtColor(image_roi, cv2.COLOR_BGR2HSV)
        total_pixels = hsv.shape[0] * hsv.shape[1]
        if total_pixels <= 0:
            return ColorClassification("unknown", 0.0, {})

        scores = {}
        for color_name, ranges in self.thresholds.items():
            mask = np.zeros(hsv.shape[:2], dtype=np.uint8)
            for hsv_range in ranges:
                lower = np.array(hsv_range[:3], dtype=np.uint8)
                upper = np.array(hsv_range[3:], dtype=np.uint8)
                mask = cv2.bitwise_or(mask, cv2.inRange(hsv, lower, upper))
            scores[color_name] = cv2.countNonZero(mask) / total_pixels

        best_color, best_ratio = max(scores.items(), key=lambda item: item[1])
        if best_ratio < self.min_ratio:
            return ColorClassification("unknown", best_ratio, scores)
        return ColorClassification(best_color, best_ratio, scores)

    def _center_crop(self, image_roi: object):
        height, width = image_roi.shape[:2]
        if height <= 2 or width <= 2 or self.center_crop_ratio >= 1.0:
            return image_roi

        crop_w = max(1, int(round(width * self.center_crop_ratio)))
        crop_h = max(1, int(round(height * self.center_crop_ratio)))
        x1 = max(0, (width - crop_w) // 2)
        y1 = max(0, (height - crop_h) // 2)
        x2 = min(width, x1 + crop_w)
        y2 = min(height, y1 + crop_h)
        return image_roi[y1:y2, x1:x2]

    def _load_thresholds(self, path: Path) -> Dict[str, List[List[int]]]:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
