import json
import math
import time

import serial


# ==================== 串口配置 ====================

PORT = "COM6"

BAUD = 115200

KEYS = (
    "pv_voltage",
    "pv_current",
    "pv_power",
    "load_v"
)


# ==================== 数据采集 ====================

def monitor(port):

    group = []

    last = time.monotonic()

    while True:

        raw = port.readline()

        if not raw:

            if time.monotonic() - last > 4:

                print("没有收到数据，请检查串口号、供电和固件。")

                last = time.monotonic()

                group.clear()

            continue

        last = time.monotonic()

        try:

            data = json.loads(raw)

            if not isinstance(data, dict):
                raise ValueError

            # 检查传感器异常

            if "error" in data:

                print("INA226 报错", data)

                group.clear()

                continue

            # 提取光伏数据

            v, i, p, load = (
                float(data[k]) for k in KEYS
            )

            if not all(
                map(math.isfinite, (v, i, p, load))
            ):
                raise ValueError

        except (
            ValueError,
            KeyError,
            TypeError,
            OverflowError
        ):

            print(
                "无法识别该帧",
                raw.decode(errors="replace").strip()
            )

            group.clear()

            continue

        # ==================== 实时显示 ====================

        print(
            f"光伏电压: {v:.4f} V    "
            f"光伏电流: {i * 1000:.3f} mA    "
            f"光伏功率: {p * 1000:.3f} mW    "
            f"负载电压: {load:.4f} V"
        )

        group.append((v, i, p, load))

        # ==================== 平均值计算 ====================

        if len(group) == 5:

            av, ai, ap, al = (
                sum(col) / 5 for col in zip(*group)
            )

            print()
            print("========== 光伏测量结果 ==========")

            print(f"平均电压: {av:.4f} V")

            print(f"平均电流: {ai * 1000:.3f} mA")

            print(f"平均功率: {ap * 1000:.3f} mW")

            # 电流大于1mA时估算负载电阻

            if ai > 0.001:

                resistance = al / ai

                print(f"估算负载电阻: {resistance:.2f} Ω")

            print("==================================")
            print()

            group.clear()


# ==================== 主程序 ====================

if __name__ == "__main__":

    try:

        with serial.Serial(
            PORT,
            BAUD,
            timeout=0.5
        ) as port:

            print("========== 光伏发电测试 ==========")

            print(f"串口: {PORT}")

            print(f"波特率: {BAUD}")

            print("正在采集光伏发电数据...")

            print("按 Ctrl+C 停止测试")

            print()

            monitor(port)

    except KeyboardInterrupt:

        print("测试结束，已释放串口。")

    except serial.SerialException as exc:

        print("串口异常", exc)