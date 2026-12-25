
import json
import threading
import time

import serial
import serial.tools.list_ports

from PySide6.QtCore import QThread, Signal


class SerialWorker(QThread):
    """
    串口接收线程
    负责接收 STM32 数据并解析 JSON
    """

    # 信号
    connection_changed = Signal(bool)
    data_received = Signal(dict)
    raw_received = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, port, baudrate=115200):
        super().__init__()

        self.port = port
        self.baudrate = baudrate

        self.running = False
        self.serial_port = None

        self.serial_lock = threading.Lock()

    def run(self):

        try:
            self.serial_port = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=0.2
            )

            self.running = True
            self.connection_changed.emit(True)

            while self.running:

                try:
                    raw_data = self.serial_port.readline()

                    if not raw_data:
                        continue

                    message = raw_data.decode(
                        "utf-8", errors="replace"
                    ).strip()

                    if not message:
                        continue

                    self.raw_received.emit(message)

                    try:
                        data = json.loads(message)

                        if isinstance(data, dict):
                            self.data_received.emit(data)
                        else:
                            self.error_occurred.emit(
                                "收到的数据不是 JSON 对象"
                            )

                    except json.JSONDecodeError:
                        self.error_occurred.emit(
                            "JSON 数据解析失败：" + message
                        )

                except serial.SerialException as e:
                    self.error_occurred.emit(
                        "串口接收异常：" + str(e)
                    )
                    break

        except serial.SerialException as e:
            self.error_occurred.emit(
                "串口打开失败：" + str(e)
            )

        finally:

            self.running = False

            with self.serial_lock:
                if self.serial_port is not None:
                    if self.serial_port.is_open:
                        self.serial_port.close()

                    self.serial_port = None

            self.connection_changed.emit(False)

    def send_json(self, data):
        """
        向 STM32 发送 JSON 数据
        """

        if not isinstance(data, dict):
            self.error_occurred.emit(
                "发送失败：数据必须是字典"
            )
            return False

        try:
            message = json.dumps(
                data,
                ensure_ascii=False
            ) + "\n"

            with self.serial_lock:

                if (
                    self.serial_port is None
                    or not self.serial_port.is_open
                ):
                    self.error_occurred.emit(
                        "发送失败：串口未连接"
                    )
                    return False

                self.serial_port.write(
                    message.encode("utf-8")
                )

            return True

        except (serial.SerialException, OSError) as e:
            self.error_occurred.emit(
                "串口发送失败：" + str(e)
            )
            return False

    def stop(self):

        self.running = False
        self.wait(1500)


class SerialManager:
    """
    串口管理类
    """

    def __init__(self):

        self.worker = None

    @staticmethod
    def get_available_ports():
        """
        获取电脑当前可用串口
        """

        ports = serial.tools.list_ports.comports()

        return [
            {
                "port": port.device,
                "description": port.description
            }
            for port in ports
        ]

    def connect_port(self, port, baudrate=115200):

        if self.worker is not None:
            if self.worker.isRunning():
                return False

        self.worker = SerialWorker(
            port=port,
            baudrate=baudrate
        )

        return True

    def start_connection(self):

        if self.worker is not None:
            if not self.worker.isRunning():
                self.worker.start()
                return True

        return False

    def disconnect_port(self):
        """
        断开串口连接
        """

        if self.worker is not None:

            self.worker.stop()

            self.worker = None

    def send_data(self, data):
        """
        发送数据
        """

        if self.worker is None:
            return False

        if not self.worker.isRunning():
            return False

        return self.worker.send_json(data)

    def is_connected(self):

        return (
            self.worker is not None
            and self.worker.isRunning()
            and self.worker.serial_port is not None
            and self.worker.serial_port.is_open
        )
