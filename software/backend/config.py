import json
import os
from dataclasses import dataclass
from typing import Tuple, Optional

@dataclass
class Config:
    # WebSocket сервер
    ws_host: str = "localhost"
    ws_port: int = 8765
    
    # Подключение к роботу по UDP
    robot_ip: str = "10.1.30.37"
    robot_marker_id: int = 7

    # Настройки камеры
    camera_id: int = 0
    camera_width: int = 1280
    camera_height: int = 720
    
    # Настройки Aruco
    aruco_dict_type: str = "DICT_4X4_100"
    marker_length: float = 0.07  # Размер маркера в метрах
    
    # Настройки доски
    board_width_m: float = 1.8   # Ширина доски в метрах
    board_height_m: float = 1.2  # Высота доски в метрах
    
    # Настройки интерполяции
    interpolation_step: float = 0.01  # Шаг интерполяции в метрах
    
    def __post_init__(self):
        # Загрузка калибровки камеры если существует
        self.camera_matrix = None
        self.dist_coeffs = None
        self.load_camera_calibration()
    
    def load_camera_calibration(self):
        """Загрузка калибровочных данных камеры"""
        calibration_file = "camera_calibration.json"
        if os.path.exists(calibration_file):
            try:
                with open(calibration_file, 'r') as f:
                    data = json.load(f)
                    # Отложенный импорт numpy чтобы избежать ошибки если файла нет
                    import numpy as np
                    self.camera_matrix = np.array(data['camera_matrix'])
                    self.dist_coeffs = np.array(data['dist_coeffs'])
                print("✓ Загружена калибровка камеры")
            except Exception as e:
                print(f"✗ Ошибка загрузки калибровки: {e}")

config = Config()
