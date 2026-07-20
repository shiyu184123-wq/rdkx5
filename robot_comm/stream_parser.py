from typing import List

from robot_comm.protocol import ProtocolPacker, StatusFrame


class FrameStreamParser:
    """Extract valid status frames from a noisy serial byte stream."""

    def __init__(self) -> None:
        self._buffer = bytearray()

    def reset(self) -> None:
        self._buffer.clear()

    def feed(self, chunk: bytes) -> List[StatusFrame]:
        self._buffer.extend(chunk)
        frames: List[StatusFrame] = []

        while True:
            header = bytes([ProtocolPacker.HEADER_1, ProtocolPacker.HEADER_2])
            header_index = self._buffer.find(header)
            if header_index < 0:
                if self._buffer[-1:] == bytes([ProtocolPacker.HEADER_1]):
                    self._buffer[:] = self._buffer[-1:]
                else:
                    self._buffer.clear()
                return frames

            if header_index > 0:
                del self._buffer[:header_index]

            if len(self._buffer) < ProtocolPacker.FRAME_SIZE:
                return frames

            candidate = bytes(self._buffer[:ProtocolPacker.FRAME_SIZE])
            try:
                frame = ProtocolPacker.parse_status_frame(candidate)
            except ValueError:
                del self._buffer[0]
                continue

            del self._buffer[:ProtocolPacker.FRAME_SIZE]
            frames.append(frame)
