"""单独运行，先关闭原上位机和串口助手。"""
import re
import time
import serial

PORT = "COM6"
PATTERN = re.compile(r"INA226 ADDR=0x40 RAW=(\d+) VBUS=(\d+\.\d+) V")


def monitor(port):
    readings = []
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        line = port.readline().decode("ascii", errors="replace").strip()
        if not line:
            continue
        print(line)
        if line.startswith("INA226 OK "):
            print("当前仍为 ID 检测程序，请下载电压测试版 main.c 对应的固件。")
            return
        match = PATTERN.fullmatch(line)
        if not match:
            readings.clear()
            continue
        raw = int(match[1])
        if raw > 32767 or abs(raw * 0.00125 - float(match[2])) > 0.000001:
            print("原始值与电压不符，请核对串口数据。")
            readings.clear()
            continue
        readings.append(raw * 0.00125)
        if len(readings) == 5:
            print(f"连续 5 次平均值 {sum(readings) / 5:.4f} V，"
                  f"范围 {min(readings):.4f} 至 {max(readings):.4f} V。")
            print("请与万用表在 VBS 对 GND 的读数比较。")
            return
    print("未连续收到 5 组电压数据，请保留上方输出。")


if __name__ == "__main__":
    try:
        with serial.Serial(PORT, 115200, timeout=0.4) as stream:
            print(f"监听 {PORT}，115200，最多 15 秒。")
            monitor(stream)
    except (serial.SerialException, OSError) as err:
        print("串口异常，请检查端口号和占用情况。", err)
