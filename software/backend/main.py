#!/usr/bin/env python3
import asyncio
import websockets
import json
from board_pose import BoardPoseEstimator
from path_planner import PathPlanner
from robot_communicator import RobotCommunicator
from config import config

class WhiteboardServer:
    def __init__(self):
        board_marker_positions = {
            1: (0.00, 0.00),
            2: (config.board_width_m, 0.00),
            3: (config.board_width_m, config.board_height_m),
            4: (0.00, config.board_height_m),
        }
        self.pose_estimator = BoardPoseEstimator(
            robot_marker_id=config.robot_marker_id,
            board_marker_positions=board_marker_positions,
        )
        self.path_planner = PathPlanner()
        self.robot = RobotCommunicator()
        self.clients = set()

        if not self.pose_estimator.load_calibration():
            print("ℹ Калибровка не найдена. Запустите board_pose.py и нажмите 'c'.")
    
    async def handle_connection(self, websocket, path):
        """Обработка WebSocket соединения"""
        self.clients.add(websocket)
        print(f"✓ Новое подключение. Всего клиентов: {len(self.clients)}")
        
        try:
            async for message in websocket:
                await self.handle_message(message, websocket)
                
        except websockets.exceptions.ConnectionClosed:
            print("✗ Соединение закрыто")
        finally:
            self.clients.remove(websocket)
            print(f"✓ Клиент отключен. Осталось: {len(self.clients)}")
    
    async def handle_message(self, message, websocket):
        """Обработка сообщений от клиента"""
        try:
            data = json.loads(message)
            message_type = data.get('type')
            
            if message_type == 'drawing':
                await self.process_drawing(data, websocket)
            elif message_type == 'calibrate':
                await self.process_calibration(data, websocket)
            elif message_type == 'status':
                await self.send_status(websocket)
            else:
                print(f"Неизвестный тип сообщения: {message_type}")
                
        except json.JSONDecodeError as e:
            print(f"Ошибка разбора JSON: {e}")
        except Exception as e:
            print(f"Ошибка обработки сообщения: {e}")
    
    async def process_drawing(self, data, websocket):
        """Обработка команды рисования"""
        if not self.pose_estimator.is_calibrated:
            await self.send_error(websocket, "Доска не откалибрована. Запустите board_pose.py и нажмите 'c'.")
            return

        if not self.robot.is_connected:
            await self.send_error(websocket, "Робот не подключен")
            return

        try:
            paths = data['paths']
            canvas_width = data['canvasWidth']
            canvas_height = data['canvasHeight']

            # Преобразуем координаты холста (пиксели) в координаты доски (метры)
            board_paths = []
            for path in paths:
                board_path = []
                for point in path:
                    board_x = (point['x'] / canvas_width) * config.board_width_m
                    board_y = (point['y'] / canvas_height) * config.board_height_m
                    board_path.append([board_x, board_y])
                board_paths.append(board_path)

            # Интерполируем и оптимизируем пути
            interpolated_paths = [
                self.path_planner.interpolate_path(p) for p in board_paths
            ]
            optimized_paths = self.path_planner.optimize_path(interpolated_paths)

            # Отправляем роботу
            await self.robot.execute_drawing(optimized_paths)
            await self.send_success(websocket, "Рисование завершено")

        except Exception as e:
            await self.send_error(websocket, f"Ошибка обработки рисунка: {e}")
    
    async def send_status(self, websocket):
        """Отправка статуса системы"""
        status = {
            'type': 'status',
            'calibrated': self.pose_estimator.is_calibrated,
            'robotConnected': self.robot.is_connected
        }
        await websocket.send(json.dumps(status))
    
    async def send_success(self, websocket, message):
        """Отправка сообщения об успехе"""
        response = {'type': 'success', 'message': message}
        await websocket.send(json.dumps(response))
    
    async def send_error(self, websocket, message):
        """Отправка сообщения об ошибке"""
        response = {'type': 'error', 'message': message}
        await websocket.send(json.dumps(response))
    
    async def start(self):
        """Запуск сервера"""
        # Подключаемся к роботу по UDP
        self.robot.connect(config.robot_ip)
        
        # Запускаем WebSocket сервер
        server = await websockets.serve(
            self.handle_connection, 
            config.ws_host, 
            config.ws_port
        )
        
        print(f"✓ WebSocket сервер запущен на {config.ws_host}:{config.ws_port}")
        print("✓ Сервер готов к работе")
        
        # Ожидаем завершения
        await server.wait_closed()

async def main():
    server = WhiteboardServer()
    await server.start()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n✓ Сервер остановлен")
