from pathlib import Path
from typing import Dict, List

import cv2

from config import LOG_DIR
from vision.color_classifier import HSVColorClassifier
from vision.detector import Detection


class YoloShapeDetector:
    """Detect object shape with YOLO, then classify color from each ROI with HSV."""

    SHAPE_ALIASES: Dict[str, str] = {
        "cube": "cube",
        "box": "cube",
        "square": "cube",
        "cylinder": "cylinder",
        "circle": "cylinder",
        "cone": "cone",
        "tetrahedron": "tetrahedron",
        "pyramid": "tetrahedron",
        "cuboid": "cuboid",
        "rectangle": "cuboid",
        "rectangular_prism": "cuboid",
    }

    def __init__(
        self,
        model_path: str,
        color_classifier: HSVColorClassifier | None = None,
        conf_threshold: float = 0.5,
        iou_threshold: float = 0.45,
        duplicate_iou_threshold: float = 0.5,
        color_center_crop_ratio: float = 0.6,
        save_visualization: bool = True,
        visual_output_dir: Path = LOG_DIR,
    ) -> None:
        try:
            from ultralytics import YOLO
        except ImportError as exc:
            raise RuntimeError("ultralytics is required for YoloShapeDetector") from exc

        self.model = YOLO(model_path)
        self.color_classifier = color_classifier or HSVColorClassifier(center_crop_ratio=color_center_crop_ratio)
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.duplicate_iou_threshold = duplicate_iou_threshold
        self.save_visualization = save_visualization
        self.visual_output_dir = visual_output_dir
        self._visual_index = 0

    def detect(self, frame) -> List[Detection]:
        if frame is None:
            raise ValueError("YoloShapeDetector requires a real image frame")

        result = self.model.predict(
            frame,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            verbose=False,
        )[0]

        detections: List[Detection] = []
        names = result.names
        height, width = frame.shape[:2]

        for box in result.boxes:
            x1, y1, x2, y2 = [int(round(value)) for value in box.xyxy[0].tolist()]
            x1 = max(0, min(x1, width - 1))
            y1 = max(0, min(y1, height - 1))
            x2 = max(0, min(x2, width))
            y2 = max(0, min(y2, height))
            if x2 <= x1 or y2 <= y1:
                continue

            class_id = int(box.cls[0])
            raw_name = str(names.get(class_id, class_id))
            shape = self._normalize_shape(raw_name)
            roi = frame[y1:y2, x1:x2]
            color_result = self.color_classifier.classify_with_scores(roi)
            confidence = float(box.conf[0])

            detections.append(
                Detection(
                    shape=shape,
                    color=color_result.color,
                    confidence=confidence,
                    bbox=(x1, y1, x2, y2),
                    raw_shape=raw_name,
                    color_score=color_result.score,
                    color_scores=color_result.scores,
                )
            )

        detections = self._dedupe_detections(detections)

        if self.save_visualization:
            self._save_visualization(frame, detections)

        return detections

    def _normalize_shape(self, raw_name: str) -> str:
        name = raw_name.strip().lower().replace(" ", "_").replace("-", "_")
        if "_" in name:
            parts = name.split("_")
            for part in reversed(parts):
                if part in self.SHAPE_ALIASES:
                    return self.SHAPE_ALIASES[part]
        return self.SHAPE_ALIASES.get(name, name)

    def _dedupe_detections(self, detections: List[Detection]) -> List[Detection]:
        if self.duplicate_iou_threshold <= 0:
            return detections

        kept: List[Detection] = []
        for det in sorted(detections, key=lambda item: item.confidence, reverse=True):
            if all(self._bbox_iou(det.bbox, other.bbox) < self.duplicate_iou_threshold for other in kept):
                kept.append(det)
        return kept

    def _bbox_iou(self, a, b) -> float:
        ax1, ay1, ax2, ay2 = a
        bx1, by1, bx2, by2 = b
        inter_x1 = max(ax1, bx1)
        inter_y1 = max(ay1, by1)
        inter_x2 = min(ax2, bx2)
        inter_y2 = min(ay2, by2)
        inter_w = max(0, inter_x2 - inter_x1)
        inter_h = max(0, inter_y2 - inter_y1)
        inter_area = inter_w * inter_h
        if inter_area <= 0:
            return 0.0

        area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
        area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
        union = area_a + area_b - inter_area
        if union <= 0:
            return 0.0
        return inter_area / union

    def _save_visualization(self, frame, detections: List[Detection]) -> None:
        self.visual_output_dir.mkdir(parents=True, exist_ok=True)
        canvas = frame.copy()
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            label = f"{det.category} {det.confidence:.2f} color={det.color_score:.2f}"
            cv2.rectangle(canvas, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(
                canvas,
                label,
                (x1, max(18, y1 - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 255, 0),
                2,
                cv2.LINE_AA,
            )

        self._visual_index += 1
        output_path = self.visual_output_dir / f"yolo_vis_{self._visual_index:03d}.jpg"
        cv2.imwrite(str(output_path), canvas)
