from dataclasses import dataclass


@dataclass(frozen=True)
class StatusFrame:
    device_id: int
    command: int
    sequence: int
    state: int
    error: int
    flags: int
    x: int
    y: int
    z: int

    @property
    def state_name(self) -> str:
        return ProtocolPacker.STATE_NAMES.get(self.state, f"UNKNOWN_STATE_0x{self.state:02X}")

    @property
    def error_name(self) -> str:
        return ProtocolPacker.ERROR_NAMES.get(self.error, f"UNKNOWN_ERROR_0x{self.error:02X}")

    @property
    def is_homed(self) -> bool:
        return bool(self.flags & ProtocolPacker.FLAG_HOMED)

    @property
    def is_busy(self) -> bool:
        return bool(self.flags & ProtocolPacker.FLAG_BUSY)

    @property
    def is_estop(self) -> bool:
        return bool(self.flags & ProtocolPacker.FLAG_ESTOP)


class ProtocolPacker:
    """Pack commands and parse status replies for the v2 fixed serial protocol."""

    HEADER_1 = 0x55
    HEADER_2 = 0xAA
    FRAME_SIZE = 16

    CMD_XY_MOVE = 0x01
    CMD_Z_MOVE = 0x02
    CMD_HOME = 0x03
    CMD_SERVO_ANGLE = 0x04
    CMD_STATUS_QUERY = 0x05

    CMD_ACK = 0x80
    CMD_STATUS = 0x81
    CMD_NACK = 0x7F

    AXIS_X = 0x01
    AXIS_Y = 0x02
    AXIS_Z = 0x04
    AXIS_ALL = AXIS_X | AXIS_Y | AXIS_Z

    FLAG_HOMED = 0x01
    FLAG_BUSY = 0x02
    FLAG_ESTOP = 0x04

    STATE_NAMES = {
        0x00: "BOOT",
        0x01: "IDLE",
        0x02: "MOVING",
        0x03: "HOMING",
        0x04: "GRAB",
        0x05: "DONE",
        0xE0: "ERROR",
        0xE1: "ESTOP",
    }

    ERROR_NAMES = {
        0x00: "ERR_NONE",
        0x01: "ERR_CHECKSUM",
        0x02: "ERR_UNKNOWN_CMD",
        0x03: "ERR_NOT_HOMED",
        0x04: "ERR_OUT_OF_RANGE",
        0x05: "ERR_BUSY",
        0x06: "ERR_X_TIMEOUT",
        0x07: "ERR_Y_TIMEOUT",
        0x08: "ERR_Z_TIMEOUT",
        0x09: "ERR_HOMING_FAIL",
    }

    def __init__(self) -> None:
        self._sequence = 0

    def pack_xy_move(self, device_id: int, x: int, y: int) -> bytes:
        payload = self._pack_i16(x) + self._pack_i16(y) + bytes(4)
        return self._pack_frame(device_id, self.CMD_XY_MOVE, flags=0x00, data=payload)

    def pack_z_move(self, device_id: int, z: int) -> bytes:
        payload = self._pack_i16(z) + bytes(6)
        return self._pack_frame(device_id, self.CMD_Z_MOVE, flags=0x00, data=payload)

    def pack_home(self, device_id: int, axis_mask: int = AXIS_ALL) -> bytes:
        return self._pack_frame(device_id, self.CMD_HOME, flags=axis_mask, data=bytes(8))

    def pack_servo(self, device_id: int, angle: int, speed: int = 0, hold_ms: int = 0) -> bytes:
        angle = self._clamp_u8(angle)
        speed = self._clamp_u8(speed)
        hold_ms = self._clamp_u16(hold_ms)
        payload = bytes([angle, speed]) + hold_ms.to_bytes(2, "little") + bytes(4)
        return self._pack_frame(device_id, self.CMD_SERVO_ANGLE, flags=0x00, data=payload)

    def pack_status_query(self, device_id: int) -> bytes:
        return self._pack_frame(device_id, self.CMD_STATUS_QUERY, flags=0x00, data=bytes(8))

    def _pack_frame(self, device_id: int, command: int, flags: int, data: bytes) -> bytes:
        self._check_u8("device_id", device_id)
        self._check_u8("command", command)
        self._check_u8("flags", flags)
        if len(data) != 8:
            raise ValueError("data must be exactly 8 bytes")

        self._sequence = (self._sequence + 1) & 0xFF
        body = bytes([
            self.HEADER_1,
            self.HEADER_2,
            device_id,
            command,
            self._sequence,
            flags,
        ]) + data
        crc = self.crc16(body)
        return body + crc.to_bytes(2, "little")

    @staticmethod
    def parse_status_frame(frame: bytes) -> StatusFrame:
        if len(frame) != ProtocolPacker.FRAME_SIZE:
            raise ValueError("status frame must be 16 bytes")
        if frame[0] != ProtocolPacker.HEADER_1 or frame[1] != ProtocolPacker.HEADER_2:
            raise ValueError("invalid frame header")
        expected_crc = ProtocolPacker.crc16(frame[:14])
        actual_crc = int.from_bytes(frame[14:16], "little")
        if expected_crc != actual_crc:
            raise ValueError("invalid frame crc")
        if frame[3] not in (ProtocolPacker.CMD_ACK, ProtocolPacker.CMD_STATUS, ProtocolPacker.CMD_NACK):
            raise ValueError("frame is not a status/ack reply")

        return StatusFrame(
            device_id=frame[2],
            command=frame[3],
            sequence=frame[4],
            state=frame[5],
            error=frame[6],
            flags=frame[7],
            x=ProtocolPacker._unpack_i16(frame[8:10]),
            y=ProtocolPacker._unpack_i16(frame[10:12]),
            z=ProtocolPacker._unpack_i16(frame[12:14]),
        )

    @staticmethod
    def crc16(data: bytes) -> int:
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        return crc & 0xFFFF

    @staticmethod
    def _pack_i16(value: int) -> bytes:
        if not -32768 <= value <= 32767:
            raise ValueError("coordinate must be in range -32768..32767")
        return int(value).to_bytes(2, "little", signed=True)

    @staticmethod
    def _unpack_i16(data: bytes) -> int:
        return int.from_bytes(data, "little", signed=True)

    @staticmethod
    def _check_u8(name: str, value: int) -> None:
        if not 0 <= value <= 255:
            raise ValueError(f"{name} must be in range 0..255")

    @staticmethod
    def _clamp_u8(value: int) -> int:
        if value < 0:
            value = 0
        if value > 255:
            value = 255
        return value

    @staticmethod
    def _clamp_u16(value: int) -> int:
        if value < 0:
            value = 0
        if value > 65535:
            value = 65535
        return value
