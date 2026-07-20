import argparse
from pathlib import Path

import cv2

from config import BAUDRATE, DEVICE_ID, SERIAL_PORT
from control.bin_manager import BinManager
from control.contest_policy import ContestPolicy
from control.robot_controller import RobotController
from control.task_state_machine import TaskStateMachine
from sim.fault_config import ERROR_CODES, COMMAND_NAMES, SimFaultConfig
from sim.virtual_stm32 import VirtualSTM32
from robot_comm.serial_client import RobotSerialClient
from vision.coordinate_mapper import CoordinateMapper
from vision.detector import FakeDetector
from vision.target_selector import TargetSelector
from vision.vision_report import VisionReporter, build_vision_record
from vision.yolo_detector import YoloShapeDetector


def build_backend(args, fault_config: SimFaultConfig | None = None):
    if args.backend == "serial":
        backend = RobotSerialClient(
            port=args.serial_port,
            baudrate=args.baudrate,
            device_id=DEVICE_ID,
            timeout=args.serial_timeout,
        )
        backend.open()
        print(f"BACKEND serial port={args.serial_port} baudrate={args.baudrate}")
        return backend

    print("BACKEND virtual")
    return VirtualSTM32(device_id=DEVICE_ID, fault_config=fault_config)


def build_runtime(detector, args=None, fault_config: SimFaultConfig | None = None) -> TaskStateMachine:
    backend = build_backend(args, fault_config=fault_config) if args is not None else VirtualSTM32(
        device_id=DEVICE_ID,
        fault_config=fault_config,
    )
    controller = RobotController(backend=backend, device_id=DEVICE_ID)
    mapper = CoordinateMapper()
    selector = TargetSelector()
    bin_manager = BinManager()
    return TaskStateMachine(
        detector=detector,
        mapper=mapper,
        selector=selector,
        bin_manager=bin_manager,
        controller=controller,
    )


def build_sim_runtime(args=None) -> TaskStateMachine:
    fault_config = build_fault_config_from_args(args) if args is not None else None
    return build_runtime(FakeDetector(), args=args, fault_config=fault_config)


def build_yolo_runtime(args) -> TaskStateMachine:
    return build_runtime(
        build_yolo_detector(args),
        args=args,
        fault_config=build_fault_config_from_args(args),
    )


def build_fault_config_from_args(args) -> SimFaultConfig:
    config = SimFaultConfig.from_file()
    if not getattr(args, "fault_enabled", False):
        return config

    command = COMMAND_NAMES.get(args.fault_command.upper())
    error = ERROR_CODES.get(args.fault_error.upper())
    if command is None:
        raise ValueError(f"unknown fault command: {args.fault_command}")
    if error is None:
        raise ValueError(f"unknown fault error: {args.fault_error}")

    return SimFaultConfig(
        enabled=True,
        command=command,
        mode=args.fault_mode,
        error=error,
        fail_once=not args.fault_repeat,
    )


def build_yolo_detector(args, save_visualization: bool | None = None) -> YoloShapeDetector:
    if save_visualization is None:
        save_visualization = not args.no_vis
    return YoloShapeDetector(
        model_path=args.model,
        conf_threshold=args.conf,
        iou_threshold=args.iou,
        duplicate_iou_threshold=args.dedupe_iou,
        color_center_crop_ratio=args.color_center_ratio,
        save_visualization=save_visualization,
    )


def iter_images(path: Path):
    if path.is_file():
        yield path
        return

    patterns = ("*.jpg", "*.jpeg", "*.png", "*.bmp")
    files = []
    for pattern in patterns:
        files.extend(path.glob(pattern))
    for image_path in sorted(files):
        yield image_path


def run_image_mode(args) -> None:
    if not args.model:
        raise ValueError("--model is required for image/folder mode")
    source = args.image_folder if args.mode == "folder" else args.image
    if not source:
        raise ValueError("--image is required for image mode, --image-folder is required for folder mode")

    image_path = Path(source)
    for item in iter_images(image_path):
        frame = cv2.imread(str(item))
        if frame is None:
            print(f"SKIP unreadable_image={item}")
            continue
        print(f"IMAGE {item}")
        runtime = build_yolo_runtime(args)
        runtime.run_once(frame)


def run_vision_only_mode(args) -> None:
    if not args.model:
        raise ValueError("--model is required for vision-image/vision-folder mode")
    source = args.image_folder if args.mode == "vision-folder" else args.image
    if not source:
        raise ValueError("--image is required for vision-image mode, --image-folder is required for vision-folder mode")

    detector = build_yolo_detector(args, save_visualization=False)
    mapper = CoordinateMapper()
    selector = TargetSelector()
    bin_manager = BinManager()
    contest_policy = ContestPolicy()
    reporter = VisionReporter()

    try:
        for image_path in iter_images(Path(source)):
            frame = cv2.imread(str(image_path))
            if frame is None:
                print(f"SKIP unreadable_image={image_path}")
                continue

            detections = selector.select_all(detector.detect(frame))
            records = []
            for index, detection in enumerate(detections, start=1):
                u, v = detection.pixel_center
                robot_xy = mapper.map_point(u, v)
                decision = contest_policy.evaluate_detection(detection)
                if not decision.allowed:
                    box = None
                    result = decision.reason
                else:
                    try:
                        box = bin_manager.assign(detection.category)
                        result = "ok"
                    except RuntimeError:
                        box = None
                        result = "no_box"
                records.append(
                    build_vision_record(
                        image_name=image_path.name,
                        index=index,
                        detection=detection,
                        robot_xy=robot_xy,
                        box=box,
                        result=result,
                    )
                )

            reporter.write_records(records)
            vis_path = reporter.save_visualization(image_path, frame, records)
            print(f"VISION image={image_path.name} detections={len(records)} vis={vis_path}")

        print(f"VISION_REPORT saved_to={reporter.csv_path}")
        print(f"VISION_VIS_DIR saved_to={reporter.vis_dir}")
    finally:
        reporter.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="RDK X5 runtime simulator")
    parser.add_argument(
        "--mode",
        choices=["sim", "image", "folder", "vision-image", "vision-folder"],
        default="sim",
    )
    parser.add_argument("--serial-port", default=SERIAL_PORT)
    parser.add_argument("--baudrate", type=int, default=BAUDRATE)
    parser.add_argument("--serial-timeout", type=float, default=0.1)
    parser.add_argument("--backend", choices=["virtual", "serial"], default="virtual")
    parser.add_argument("--model", default="")
    parser.add_argument("--image", default="")
    parser.add_argument("--image-folder", default="")
    parser.add_argument("--conf", type=float, default=0.5)
    parser.add_argument("--iou", type=float, default=0.45)
    parser.add_argument("--dedupe-iou", type=float, default=0.5)
    parser.add_argument("--color-center-ratio", type=float, default=0.6)
    parser.add_argument("--no-vis", action="store_true")
    parser.add_argument("--fault-enabled", action="store_true")
    parser.add_argument("--fault-command", default="Z_MOVE")
    parser.add_argument("--fault-mode", choices=["nack", "timeout", "error_status"], default="nack")
    parser.add_argument("--fault-error", default="ERR_Z_TIMEOUT")
    parser.add_argument("--fault-repeat", action="store_true")
    args = parser.parse_args()

    if args.mode == "sim":
        runtime = build_sim_runtime(args)
        runtime.run_once()
    elif args.mode in ("image", "folder"):
        run_image_mode(args)
    elif args.mode in ("vision-image", "vision-folder"):
        run_vision_only_mode(args)


if __name__ == "__main__":
    main()
