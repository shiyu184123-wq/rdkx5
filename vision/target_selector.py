from typing import Iterable, List, Optional

from vision.detector import Detection


class TargetSelector:
    """Select the next object to sort from current detections."""

    def select(self, detections: Iterable[Detection]) -> Optional[Detection]:
        candidates = list(detections)
        if not candidates:
            return None
        return max(candidates, key=lambda item: item.confidence)

    def select_all(self, detections: Iterable[Detection]) -> List[Detection]:
        return sorted(detections, key=lambda item: item.confidence, reverse=True)
