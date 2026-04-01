#!/usr/bin/env python3
"""
Скрипт для тестирования обнаружения Aruco маркеров
"""

import cv2
import numpy as np
from calibration import BoardCalibrator

def test_aruco_detection(camera_id=0):
    """Тестирование обнаружения Aruco маркеров"""
    
    calibrator = BoardCalibrator()
    cap = cv2.VideoCapture(camera_id)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    print("🔍 Тестирование Aruco маркеров")
    print("Разместите маркеры DICT_4X4_100 по углам доски")
    print("Нажмите 'c' для калибровки, ESC для выхода")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        # Обнаруживаем маркеры
        corners, ids = calibrator.detect_aruco_markers(frame)
        
        if ids is not None:
            # Рисуем обнаруженные маркеры
            frame_with_markers = cv2.aruco.drawDetectedMarkers(frame.copy(), corners, ids)
            
            # Подписываем ID маркеров
            for i, marker_id in enumerate(ids.flatten()):
                center = corners[i][0].mean(axis=0).astype(int)
                cv2.putText(frame_with_markers, f"ID:{marker_id}", 
                           (center[0], center[1] - 20), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            cv2.putText(frame_with_markers, f"Found {len(ids)} markers", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        else:
            frame_with_markers = frame.copy()
            cv2.putText(frame_with_markers, "No markers found", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        cv2.imshow("Aruco Marker Detection", frame_with_markers)
        
        key = cv2.waitKey(1) & 0xFF
        if key == 27:  # ESC
            break
        elif key == ord('c') and ids is not None:  # Calibrate
            success, message = calibrator.calibrate_board(frame)
            print(f"Калибровка: {message}")
            
            if success:
                # Показываем проекцию доски
                calibrated_frame = calibrator.get_calibration_image(frame)
                cv2.imshow("Calibration Result", calibrated_frame)
                cv2.waitKey(2000)  # Показываем 2 секунды
    
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    test_aruco_detection()
