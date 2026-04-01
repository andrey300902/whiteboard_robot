import math
import time
import cv2


def normalize_angle(angle):
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle


class MotionController:
    def __init__(self, pose_estimator, robot_udp, camera_id=0):
        self.pose_estimator = pose_estimator
        self.robot = robot_udp
        self.camera_id = camera_id

        self.cap = cv2.VideoCapture(camera_id)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        if not self.cap.isOpened():
            raise RuntimeError("Не удалось открыть камеру")

        # Подбирать на месте
        self.max_linear_speed = 1.5
        self.max_turn_speed = 1.0
        self.min_drive_speed = 0.8   # минимальная скорость чтобы преодолеть трение
        self.k_lin = 1.8
        self.k_ang = 1.2

        self.dist_tolerance = 0.035      # 3.5 см
        self.angle_tolerance = math.radians(10)

        # если робот вращается "не туда", поменяйте на -1
        self.turn_sign = 1.0

    def read_pose(self, debug=False):
        ret, frame = self.cap.read()
        if not ret:
            return None, None, "Ошибка чтения кадра"

        pose, err = self.pose_estimator.estimate_robot_pose(frame)

        if debug:
            dbg = self.pose_estimator.draw_debug(frame)
            cv2.imshow("Motion Debug", dbg)
            cv2.waitKey(1)

        return frame, pose, err

    def stop(self):
        self.robot.stop()

    def rotate_to_angle(self, target_theta, timeout=8.0, debug=True):
        start = time.time()

        while True:
            if time.time() - start > timeout:
                self.stop()
                return False, "Таймаут поворота"

            _, pose, err = self.read_pose(debug=debug)
            if pose is None:
                self.stop()
                return False, f"Нет позы: {err}"

            angle_error = normalize_angle(target_theta - pose["theta"])

            if abs(angle_error) < self.angle_tolerance:
                self.stop()
                return True, "Поворот завершен"

            turn = self.k_ang * angle_error
            turn = max(-self.max_turn_speed, min(self.max_turn_speed, turn))
            # Минимальная скорость поворота (пока далеко от целевого угла)
            if abs(angle_error) > self.angle_tolerance * 3:
                if abs(turn) < self.min_drive_speed:
                    turn = math.copysign(self.min_drive_speed, turn)
            turn *= self.turn_sign

            left = -turn
            right = turn

            self.robot.set_speed(left, right)

            print(
                f"[ROT] theta={math.degrees(pose['theta']):7.2f}°, "
                f"target={math.degrees(target_theta):7.2f}°, "
                f"err={math.degrees(angle_error):7.2f}°, "
                f"L={left:.3f}, R={right:.3f}"
            )

            time.sleep(0.08)

    def move_to_point(self, target_x, target_y, timeout=60.0, debug=True):
        start = time.time()

        while True:
            if time.time() - start > timeout:
                self.stop()
                return False, "Таймаут движения"

            _, pose, err = self.read_pose(debug=debug)
            if pose is None:
                self.stop()
                return False, f"Нет позы: {err}"

            dx = target_x - pose["x"]
            dy = target_y - pose["y"]
            dist = math.hypot(dx, dy)

            if dist < self.dist_tolerance:
                self.stop()
                return True, "Точка достигнута"

            target_theta = math.atan2(dy, dx)
            angle_error = normalize_angle(target_theta - pose["theta"])

            # Если робот сильно не смотрит на цель — почти только поворачиваем
            if abs(angle_error) > math.radians(35):
                linear = 0.0
            else:
                linear = self.k_lin * dist
                linear = min(self.max_linear_speed, linear)
                linear = max(self.min_drive_speed, linear)

            turn = self.k_ang * angle_error
            turn = max(-self.max_turn_speed, min(self.max_turn_speed, turn))
            turn *= self.turn_sign

            left = linear - turn
            right = linear + turn

            self.robot.set_speed(left, right)

            print(
                f"[MOVE] pos=({pose['x']:.3f},{pose['y']:.3f}) "
                f"target=({target_x:.3f},{target_y:.3f}) "
                f"dist={dist:.3f} "
                f"theta={math.degrees(pose['theta']):.1f}° "
                f"target_theta={math.degrees(target_theta):.1f}° "
                f"err={math.degrees(angle_error):.1f}° "
                f"L={left:.3f} R={right:.3f}"
            )

            time.sleep(0.08)

    def follow_points(self, points, debug=True):
        for i, (x, y) in enumerate(points, start=1):
            print(f"\n=== Точка {i}/{len(points)}: ({x:.3f}, {y:.3f}) ===")
            ok, msg = self.move_to_point(x, y, debug=debug)
            print(msg)
            if not ok:
                self.stop()
                return False, msg
            time.sleep(0.4)

        self.stop()
        return True, "Маршрут завершен"

    def release(self):
        self.stop()
        self.cap.release()
        cv2.destroyAllWindows()
