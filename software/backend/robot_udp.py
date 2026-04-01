import socket
import time


class RobotUDP:
    def __init__(self, robot_ip, robot_port=8888, timeout=0.3):
        self.robot_ip = robot_ip
        self.robot_port = robot_port
        self.timeout = timeout

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(self.timeout)

    def send_command(self, command, expect_reply=True):
        data = command.encode("utf-8")
        self.sock.sendto(data, (self.robot_ip, self.robot_port))

        if not expect_reply:
            return None

        try:
            response, _ = self.sock.recvfrom(1024)
            return response.decode("utf-8", errors="ignore")
        except socket.timeout:
            return None

    def ping(self):
        return self.send_command("PING")

    def enable(self):
        return self.send_command("ENABLE")

    def disable(self):
        return self.send_command("DISABLE")

    def stop(self):
        return self.send_command("STOP")

    def set_speed(self, left, right):
        cmd = f"SET_SPEED:{left:.3f},{right:.3f}"
        return self.send_command(cmd)

    def close(self):
        try:
            self.stop()
        except Exception:
            pass
        self.sock.close()
