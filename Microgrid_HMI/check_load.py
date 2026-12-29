import json
import math
import time

from statistics import mean

import serial


# ==================== 参数配置 ====================

PORT = "COM6"

BAUDRATE = 115200

# 外接负载电阻，单位Ω
LOAD_OHM = 212.0


# ==================== 数据监测 ====================

def monitor(stream):

    rows = []

    # 最长测试时间15秒
    deadline = time.monotonic() + 15

    while time.monotonic() < deadline:

        line = stream.readline().decode(
            "ascii",
            errors="replace"
        ).strip()

        if not line:
            continue

        # 检查是否仍在使用旧版测试程序
        if line.startswith("INA226 "):
            print("收到旧测试固件的输出，请重新编译并烧录。")
            return

        try:

            # 解析JSON
            data = json.loads(line)

            if not isinstance(data, dict):
                raise ValueError()

            # 检测STM32返回的异常
            if "error" in data:

                print("固件报告异常：", data)

                if (
                    data.get("code") == -6
                    or data["error"] == "OUT_OF_TEST_RANGE"
                ):
                    print("读数超出测试范围，请断电检查接线。")
                    return

                rows.clear()
                continue

            # 读取测量数据
            v = float(data["load_v"])
            a = float(data["load_i"])
            w = float(data["load_power"])
            uv = float(data["shunt_uv"])
            r = float(data["r_mohm"])

            # 检查数据有效性
            if not all(
                math.isfinite(x)
                for x in (v, a, w, uv, r)
            ):
                raise ValueError()

        except (
            KeyError,
            TypeError,
            ValueError,
            OverflowError
        ):

            print("收到无效数据：", line[:120])

            rows.clear()
            continue

        # ==================== 实时数据显示 ====================

        print(
            f"负载电压：{v:.4f} V    "
            f"负载电流：{a * 1000:.3f} mA    "
            f"负载功率：{w * 1000:.3f} mW    "
            f"分流压差：{uv / 1000:.3f} mV"
        )

        # 针对3.3V、220Ω负载的异常提示
        if abs(a) > 0.025 or v > 3.6:

            print("测量值超出本次测试预期。")
            print("请断电检查电阻、接线及采样电阻阻值。")

            return

        # 保存本次测量数据
        rows.append((v, a, w))

        # ==================== 数据统计 ====================

        if len(rows) == 5:

            v, a, w = (
                mean(xs)
                for xs in zip(*rows)
            )

            print("\n========== 测量结果 ==========")

            print(f"平均电压：{v:.4f} V")
            print(f"平均电流：{a * 1000:.3f} mA")
            print(f"平均功率：{w * 1000:.3f} mW")

            print(f"采样电阻：{r:g} mΩ")

            # ==================== 异常判断 ====================

            if v < 0.1:

                print("VBS电压过低，请检查电源及接线。")

            elif a < -0.0005:

                print("电流方向异常，请断电检查IN+和IN-。")

            elif abs(a) < 0.0005:

                print("电流接近零，请检查负载是否接通。")
                print("检查VBS是否仍然直接连接3.3V。")

            else:

                # 理论电流
                theoretical_current = v / LOAD_OHM

                # 理论功率
                theoretical_power = v * v / LOAD_OHM

                # 根据测量值反推负载电阻
                calculated_resistance = v / a

                print("\n========== 理论计算 ==========")

                print(
                    f"理论电流："
                    f"{theoretical_current * 1000:.3f} mA"
                )

                print(
                    f"理论功率："
                    f"{theoretical_power * 1000:.3f} mW"
                )

                print(
                    f"反推负载电阻："
                    f"{calculated_resistance:.2f} Ω"
                )

                print("\n测试完成，串口即将释放。")

            return

    print("未收到连续5组有效数据，请检查串口及接线。")


# ==================== 主程序 ====================

if __name__ == "__main__":

    try:

        with serial.Serial(
            PORT,
            BAUDRATE,
            timeout=0.4
        ) as stream:

            print(f"正在监听 {PORT}")
            print(f"波特率：{BAUDRATE}")
            print("准备采集5组数据...\n")

            monitor(stream)

    except (serial.SerialException, OSError) as exc:

        print("串口异常：", exc)
        print("请检查串口号以及是否被其他程序占用。")