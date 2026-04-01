#!/usr/bin/env python3

import cv2
import numpy as np
import json
import math
from pathlib import Path


class BoardPoseEstimator:
    """
    Оценивает позу робота на плоскости доски через homography.

    Использует:
    - 4 Aruco-маркера доски
    - 1 Aruco-маркер робота

    Без калибровки камеры.
    """

    def __init__(
        self,
        board_marker_ids=None,
        board_marker_positions=None,
        robot_marker_id=10,
        aruco_dict_name="DICT_4X4_100",
        calibration_path="board_calibration.json",
    ):
        # Какой ID за какой угол отвечает
        self.board_marker_ids = board_marker_ids or {
            "top_left": 1,
            "top_right": 2,
            "bottom_right": 3,
            "bottom_left": 4,
        }

        # Координаты ЦЕНТРОВ маркеров доски в системе доски, метры
        # Подстройте под вашу реальную геометрию
        self.board_marker_positions = board_marker_positions or {
            1: (0.00, 0.00),
            2: (1.20, 0.00),
            3: (1.20, 0.80),
            4: (0.00, 0.80),
        }

        self.robot_marker_id = robot_marker_id
        self.calibration_path = Path(calibration_path)

        # Aruco
        self.aruco_dict = cv2.aruco.getPredefinedDictionary(
            getattr(cv2.aruco, aruco_dict_name)
        )
        self.detector_params = cv2.aruco.DetectorParameters()
        self.detector = cv2.aruco.ArucoDetector(self.aruco_dict, self.detector_params)

        # H: image -> board
        self.homography = None
        self.is_calibrated = False

    # -----------------------------
    # Detection
    # -----------------------------
    def detect_markers(self, frame):
        corners, ids, _ = self.detector.detectMarkers(frame)
        if ids is None:
            return [], []
        return corners, ids.flatten().tolist()

    @staticmethod
    def marker_center(marker_corners):
        """
        marker_corners: (4,2)
        """
        return np.mean(marker_corners, axis=0)

    # -----------------------------
    # Calibration
    # -----------------------------
    def calibrate(self, frame):
        """
        Строит homography image -> board по 4 маркерам доски.
        """
        corners, ids = self.detect_markers(frame)

        if not ids:
            return False, "Маркеры не найдены"

        marker_map = {}
        for c, marker_id in zip(corners, ids):
            marker_map[int(marker_id)] = c[0]

        required_ids = list(self.board_marker_ids.values())
        missing = [mid for mid in required_ids if mid not in marker_map]
        if missing:
            return False, f"Не найдены маркеры доски: {missing}. Найдены: {ids}"

        try:
            ordered_ids = [
                self.board_marker_ids["top_left"],
                self.board_marker_ids["top_right"],
                self.board_marker_ids["bottom_right"],
                self.board_marker_ids["bottom_left"],
            ]

            # Точки в изображении: центры маркеров
            image_points = np.array(
                [self.marker_center(marker_map[mid]) for mid in ordered_ids],
                dtype=np.float32,
            )

            # Точки в системе доски: заранее известные координаты центров
            board_points = np.array(
                [self.board_marker_positions[mid] for mid in ordered_ids],
                dtype=np.float32,
            )

            # Для ровно 4 точек здесь лучше и проще именно getPerspectiveTransform
            self.homography = cv2.getPerspectiveTransform(image_points, board_points)
            self.is_calibrated = True
            self.save_calibration()

            return True, "Калибровка успешна"

        except Exception as e:
            return False, f"Ошибка калибровки: {e}"

    def save_calibration(self):
        if self.homography is None:
            return

        data = {
            "homography": self.homography.tolist(),
            "board_marker_ids": self.board_marker_ids,
            "board_marker_positions": {
                str(k): list(v) for k, v in self.board_marker_positions.items()
            },
            "robot_marker_id": self.robot_marker_id,
        }

        with open(self.calibration_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load_calibration(self):
        if not self.calibration_path.exists():
            return False

        with open(self.calibration_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.homography = np.array(data["homography"], dtype=np.float32)
        self.board_marker_ids = data["board_marker_ids"]
        self.board_marker_positions = {
            int(k): tuple(v) for k, v in data["board_marker_positions"].items()
        }
        self.robot_marker_id = int(data["robot_marker_id"])
        self.is_calibrated = True
        return True

    # -----------------------------
    # Geometry
    # -----------------------------
    def image_points_to_board(self, points_xy):
        """
        points_xy: np.array shape (N,2)
        returns np.array shape (N,2)
        """
        if self.homography is None:
            raise RuntimeError("Нет калибровки homography")

        points_xy = np.asarray(points_xy, dtype=np.float32).reshape(-1, 1, 2)
        transformed = cv2.perspectiveTransform(points_xy, self.homography)
        return transformed.reshape(-1, 2)

    def image_point_to_board(self, x, y):
        point = np.array([[x, y]], dtype=np.float32)
        result = self.image_points_to_board(point)
        return float(result[0, 0]), float(result[0, 1])

    # -----------------------------
    # Robot pose
    # -----------------------------
    def estimate_robot_pose(self, frame):
        """
        Возвращает:
        {
            "x": ...,
            "y": ...,
            "theta": ...,
            "theta_deg": ...,
            "center_board": [x,y],
            "corners_board": [[...], ...]
        }
        """
        if not self.is_calibrated:
            return None, "Доска не откалибрована"

        corners, ids = self.detect_markers(frame)

        if not ids:
            return None, "Маркеры не найдены"

        robot_corners_img = None
        for c, marker_id in zip(corners, ids):
            if int(marker_id) == self.robot_marker_id:
                robot_corners_img = c[0]
                break

        if robot_corners_img is None:
            return None, f"Маркер робота ID={self.robot_marker_id} не найден"

        # Углы маркера в координатах доски
        # Порядок углов Aruco обычно:
        # top-left, top-right, bottom-right, bottom-left
        robot_corners_board = self.image_points_to_board(robot_corners_img)

        # Центр
        center = np.mean(robot_corners_board, axis=0)
        x, y = float(center[0]), float(center[1])

        # Направление робота:
        # берем вектор верхнего ребра маркера: TL -> TR
        tl = robot_corners_board[0]
        tr = robot_corners_board[1]
        direction = tr - tl

        theta = math.atan2(direction[1], direction[0])
        theta_deg = math.degrees(theta)

        pose = {
            "x": x,
            "y": y,
            "theta": theta,
            "theta_deg": theta_deg,
            "center_board": center.tolist(),
            "corners_board": robot_corners_board.tolist(),
        }
        return pose, None

    # -----------------------------
    # Visualization
    # -----------------------------
    def draw_debug(self, frame):
        """
        Рисует найденные маркеры и, если возможно, позу робота.
        """
        display = frame.copy()
        corners, ids = self.detect_markers(display)

        if ids:
            cv2.aruco.drawDetectedMarkers(display, corners, np.array(ids).reshape(-1, 1))

            for c, marker_id in zip(corners, ids):
                pts = c[0]
                center = self.marker_center(pts).astype(int)
                cv2.putText(
                    display,
                    f"ID:{marker_id}",
                    (center[0] + 5, center[1] - 5),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2,
                )

        if self.is_calibrated:
            pose, err = self.estimate_robot_pose(frame)
            if pose is not None:
                corners_board = np.array(pose["corners_board"], dtype=np.float32)
                center_board = np.array(pose["center_board"], dtype=np.float32)

                # Для отображения в image-space нужен inverse homography
                H_inv = np.linalg.inv(self.homography)

                center_img = cv2.perspectiveTransform(
                    center_board.reshape(1, 1, 2), H_inv
                )[0, 0]

                # направление в координатах доски
                arrow_len = 0.08  # 8 см
                end_board = np.array([
                    center_board[0] + arrow_len * math.cos(pose["theta"]),
                    center_board[1] + arrow_len * math.sin(pose["theta"]),
                ], dtype=np.float32)

                end_img = cv2.perspectiveTransform(
                    end_board.reshape(1, 1, 2), H_inv
                )[0, 0]

                center_img_i = tuple(center_img.astype(int))
                end_img_i = tuple(end_img.astype(int))

                cv2.circle(display, center_img_i, 6, (0, 0, 255), -1)
                cv2.arrowedLine(display, center_img_i, end_img_i, (255, 0, 0), 3)

                text = f"x={pose['x']:.3f} y={pose['y']:.3f} th={pose['theta_deg']:.1f}deg"
                cv2.putText(
                    display,
                    text,
                    (20, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 255),
                    2,
                )
            else:
                cv2.putText(
                    display,
                    f"Robot pose error: {err}",
                    (20, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2,
                )
        else:
            cv2.putText(
                display,
                "NOT CALIBRATED - press 'c'",
                (20, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2,
            )

        return display


def run_demo(
    camera_id=0,
    robot_marker_id=10,
    board_marker_positions=None,
):
    estimator = BoardPoseEstimator(
        robot_marker_id=robot_marker_id,
        board_marker_positions=board_marker_positions,
    )

    estimator.load_calibration()

    cap = cv2.VideoCapture(camera_id)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    if not cap.isOpened():
        print("Не удалось открыть камеру")
        return

    print("Управление:")
    print("  c - калибровать доску")
    print("  p - напечатать позу робота")
    print("  r - сбросить/удалить калибровку из памяти")
    print("  q или ESC - выход")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Ошибка чтения кадра")
            break

        debug = estimator.draw_debug(frame)
        cv2.imshow("Board Pose", debug)

        key = cv2.waitKey(1) & 0xFF

        if key in (27, ord("q")):
            break

        elif key == ord("c"):
            ok, msg = estimator.calibrate(frame)
            print(msg)

        elif key == ord("p"):
            pose, err = estimator.estimate_robot_pose(frame)
            if pose is not None:
                print(
                    f"POSE: x={pose['x']:.4f}, y={pose['y']:.4f}, "
                    f"theta={pose['theta']:.4f} rad ({pose['theta_deg']:.2f} deg)"
                )
            else:
                print("POSE ERROR:", err)

        elif key == ord("r"):
            estimator.homography = None
            estimator.is_calibrated = False
            print("Калибровка сброшена в памяти")

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    # ВАЖНО:
    # Ниже задайте реальные координаты ЦЕНТРОВ маркеров доски.
    #
    # Пример 1:
    # Если хотите, чтобы система координат была по центрам 4 маркеров:
    # 1:(0,0), 2:(1.2,0), 3:(1.2,0.8), 4:(0,0.8)
    #
    # Пример 2:
    # Если центры маркеров стоят на 5 см от краев доски 1.2x0.8 м:
    # 1:(0.05,0.05), 2:(1.15,0.05), 3:(1.15,0.75), 4:(0.05,0.75)

    board_marker_positions = {
        1: (0.00, 0.00),
        2: (1.80, 0.00),
        3: (1.80, 1.20),
        4: (0.00, 1.20),
    }

    run_demo(
        camera_id=0,
        robot_marker_id=7,  # замените на ID маркера робота
        board_marker_positions=board_marker_positions,
    )
