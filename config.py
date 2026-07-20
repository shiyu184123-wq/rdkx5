from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
LOG_DIR = PROJECT_ROOT / "logs"
SAMPLE_FRAMES_DIR = PROJECT_ROOT / "sim" / "sample_frames"

DEVICE_ID = 1
BAUDRATE = 115200
SERIAL_PORT = "COM3"
RDK_SERIAL_PORT = "/dev/ttyUSB0"

HOMOGRAPHY_PATH = DATA_DIR / "homography_matrix.npy"
BIN_POSITIONS_PATH = DATA_DIR / "bin_positions.json"
COLOR_THRESHOLDS_PATH = DATA_DIR / "color_thresholds.json"
RUNTIME_PARAMS_PATH = DATA_DIR / "runtime_params.json"
CONTEST_POLICY_PATH = DATA_DIR / "contest_policy.json"
SIM_FAULT_PATH = DATA_DIR / "sim_fault.json"
DISPLAY_STATE_PATH = LOG_DIR / "display_state.json"

DEFAULT_RUNTIME_PARAMS = {
    "safe_z": 0,
    "pick_z": 45,
    "claw_open_angle": 30,
    "claw_close_angle": 150,
    "motion_timeout_s": 3.0,
    "servo_timeout_s": 1.0,
}
