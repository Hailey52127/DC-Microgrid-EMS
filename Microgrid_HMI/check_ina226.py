"""在 PyCharm 直接运行。先断开上位机，按实际串口修改 PORT。"""
import time
import serial

PORT = "COM6"


def main():
    count = 0
    try:
        with serial.Serial(PORT, 115200, timeout=0.4) as stream:
            print(f"正在监听 {PORT}，请在 15 秒内观察输出，必要时按一下 STM32 复位键。")
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                line = stream.readline().decode("ascii", errors="replace").strip()
                if not line:
                    continue
                print(line)
                if line.startswith("INA226 OK "):
                    count += 1
                    if count == 3:
                        print("连续三次识别成功，已释放串口。")
                        return
                else:
                    count = 0
            print("未连续识别三次。请检查输出、接线、端口和固件。")
    except (serial.SerialException, OSError) as exc:
        print("串口打开或读取失败，请检查端口号并关闭其他占用串口的软件。", exc)


if __name__ == "__main__":
    main()
