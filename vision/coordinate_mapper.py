from pathlib import Path
from typing import Tuple

import numpy as np

from config import HOMOGRAPHY_PATH


class CoordinateMapper:
    """Map image pixel coordinates to robot XY coordinates."""

    def __init__(self, homography_path: Path = HOMOGRAPHY_PATH) -> None:
        self.homography_path = homography_path
        self.matrix = self._load_matrix()

    def map_point(self, u: float, v: float) -> Tuple[int, int]:
        point = np.array([u, v, 1.0], dtype=float)
        mapped = self.matrix @ point
        if abs(mapped[2]) < 1e-9:
            raise ValueError("invalid homography result")
        x = mapped[0] / mapped[2]
        y = mapped[1] / mapped[2]
        return int(round(x)), int(round(y))

    def _load_matrix(self) -> np.ndarray:
        if self.homography_path.exists():
            return np.load(self.homography_path)
        return np.array(
            [
                [1.0, 0.0, 0.0],
                [0.0, 1.0, 0.0],
                [0.0, 0.0, 1.0],
            ],
            dtype=float,
        )
