class DrawingApp {
    constructor() {
        this.canvas = document.getElementById('drawingCanvas');
        this.ctx = this.canvas.getContext('2d');
        this.isDrawing = false;
        this.lastX = 0;
        this.lastY = 0;
        this.path = [];
        this.currentPath = [];
        this.ws = null;
        this.isConnected = false;

        this.initializeEventListeners();
        this.setupCanvas();
    }

    setupCanvas() {
        this.ctx.lineJoin = 'round';
        this.ctx.lineCap = 'round';
        this.ctx.strokeStyle = '#000000';
        this.ctx.lineWidth = 3;
    }

    initializeEventListeners() {
        // Канвас события
        this.canvas.addEventListener('mousedown', this.startDrawing.bind(this));
        this.canvas.addEventListener('mousemove', this.draw.bind(this));
        this.canvas.addEventListener('mouseup', this.stopDrawing.bind(this));
        this.canvas.addEventListener('mouseout', this.stopDrawing.bind(this));

        // Для touch-устройств
        this.canvas.addEventListener('touchstart', this.handleTouchStart.bind(this));
        this.canvas.addEventListener('touchmove', this.handleTouchMove.bind(this));
        this.canvas.addEventListener('touchend', this.stopDrawing.bind(this));

        // Кнопки
        document.getElementById('connectBtn').addEventListener('click', this.toggleConnection.bind(this));
        document.getElementById('clearBtn').addEventListener('click', this.clearCanvas.bind(this));
        document.getElementById('sendBtn').addEventListener('click', this.sendToRobot.bind(this));
    }

    getMousePos(e) {
        const rect = this.canvas.getBoundingClientRect();
        return {
            x: e.clientX - rect.left,
            y: e.clientY - rect.top
        };
    }

    getTouchPos(e) {
        const rect = this.canvas.getBoundingClientRect();
        const touch = e.touches[0];
        return {
            x: touch.clientX - rect.left,
            y: touch.clientY - rect.top
        };
    }

    startDrawing(e) {
        this.isDrawing = true;
        const pos = e.type.includes('touch') ? this.getTouchPos(e) : this.getMousePos(e);
        [this.lastX, this.lastY] = [pos.x, pos.y];
        
        // Начинаем новый путь
        this.currentPath = [{x: pos.x, y: pos.y}];
        this.path.push(this.currentPath);
    }

    draw(e) {
        if (!this.isDrawing) return;
        
        e.preventDefault();
        const pos = e.type.includes('touch') ? this.getTouchPos(e) : this.getMousePos(e);

        // Рисуем на канвасе
        this.ctx.beginPath();
        this.ctx.moveTo(this.lastX, this.lastY);
        this.ctx.lineTo(pos.x, pos.y);
        this.ctx.stroke();

        [this.lastX, this.lastY] = [pos.x, pos.y];

        // Добавляем точку в текущий путь
        this.currentPath.push({x: pos.x, y: pos.y});
    }

    handleTouchStart(e) {
        e.preventDefault();
        this.startDrawing(e);
    }

    handleTouchMove(e) {
        e.preventDefault();
        this.draw(e);
    }

    stopDrawing() {
        this.isDrawing = false;
    }

    clearCanvas() {
        this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
        this.path = [];
        this.currentPath = [];
    }

    toggleConnection() {
        if (this.isConnected) {
            this.disconnect();
        } else {
            this.connect();
        }
    }

    connect() {
        const url = document.getElementById('serverUrl').value;
        
        try {
            this.ws = new WebSocket(url);
            
            this.ws.onopen = () => {
                this.isConnected = true;
                this.updateConnectionStatus('✅ Подключено', true);
                document.getElementById('sendBtn').disabled = false;
            };
            
            this.ws.onclose = () => {
                this.isConnected = false;
                this.updateConnectionStatus('❌ Не подключено', false);
                document.getElementById('sendBtn').disabled = true;
            };

            this.ws.onmessage = (event) => {
                const msg = JSON.parse(event.data);
                const status = document.getElementById('connectionStatus');
                if (msg.type === 'error') {
                    status.textContent = '❌ ' + msg.message;
                    document.getElementById('sendBtn').disabled = false;
                } else if (msg.type === 'success') {
                    status.textContent = '✅ ' + msg.message;
                    document.getElementById('sendBtn').disabled = false;
                }
            };

            this.ws.onerror = (error) => {
                console.error('WebSocket error:', error);
                alert('Ошибка подключения к серверу');
            };
            
        } catch (error) {
            alert('Ошибка при создании WebSocket соединения: ' + error.message);
        }
    }

    disconnect() {
        if (this.ws) {
            this.ws.close();
        }
    }

    updateConnectionStatus(message, isConnected) {
        const statusElement = document.getElementById('connectionStatus');
        statusElement.textContent = message;
        statusElement.className = isConnected ? 'connected' : 'disconnected';
        document.getElementById('connectBtn').textContent = isConnected ? 'Отключиться' : 'Подключиться';
    }

    sendToRobot() {
        if (!this.isConnected || !this.ws) {
            alert('Сначала подключитесь к серверу');
            return;
        }

        if (this.path.length === 0) {
            alert('Нечего отправлять. Сначала нарисуйте что-нибудь.');
            return;
        }

        // Отправляем массив путей на сервер
        const message = {
            type: 'drawing',
            paths: this.path,
            canvasWidth: this.canvas.width,
            canvasHeight: this.canvas.height
        };

        this.ws.send(JSON.stringify(message));
        document.getElementById('sendBtn').disabled = true;
        document.getElementById('connectionStatus').textContent = '⏳ Рисую...';
    }
}

// Инициализация приложения когда страница загрузится
document.addEventListener('DOMContentLoaded', () => {
    new DrawingApp();
});
