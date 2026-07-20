from pathlib import Path
from typing import Iterator, Optional

import cv2


class RealCamera:
    def __init__(self, camera_id: int = 0) -> None:
        self.camera_id = camera_id
        self._capture: Optional[cv2.VideoCapture] = None

    def open(self) -> None:
        self._capture = cv2.VideoCapture(self.camera_id)
        if not self._capture.isOpened():
            raise RuntimeError(f"failed to open camera {self.camera_id}")

    def read(self):
        if self._capture is None:
            raise RuntimeError("camera is not open")
        ok, frame = self._capture.read()
        if not ok:
            raise RuntimeError("failed to read camera frame")
        return frame

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None


class ImageFolderCamera:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._images: Optional[Iterator[Path]] = None

    def open(self) -> None:
        files = sorted(
            list(self.folder.glob("*.jpg"))
            + list(self.folder.glob("*.jpeg"))
            + list(self.folder.glob("*.png"))
        )
        self._images = iter(files)

    def read(self):
        if self._images is None:
            raise RuntimeError("image folder camera is not open")
        path = next(self._images)
        frame = cv2.imread(str(path))
        if frame is None:
            raise RuntimeError(f"failed to read image {path}")
        return frame

    def close(self) -> None:
        self._images = None
