import time
from dataclasses import dataclass
from typing import List

from robot_comm import FrameStreamParser, ProtocolPacker, StatusFrame
from sim.fault_config import SimFaultConfig


@dataclass
class _QueuedFrame:
    due_time: float
    frame: bytes


class VirtualSTM32:
    """Simulate the STM32 side of the v2 serial protocol."""

    def __init__(
        self,
        device_id: int = 1,
        action_delay_s: float = 0.08,
        fault_config: SimFaultConfig | None = None,
    ) -> None:
        self.device_id = device_id
        self.action_delay_s = action_delay_s
        self.x = 0
        self.y = 0
        self.z = 0
        self.homed = False
        self.busy = False
        self._queue: List[_QueuedFrame] = []
        self._parser = FrameStreamParser()
        self.fault_config = fault_config or SimFaultConfig.from_file()

    def send(self, frame: bytes) -> None:
        cmd = self._parse_command(frame)
        seq = frame[4]
        command = frame[3]

        if self.fault_config.should_trigger(command):
            self._apply_fault(seq)
            return

        self.busy = True
        self._enqueue(self._make_status_frame(ProtocolPacker.CMD_ACK, seq, 0x02, 0x00), 0.0)

        if command == ProtocolPacker.CMD_XY_MOVE:
            self.x = int.from_bytes(frame[6:8], "little", signed=True)
            self.y = int.from_bytes(frame[8:10], "little", signed=True)
        elif command == ProtocolPacker.CMD_Z_MOVE:
            self.z = int.from_bytes(frame[6:8], "little", signed=True)
        elif command == ProtocolPacker.CMD_HOME:
            self.x = self.y = self.z = 0
            self.homed = True
        elif command == ProtocolPacker.CMD_SERVO_ANGLE:
            pass
        elif command == ProtocolPacker.CMD_STATUS_QUERY:
            self._enqueue(self._make_status_frame(ProtocolPacker.CMD_STATUS, seq, 0x01, 0x00), 0.0)
            return
        else:
            self._enqueue(self._make_status_frame(ProtocolPacker.CMD_NACK, seq, 0xE0, 0x02), 0.0)
            return

        self._enqueue(self._make_status_frame(ProtocolPacker.CMD_STATUS, seq, 0x05, 0x00), self.action_delay_s)

    def read_frames(self) -> List[StatusFrame]:
        now = time.monotonic()
        ready = [item for item in self._queue if item.due_time <= now]
        self._queue = [item for item in self._queue if item.due_time > now]

        frames: List[StatusFrame] = []
        for item in ready:
            for frame in self._parser.feed(item.frame):
                if frame.command == ProtocolPacker.CMD_STATUS and frame.state == 0x05:
                    self.busy = False
                frames.append(frame)
        return frames

    def _parse_command(self, frame: bytes) -> int:
        if len(frame) != ProtocolPacker.FRAME_SIZE:
            raise ValueError("command frame must be 16 bytes")
        if frame[0] != ProtocolPacker.HEADER_1 or frame[1] != ProtocolPacker.HEADER_2:
            raise ValueError("invalid command frame header")
        expected_crc = ProtocolPacker.crc16(frame[:14])
        actual_crc = int.from_bytes(frame[14:16], "little")
        if expected_crc != actual_crc:
            raise ValueError("invalid command frame crc")
        if frame[2] != self.device_id:
            raise ValueError("unexpected device id")
        return frame[3]

    def _make_status_frame(self, reply_cmd: int, seq: int, state: int, error: int) -> bytes:
        flags = 0
        if self.homed:
            flags |= ProtocolPacker.FLAG_HOMED
        if self.busy:
            flags |= ProtocolPacker.FLAG_BUSY

        body = bytearray(14)
        body[0] = ProtocolPacker.HEADER_1
        body[1] = ProtocolPacker.HEADER_2
        body[2] = self.device_id
        body[3] = reply_cmd
        body[4] = seq
        body[5] = state
        body[6] = error
        body[7] = flags
        body[8:10] = int(self.x).to_bytes(2, "little", signed=True)
        body[10:12] = int(self.y).to_bytes(2, "little", signed=True)
        body[12:14] = int(self.z).to_bytes(2, "little", signed=True)
        crc = ProtocolPacker.crc16(bytes(body))
        return bytes(body) + crc.to_bytes(2, "little")

    def _enqueue(self, frame: bytes, delay_s: float) -> None:
        self._queue.append(_QueuedFrame(time.monotonic() + delay_s, frame))

    def _apply_fault(self, seq: int) -> None:
        self.busy = False
        if self.fault_config.mode == "timeout":
            return

        if self.fault_config.mode == "error_status":
            self._enqueue(
                self._make_status_frame(ProtocolPacker.CMD_STATUS, seq, 0xE0, self.fault_config.error),
                self.action_delay_s,
            )
            return

        self._enqueue(
            self._make_status_frame(ProtocolPacker.CMD_NACK, seq, 0xE0, self.fault_config.error),
            0.0,
        )
