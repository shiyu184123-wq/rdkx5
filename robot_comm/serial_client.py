from typing import List, Optional

import serial

from robot_comm.protocol import ProtocolPacker, StatusFrame
from robot_comm.stream_parser import FrameStreamParser


class RobotSerialClient:
    """Small pyserial client suitable for the RDK X5 runtime."""

    def __init__(self, port: str, baudrate: int = 115200, device_id: int = 1, timeout: float = 0.1) -> None:
        self.port = port
        self.baudrate = baudrate
        self.device_id = device_id
        self.timeout = timeout
        self.packer = ProtocolPacker()
        self.parser = FrameStreamParser()
        self._serial: Optional[serial.Serial] = None

    @property
    def is_open(self) -> bool:
        return self._serial is not None and self._serial.is_open

    def open(self) -> None:
        self._serial = serial.Serial(port=self.port, baudrate=self.baudrate, timeout=self.timeout)

    def close(self) -> None:
        if self._serial is not None and self._serial.is_open:
            self._serial.close()
        self.parser.reset()

    def send(self, frame: bytes) -> None:
        if not self.is_open:
            raise RuntimeError("serial port is not open")
        self._serial.write(frame)
        self._serial.flush()

    def read_frames(self, max_bytes: int = 128) -> List[StatusFrame]:
        if not self.is_open:
            raise RuntimeError("serial port is not open")
        chunk = self._serial.read(max_bytes)
        if not chunk:
            return []
        return self.parser.feed(chunk)

    def send_xy_move(self, x: int, y: int) -> None:
        self.send(self.packer.pack_xy_move(self.device_id, x, y))

    def send_z_move(self, z: int) -> None:
        self.send(self.packer.pack_z_move(self.device_id, z))

    def send_home(self, axis_mask: int = ProtocolPacker.AXIS_ALL) -> None:
        self.send(self.packer.pack_home(self.device_id, axis_mask))

    def send_servo(self, angle: int, speed: int = 0, hold_ms: int = 0) -> None:
        self.send(self.packer.pack_servo(self.device_id, angle, speed, hold_ms))

    def send_status_query(self) -> None:
        self.send(self.packer.pack_status_query(self.device_id))
