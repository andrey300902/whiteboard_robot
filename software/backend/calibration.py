import cv2
import numpy as np
from config import config
import json

class BoardCalibrator:
    def __init__(self):
        self.corners = {}  # Углы доски в координатах камеры
        self.homography_matrix = None
        self.is_calibrated = False
        
        # Aruco детектор
        self.aruco_dict = cv2.aruco.getPredefinedDictionary(
            getattr(cv2.aruco, config.aruco_dict_type)
        )
        self.parameters = cv2.aruco.DetectorParameters()
        self.detector = cv2.aruco.ArucoDetector(self.aruco_dict, self.parameters)
    
    def detect_aruco_markers(self, frame):
        """Обнаружение Aruco маркеров на кадре"""
        corners, ids, rejected = self.detector.detectMarkers(frame)
        return corners, ids
    
    def calibrate_board(self, frame):
        """
        Калибровка доски по Aruco маркерам
        Предполагаем, что маркеры расположены по углам доски
        """
        corners, ids = self.detect_aruco_markers(frame)
        
        if ids is None or len(ids) < 4:
            return False, "Не обнаружено 4 маркера. Разместите маркеры по углам доски."
        
        # Сортируем маркеры по ID и собираем углы
        marker_points = {}
        for i, marker_id in enumerate(ids.flatten()):
            marker_points[marker_id] = corners[i][0]
        
        # Предполагаем, что маркеры имеют ID 0,1,2,3 для углов
        try:
            # Точки в координатах доски (в пикселях холста)
            board_points = np.array([
                [0, 0],                    # Левый верхний
                [config.board_width_m, 0], # Правый верхний  
                [config.board_width_m, config.board_height_m], # Правый нижний
                [0, config.board_height_m] # Левый нижний
            ], dtype=np.float32)
            
            # Точки в координатах изображения (из Aruco маркеров)
            image_points = np.array([
                marker_points[0][0],  # Угол маркера 0
                marker_points[1][1],  # Угол маркера 1  
                marker_points[2][2],  # Угол маркера 2
                marker_points[3][3]   # Угол маркера 3
            ], dtype=np.float32)
            
            # Вычисляем матрицу гомографии
            self.homography_matrix, status = cv2.findHomography(
                image_points, board_points
            )
            
            if status is not None and np.linalg.det(self.homography_matrix) != 0:
                self.is_calibrated = True
                
                # Сохраняем калибровку
                calibration_data = {
                    'homography_matrix': self.homography_matrix.tolist(),
                    'calibration_time': str(np.datetime64('now'))
                }
                
                with open('board_calibration.json', 'w') as f:
                    json.dump(calibration_data, f, indent=2)
                
                return True, "Калибровка успешна!"
            else:
                return False, "Ошибка вычисления гомографии"
                
        except KeyError as e:
            return False, f"Не найден маркер с ID {e}. Используйте маркеры с ID 0,1,2,3."
    
    def load_calibration(self):
        """Загрузка ранее сохраненной калибровки"""
        try:
            with open('board_calibration.json', 'r') as f:
                data = json.load(f)
                self.homography_matrix = np.array(data['homography_matrix'])
                self.is_calibrated = True
                return True
        except:
            return False
    
    def transform_point(self, canvas_x, canvas_y, canvas_width, canvas_height):
        """
        Преобразование точки из координат холста в координаты доски
        """
        if not self.is_calibrated:
            raise Exception("Доска не откалибрована")
        
        # Нормализуем координаты холста (0-1)
        norm_x = canvas_x / canvas_width
        norm_y = canvas_y / canvas_height
        
        # Преобразуем в координаты доски (метры)
        board_x = norm_x * config.board_width_m
        board_y = norm_y * config.board_height_m
        
        return board_x, board_y
    
    def get_calibration_image(self, frame):
        """Создает изображение с визуализацией калибровки"""
        display_frame = frame.copy()
        corners, ids = self.detect_aruco_markers(frame)
        
        if ids is not None:
            cv2.aruco.drawDetectedMarkers(display_frame, corners, ids)
            
            if self.is_calibrated:
                # Рисуем проекцию углов доски
                board_corners = np.array([
                    [0, 0],
                    [config.board_width_m, 0],
                    [config.board_width_m, config.board_height_m],
                    [0, config.board_height_m]
                ], dtype=np.float32)
                
                # Преобразуем обратно в координаты изображения для отображения
                inv_homography = np.linalg.inv(self.homography_matrix)
                image_corners = cv2.perspectiveTransform(
                    board_corners.reshape(1, -1, 2), inv_homography
                ).reshape(-1, 2)
                
                # Рисуем границы доски
                for i in range(4):
                    cv2.line(display_frame, 
                            tuple(image_corners[i].astype(int)),
                            tuple(image_corners[(i+1)%4].astype(int)),
                            (0, 255, 0), 2)
                
                cv2.putText(display_frame, "CALIBRATED", (10, 30),
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
        return display_frame
