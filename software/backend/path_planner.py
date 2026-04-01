import numpy as np
from config import config

class PathPlanner:
    def __init__(self):
        self.interpolation_step = config.interpolation_step
    
    def interpolate_path(self, points):
        """
        Интерполяция пути для плавного движения робота
        points: список точек [[x1, y1], [x2, y2], ...] в метрах
        """
        if len(points) < 2:
            return points
        
        interpolated_points = []
        
        for i in range(len(points) - 1):
            start = np.array(points[i])
            end = np.array(points[i + 1])
            
            # Расстояние между точками
            distance = np.linalg.norm(end - start)
            
            if distance == 0:
                continue
            
            # Количество шагов интерполяции
            num_steps = max(2, int(distance / self.interpolation_step))
            
            # Линейная интерполяция
            for t in np.linspace(0, 1, num_steps):
                point = start + t * (end - start)
                interpolated_points.append(point.tolist())
        
        return interpolated_points
    
    def optimize_path(self, paths):
        """
        Оптимизация порядка рисования для минимизации перемещений
        paths: список путей (каждый путь - список точек)
        """
        if not paths:
            return []
        
        optimized_paths = []
        current_point = None
        
        for path in paths:
            if not path:
                continue
                
            if current_point is None:
                # Первый путь - рисуем как есть
                optimized_paths.append(path)
                current_point = path[-1]
            else:
                # Выбираем направление рисования (с начала или с конца пути)
                # чтобы минимизировать перемещение без рисования
                start_dist = np.linalg.norm(np.array(current_point) - np.array(path[0]))
                end_dist = np.linalg.norm(np.array(current_point) - np.array(path[-1]))
                
                if start_dist <= end_dist:
                    optimized_paths.append(path)
                    current_point = path[-1]
                else:
                    reversed_path = path[::-1]  # Разворачиваем путь
                    optimized_paths.append(reversed_path)
                    current_point = reversed_path[-1]
        
        return optimized_paths
