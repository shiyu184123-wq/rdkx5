import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config import SIM_FAULT_PATH
from robot_comm import ProtocolPacker


COMMAND_NAMES = {
    "XY_MOVE": ProtocolPacker.CMD_XY_MOVE,
    "Z_MOVE": ProtocolPacker.CMD_Z_MOVE,
    "HOME": ProtocolPacker.CMD_HOME,
    "SERVO": ProtocolPacker.CMD_SERVO_ANGLE,
    "STATUS_QUERY": ProtocolPacker.CMD_STATUS_QUERY,
}

ERROR_CODES = {
    "ERR_NONE": 0x00,
    "ERR_CHECKSUM": 0x01,
    "ERR_UNKNOWN_CMD": 0x02,
    "ERR_NOT_HOMED": 0x03,
    "ERR_OUT_OF_RANGE": 0x04,
    "ERR_BUSY": 0x05,
    "ERR_X_TIMEOUT": 0x06,
    "ERR_Y_TIMEOUT": 0x07,
    "ERR_Z_TIMEOUT": 0x08,
    "ERR_HOMING_FAIL": 0x09,
}


@dataclass
class SimFaultConfig:
    enabled: bool
    command: Optional[int]
    mode: str
    error: int
    fail_once: bool
    triggered: bool = False

    @classmethod
    def from_file(cls, path: Path = SIM_FAULT_PATH) -> "SimFaultConfig":
        with path.open("r", encoding="utf-8") as file:
            raw = json.load(file)

        command_name = str(raw.get("command", "")).upper()
        error_name = str(raw.get("error", "ERR_NONE")).upper()
        return cls(
            enabled=bool(raw.get("enabled", False)),
            command=COMMAND_NAMES.get(command_name),
            mode=str(raw.get("mode", "nack")).lower(),
            error=ERROR_CODES.get(error_name, 0x00),
            fail_once=bool(raw.get("fail_once", True)),
        )

    def should_trigger(self, command: int) -> bool:
        if not self.enabled:
            return False
        if self.fail_once and self.triggered:
            return False
        if self.command is not None and self.command != command:
            return False
        self.triggered = True
        return True
