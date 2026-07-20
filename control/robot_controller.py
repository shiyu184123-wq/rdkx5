import json
import time
from pathlib import Path

from config import DEVICE_ID, RUNTIME_PARAMS_PATH
from robot_comm import ProtocolPacker


class RobotActionError(RuntimeError):
    def __init__(self, action: str, reason: str) -> None:
        super().__init__(f"{action}: {reason}")
        self.action = action
        self.reason = reason


class RobotController:
    """High-level robot action API used by the task state machine."""

    def __init__(self, backend, device_id: int = DEVICE_ID, params_path: Path = RUNTIME_PARAMS_PATH) -> None:
        self.backend = backend
        self.device_id = device_id
        self.packer = ProtocolPacker()
        self.params = self._load_params(params_path)

    def home(self) -> None:
        self._send_and_wait_done("HOME", self.packer.pack_home(self.device_id), self.params["motion_timeout_s"])

    def move_xy(self, x: int, y: int) -> None:
        self._send_and_wait_done("XY_MOVE", self.packer.pack_xy_move(self.device_id, x, y), self.params["motion_timeout_s"])

    def move_z(self, z: int) -> None:
        self._send_and_wait_done("Z_MOVE", self.packer.pack_z_move(self.device_id, z), self.params["motion_timeout_s"])

    def open_claw(self) -> None:
        frame = self.packer.pack_servo(self.device_id, self.params["claw_open_angle"])
        self._send_and_wait_done("SERVO_OPEN", frame, self.params["servo_timeout_s"])

    def close_claw(self) -> None:
        frame = self.packer.pack_servo(self.device_id, self.params["claw_close_angle"])
        self._send_and_wait_done("SERVO_CLOSE", frame, self.params["servo_timeout_s"])

    def pick_z(self) -> int:
        return int(self.params["pick_z"])

    def safe_z(self) -> int:
        return int(self.params["safe_z"])

    def close(self) -> None:
        close_fn = getattr(self.backend, "close", None)
        if callable(close_fn):
            close_fn()

    def _send_and_wait_done(self, action: str, frame: bytes, timeout_s: float) -> None:
        self.backend.send(frame)
        deadline = time.monotonic() + timeout_s
        saw_ack = False

        while time.monotonic() < deadline:
            for status in self.backend.read_frames():
                print(
                    f"STM32 {status.state_name} {status.error_name} "
                    f"X={status.x} Y={status.y} Z={status.z}"
                )
                if status.command == ProtocolPacker.CMD_NACK:
                    raise RobotActionError(action, f"nack:{status.error_name}")
                if status.command == ProtocolPacker.CMD_ACK:
                    saw_ack = True
                if status.command == ProtocolPacker.CMD_STATUS and status.state_name == "ERROR":
                    raise RobotActionError(action, f"error_status:{status.error_name}")
                if status.command == ProtocolPacker.CMD_STATUS and status.state_name == "DONE":
                    return
            time.sleep(0.02)

        reason = "timeout_done" if saw_ack else "timeout_ack"
        raise RobotActionError(action, reason)

    def _load_params(self, path: Path) -> dict:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
