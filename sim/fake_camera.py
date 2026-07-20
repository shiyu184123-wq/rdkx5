from pathlib import Path

from vision.camera import ImageFolderCamera


class FakeCamera(ImageFolderCamera):
    def __init__(self, folder: Path) -> None:
        super().__init__(folder)
