import asyncio
from concurrent.futures import ThreadPoolExecutor

from board_pose import BoardPoseEstimator
from motion_controller import MotionController
from robot_udp import RobotUDP
from config import config


class RobotCommunicator:
    def __init__(self):
        self.udp: RobotUDP | None = None
        self.controller: MotionController | None = None
        self.is_connected = False
        self._executor = ThreadPoolExecutor(max_workers=1)

        self.board_marker_positions = {
            1: (0.00, 0.00),
            2: (config.board_width_m, 0.00),
            3: (config.board_width_m, config.board_height_m),
            4: (0.00, config.board_height_m),
        }

    def connect(self, robot_ip: str):
        """Подключение к роботу по UDP и инициализация контроллера движения."""
        try:
            self.udp = RobotUDP(robot_ip)

            reply = self.udp.ping()
            if reply is None:
                print(f"✗ Нет ответа от робота на {robot_ip}")
                return False

            pose_estimator = BoardPoseEstimator(
                robot_marker_id=config.robot_marker_id,
                board_marker_positions=self.board_marker_positions,
            )

            if not pose_estimator.load_calibration():
                print("✗ Калибровка не найдена. Запустите board_pose.py и нажмите 'c'.")
                return False

            self.controller = MotionController(
                pose_estimator=pose_estimator,
                robot_udp=self.udp,
                camera_id=config.camera_id,
            )

            self.udp.enable()
            self.is_connected = True
            print(f"✓ Подключено к роботу {robot_ip}")
            return True

        except Exception as e:
            print(f"✗ Ошибка подключения: {e}")
            self.is_connected = False
            return False

    def disconnect(self):
        if self.controller:
            self.controller.release()
            self.controller = None
        if self.udp:
            self.udp.disable()
            self.udp.close()
            self.udp = None
        self.is_connected = False
        print("✓ Отключено от робота")

    async def execute_drawing(self, paths):
        """
        Выполнение рисования по путям в координатах доски (метры).
        Каждый path — список (x, y). Блокирующий контроллер запускается
        в executor, чтобы не блокировать asyncio event loop.
        """
        if not self.is_connected or not self.controller:
            raise RuntimeError("Робот не подключен")

        if not paths:
            return

        print(f"Начинаем рисование {len(paths)} путей...")

        loop = asyncio.get_running_loop()

        def _run_drawing():
            for i, path in enumerate(paths):
                print(f"Путь {i + 1}/{len(paths)} ({len(path)} точек)")
                ok, msg = self.controller.follow_points(path)
                print(msg)
                if not ok:
                    raise RuntimeError(f"Ошибка на пути {i + 1}: {msg}")

        await loop.run_in_executor(self._executor, _run_drawing)
        print("✓ Рисование завершено")
