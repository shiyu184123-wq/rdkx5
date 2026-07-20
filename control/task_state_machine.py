from control.bin_manager import BinManager
from control.contest_policy import ContestPolicy
from control.display_state import DisplayState
from control.robot_controller import RobotActionError, RobotController
from control.sort_logger import SortLogger, SortRecord
from vision.coordinate_mapper import CoordinateMapper
from vision.detector import FakeDetector
from vision.target_selector import TargetSelector


class TaskStateMachine:
    """Sorting task flow for the first runtime scaffold."""

    def __init__(
        self,
        detector: FakeDetector,
        mapper: CoordinateMapper,
        selector: TargetSelector,
        bin_manager: BinManager,
        controller: RobotController,
        sort_logger: SortLogger | None = None,
        contest_policy: ContestPolicy | None = None,
        display_state: DisplayState | None = None,
    ) -> None:
        self.detector = detector
        self.mapper = mapper
        self.selector = selector
        self.bin_manager = bin_manager
        self.controller = controller
        self.sort_logger = sort_logger or SortLogger()
        self.contest_policy = contest_policy or ContestPolicy()
        self.display_state = display_state or DisplayState()
        self.sorted_count = 0
        self.skipped_count = 0

    def run_once(self, frame=None) -> None:
        try:
            print("STATE INIT")
            try:
                self.controller.home()
                self.controller.open_claw()
            except RobotActionError as exc:
                reason = f"hardware_error:{exc.action}:{exc.reason}"
                self.display_state.update_error(0, "INIT", reason)
                print(f"STATE INIT_ERROR reason={reason}")
                return

            print("STATE SCAN")
            detections = self.detector.detect(frame)
            targets = self.selector.select_all(detections)
            if not targets:
                print("No target found")
                return

            for index, target in enumerate(targets, start=1):
                if self.sorted_count >= self.contest_policy.max_items:
                    print(f"STATE MAX_ITEMS_REACHED max_items={self.contest_policy.max_items}")
                    break
                should_continue = self._sort_one(index, target)
                if not should_continue:
                    print("STATE STOPPED_BY_POLICY")
                    break

            print(f"STATE FINISHED sorted_count={self.sorted_count} skipped_count={self.skipped_count}")
            print(f"DISPLAY_STATE saved_to={self.display_state.path}")
            print(f"LOG saved_to={self.sort_logger.path}")
        finally:
            self.controller.close()
            self.sort_logger.close()

    def _sort_one(self, index, target) -> bool:
        u, v = target.pixel_center
        x, y = self.mapper.map_point(u, v)
        decision = self.contest_policy.evaluate_detection(target)
        if not decision.allowed:
            self._record_skip(index, target, (u, v), (x, y), decision.reason)
            return True

        try:
            bin_assignment = self.bin_manager.assign(target.category)
        except RuntimeError:
            reason = "no_box"
            self._record_skip(index, target, (u, v), (x, y), reason)
            if self.contest_policy.stop_when_no_box:
                return False
            return True

        print(
            f"TARGET #{index} category={target.category} conf={target.confidence:.2f} "
            f"color_score={target.color_score:.2f} pixel=({u:.1f},{v:.1f}) "
            f"xy=({x},{y}) box={bin_assignment.box_id}"
        )

        print("STATE MOVE_TO_TARGET")
        try:
            self.controller.move_xy(x, y)
            self.controller.move_z(self.controller.pick_z())
            self.controller.close_claw()
            self.controller.move_z(self.controller.safe_z())

            print("STATE MOVE_TO_BIN")
            self.controller.move_xy(bin_assignment.x, bin_assignment.y)
            self.controller.open_claw()
            self.controller.move_z(self.controller.safe_z())
        except RobotActionError as exc:
            reason = f"hardware_error:{exc.action}:{exc.reason}"
            self._record_error(index, target, (u, v), (x, y), reason)
            if self.contest_policy.stop_on_hardware_error:
                return False
            return True

        self.sorted_count += 1
        record = SortRecord(
            index=index,
            category=target.category,
            color=target.color,
            shape=target.shape,
            confidence=target.confidence,
            pixel_center=(u, v),
            target_xy=(x, y),
            box_id=bin_assignment.box_id,
            box_xy=(bin_assignment.x, bin_assignment.y),
            result="success",
        )
        self.sort_logger.record(record)
        self.display_state.update_success(index, target.category, bin_assignment.box_id)
        print(
            f"ITEM_SUMMARY #{index} {target.category} -> box{bin_assignment.box_id} "
            f"target=({x},{y}) bin=({bin_assignment.x},{bin_assignment.y}) result=success"
        )
        print(f"STATE ITEM_DONE sorted_count={self.sorted_count}")
        return True

    def _record_skip(self, index, target, pixel_center, target_xy, reason: str) -> None:
        self.skipped_count += 1
        record = SortRecord(
            index=index,
            category=target.category,
            color=target.color,
            shape=target.shape,
            confidence=target.confidence,
            pixel_center=pixel_center,
            target_xy=target_xy,
            box_id=None,
            box_xy=None,
            result="skipped",
            reason=reason,
        )
        self.sort_logger.record(record)
        self.display_state.update_skip(index, target.category, reason)
        print(
            f"ITEM_SKIP #{index} {target.category} target=({target_xy[0]},{target_xy[1]}) "
            f"reason={reason} color_score={target.color_score:.2f}"
        )

    def _record_error(self, index, target, pixel_center, target_xy, reason: str) -> None:
        record = SortRecord(
            index=index,
            category=target.category,
            color=target.color,
            shape=target.shape,
            confidence=target.confidence,
            pixel_center=pixel_center,
            target_xy=target_xy,
            box_id=None,
            box_xy=None,
            result="error",
            reason=reason,
        )
        self.sort_logger.record(record)
        self.display_state.update_error(index, target.category, reason)
        print(
            f"ITEM_ERROR #{index} {target.category} target=({target_xy[0]},{target_xy[1]}) "
            f"reason={reason}"
        )
