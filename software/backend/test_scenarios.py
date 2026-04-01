#!/usr/bin/env python3

import argparse
import time

from board_pose import BoardPoseEstimator
from robot_udp import RobotUDP
from motion_controller import MotionController


def board_bounds_from_positions(board_marker_positions):
    xs = [p[0] for p in board_marker_positions.values()]
    ys = [p[1] for p in board_marker_positions.values()]
    return min(xs), max(xs), min(ys), max(ys)


def board_center(board_marker_positions):
    xmin, xmax, ymin, ymax = board_bounds_from_positions(board_marker_positions)
    return ((xmin + xmax) / 2.0, (ymin + ymax) / 2.0)


def make_small_square(center_x, center_y, size=0.12):
    half = size / 2.0
    return [
        (center_x - half, center_y - half),
        (center_x + half, center_y - half),
        (center_x + half, center_y + half),
        (center_x - half, center_y + half),
        (center_x - half, center_y - half),
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--robot-ip", required=True, help="IP ESP32")
    parser.add_argument("--camera-id", type=int, default=0)
    parser.add_argument("--scenario", type=int, choices=[1, 2, 3], required=True)
    parser.add_argument("--robot-marker-id", type=int, required=True)
    args = parser.parse_args()

    # ВАЖНО:
    # Задайте реальные координаты ЦЕНТРОВ маркеров доски в системе доски.
    board_marker_positions = {
        1: (0.00, 0.00),
        2: (1.80, 0.00),
        3: (1.80, 1.20),
        4: (0.00, 1.20),
    }

    pose_estimator = BoardPoseEstimator(
        robot_marker_id=args.robot_marker_id,
        board_marker_positions=board_marker_positions,
    )

    if not pose_estimator.load_calibration():
        print("Калибровка не найдена. Сначала запустите board_pose.py и нажмите 'c'.")
        return

    robot = RobotUDP(args.robot_ip)
    print("PING:", robot.ping())
    print("ENABLE:", robot.enable())
    time.sleep(0.5)

    controller = MotionController(
        pose_estimator=pose_estimator,
        robot_udp=robot,
        camera_id=args.camera_id,
    )

    # Если робот крутится не в ту сторону — поменять знак:
    # controller.turn_sign = -1.0

    xmin, xmax, ymin, ymax = board_bounds_from_positions(board_marker_positions)
    cx, cy = board_center(board_marker_positions)

    print(f"Границы доски: x=[{xmin:.3f}, {xmax:.3f}], y=[{ymin:.3f}, {ymax:.3f}]")
    print(f"Центр доски: ({cx:.3f}, {cy:.3f})")

    try:
        if args.scenario == 1:
            print("\n=== Сценарий 1: поехать в центр доски ===")
            ok, msg = controller.move_to_point(cx, cy, debug=True)
            print(msg)

        elif args.scenario == 2:
            print("\n=== Сценарий 2: от центра поехать в правый верхний угол ===")
            print("Сначала ставим робота примерно в центр.")
            ok, msg = controller.move_to_point(cx, cy, debug=True)
            print(msg)
            if ok:
                target = (xmax, ymin)  # правый верхний
                print(f"Едем в угол: {target}")
                ok, msg = controller.move_to_point(target[0], target[1], debug=True)
                print(msg)

        elif args.scenario == 3:
            print("\n=== Сценарий 3: маленький квадрат в центре ===")
            print("Сначала ставим робота в первую вершину квадрата.")
            square_points = make_small_square(cx, cy, size=0.12)
            print("Маршрут квадрата:")
            for p in square_points:
                print(" ", p)

            ok, msg = controller.follow_points(square_points, debug=True)
            print(msg)

    finally:
        controller.release()
        robot.disable()
        robot.close()


if __name__ == "__main__":
    main()
