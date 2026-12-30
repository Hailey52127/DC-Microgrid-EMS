"""微网智衡上位机主窗口。由项目根目录的 main.py 启动。"""

import math
from collections import deque
import time

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QStackedWidget,
    QGridLayout, QComboBox, QButtonGroup
)
from communication.serial_manager import SerialManager
from interface.history_page import HistoryPage
from PySide6.QtCore import Qt, QTimer, Slot
import pyqtgraph as pg


# 与 STM32 的 JSON 字段一致。顺序同总览页，最后一列为小数位数。
CHANNELS = {
    "pv_power":        ("光伏功率", "W",   "#DA8609", 6),
    "pv_voltage":      ("光伏电压", "V",   "#147D92", 4),
    "pv_current":      ("光伏电流", "A",   "#7856BE", 6),

    "wind_power":      ("风电功率", "W",   "#1677D2", 2),
    "battery_power":   ("储能功率", "W",   "#13865E", 2),
    "load_power":      ("负载功率", "W",   "#D84848", 2),

    "battery_voltage": ("电池电压", "V",   "#7057CA", 2),
    "battery_current": ("电池电流", "A",   "#137C99", 2),
    "battery_soc":     ("电池 SOC", "%",   "#39744C", 0),

    "light":           ("环境光照", "Lux", "#AE6920", 0),
    "temperature":     ("探头温度", "°C",  "#C05232", 4),
}
TIMEOUT_S = 3.0  # 目前 STM32 约每秒发送一次
POWER_KEYS = ("pv_power", "wind_power", "battery_power", "load_power")


def read_value(value):
    """缺失和非法数据保留为空，不能当成零功率。"""
    if isinstance(value, bool):
        return math.nan
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return math.nan
    return number if math.isfinite(number) else math.nan


def display_value(key, value):
    if not math.isfinite(value):
        return "--"
    if abs(value) >= 1e7:
        return f"{value:.2e}"
    return f"{value:.{CHANNELS[key][3]}f}"


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("微网智衡 | 智能能源管理系统")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)

        # 页面名称必须提前定义
        self.page_names = [
            "系统总览",
            "实时监控",
            "功率预测",
            "智能调度",
            "历史数据"
        ]

        # 初始化串口管理器
        self.serial_manager = SerialManager()
        self.max_plot_points = 120
        self.selected_key = "pv_power"
        self.connected = False
        self._closing = False
        self.reset_samples()

        self.setStyleSheet("""
            QMainWindow {
                background-color: #F3F6FA;
            }

            QWidget {
                color: #263445;
                font-family: "Microsoft YaHei";
                font-size: 13px;
            }

            QFrame#Sidebar {
                background-color: #FFFFFF;
                border-right: 1px solid #E5EAF0;
            }

            QFrame#Topbar {
                background-color: #FFFFFF;
                border-bottom: 1px solid #E5EAF0;
            }

            QLabel#Logo {
                color: #1677D2;
                font-size: 23px;
                font-weight: bold;
            }

            QLabel#SystemTitle {
                color: #1D2939;
                font-size: 19px;
                font-weight: bold;
            }

            QLabel#SectionTitle {
                color: #1D2939;
                font-size: 20px;
                font-weight: bold;
            }

            QLabel#SubTitle {
                color: #8492A6;
                font-size: 12px;
            }

            QPushButton#NavButton {
                background-color: transparent;
                color: #526176;
                border: none;
                border-radius: 7px;
                text-align: left;
                padding: 13px 18px;
                font-size: 14px;
            }

            QPushButton#NavButton:hover {
                background-color: #F0F6FD;
                color: #1677D2;
            }

            QPushButton#NavButton:checked {
                background-color: #E8F3FF;
                color: #1677D2;
                font-weight: bold;
                border-left: 3px solid #1677D2;
            }

            QFrame#DataCard {
                background-color: #FFFFFF;
                border: 1px solid #E6EBF2;
                border-radius: 10px;
            }

            QLabel#CardTitle {
                color: #718096;
                font-size: 13px;
            }

            QLabel#CardValue {
                color: #1D2939;
                font-size: 27px;
                font-weight: bold;
            }

            QLabel#CardUnit {
                color: #98A5B5;
                font-size: 12px;
            }

            QFrame#Panel {
                background-color: #FFFFFF;
                border: 1px solid #E6EBF2;
                border-radius: 10px;
            }

            QLabel#Status {
                color: #E69A27;
                font-weight: bold;
            }

            QLabel#Footer {
                color: #8492A6;
                font-size: 11px;
            }
        """)


        self.init_ui()
        # 串口信号只入缓存。GUI 线程每 200 ms 检查状态，有新数据时才重绘。
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh_display)
        self.refresh_timer.start(200)
        self.refresh_display()

    # ==================== 主界面 ====================

    def init_ui(self):

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 左侧导航栏
        self.sidebar = self.create_sidebar()
        main_layout.addWidget(self.sidebar)

        # 右侧内容区域
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # 顶部状态栏
        self.topbar = self.create_topbar()
        right_layout.addWidget(self.topbar)

        # 页面切换区域
        self.stack = QStackedWidget()
        self.stack.addWidget(self.create_dashboard())
        self.stack.addWidget(self.create_monitor())
        for name in self.page_names[2:4]:
            self.stack.addWidget(self.create_placeholder(name))

        self.history = HistoryPage(CHANNELS)
        self.stack.addWidget(self.history)
        right_layout.addWidget(self.stack)

        # 底部状态栏
        footer = self.create_footer()
        right_layout.addWidget(footer)

        main_layout.addWidget(right_widget)

    # ==================== 左侧导航栏 ====================

    def create_sidebar(self):

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(15, 25, 15, 20)
        layout.setSpacing(12)

        logo = QLabel("MICROGRID")
        logo.setObjectName("Logo")
        logo.setAlignment(Qt.AlignCenter)

        subtitle = QLabel("微网智衡能源管理平台")
        subtitle.setObjectName("SubTitle")
        subtitle.setAlignment(Qt.AlignCenter)

        layout.addWidget(logo)
        layout.addWidget(subtitle)
        layout.addSpacing(35)

        menu_title = QLabel("功能导航")
        menu_title.setObjectName("SubTitle")
        layout.addWidget(menu_title)

        self.nav_buttons = []

        for index, name in enumerate(self.page_names):

            button = QPushButton(name)
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.setMinimumHeight(46)

            button.clicked.connect(
                lambda checked=False, i=index: self.switch_page(i)
            )

            layout.addWidget(button)
            self.nav_buttons.append(button)

        self.nav_buttons[0].setChecked(True)

        layout.addStretch()

        version = QLabel("SYSTEM VERSION 1.0")
        version.setObjectName("SubTitle")
        version.setAlignment(Qt.AlignCenter)

        layout.addWidget(version)

        return sidebar

    # ==================== 顶部状态栏 ====================

    def create_topbar(self):

        topbar = QFrame()
        topbar.setObjectName("Topbar")
        topbar.setFixedHeight(75)

        layout = QHBoxLayout(topbar)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(8)

        title = QLabel("智能能源管理系统")
        title.setObjectName("SystemTitle")
        title.setMinimumWidth(title.sizeHint().width())
        layout.addWidget(title)

        layout.addStretch()

        # 串口选择
        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(125)
        self.port_combo.setMaximumWidth(210)
        self.port_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.port_combo.setMinimumContentsLength(15)
        self.port_combo.addItem("选择串口")

        # 刷新串口按钮
        self.refresh_button = QPushButton("刷新")
        self.refresh_button.clicked.connect(
            self.refresh_ports
        )

        # 波特率选择
        self.baud_combo = QComboBox()
        self.baud_combo.addItems([
            "9600",
            "19200",
            "38400",
            "57600",
            "115200"
        ])
        self.baud_combo.setCurrentText("115200")
        self.baud_combo.setMinimumWidth(88)

        # 连接按钮
        self.connect_button = QPushButton("连接")
        self.connect_button.clicked.connect(
            self.connect_serial
        )

        # 断开按钮
        self.disconnect_button = QPushButton("断开")
        self.disconnect_button.clicked.connect(
            self.disconnect_serial
        )
        self.disconnect_button.setEnabled(False)

        for control in (self.refresh_button, self.connect_button, self.disconnect_button):
            control.setFixedWidth(58)
        # 连接状态
        self.connection_label = QLabel("● 未连接")
        self.connection_label.setObjectName("Status")

        layout.addWidget(QLabel("串口："))
        layout.addWidget(self.port_combo)
        layout.addWidget(self.refresh_button)
        layout.addWidget(QLabel("波特率："))
        layout.addWidget(self.baud_combo)
        layout.addWidget(self.connect_button)
        layout.addWidget(self.disconnect_button)
        layout.addWidget(self.connection_label)

        # 初始化扫描串口
        self.refresh_ports()

        return topbar

    # ==================== 系统总览页面 ====================

    def create_dashboard(self):

        page = QWidget()

        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 25, 28, 25)
        layout.setSpacing(20)

        # 页面标题
        title = QLabel("系统总览")
        title.setObjectName("SectionTitle")

        description = QLabel(
            "实时掌握微电网运行状态与能源供需情况"
        )
        description.setObjectName("SubTitle")

        layout.addWidget(title)
        layout.addWidget(description)

        # 第一行：功率数据卡片
        power_grid = QGridLayout()
        power_grid.setSpacing(15)

        self.cards = {}

        card_configs = [(CHANNELS[k][0], k, CHANNELS[k][1]) for k in POWER_KEYS]

        for index, (name, key, unit) in enumerate(card_configs):

            card = self.create_data_card(name, unit)

            power_grid.addWidget(card, 0, index)
            self.cards[key] = card.findChild(
                QLabel, "CardValue"
            )

        layout.addLayout(power_grid)

        # 第二行：电池及环境数据
        state_grid = QGridLayout()
        state_grid.setSpacing(15)

        state_configs = [(v[0], k, v[1]) for k, v in CHANNELS.items() if k not in POWER_KEYS]

        for index, (name, key, unit) in enumerate(state_configs):

            card = self.create_data_card(name, unit)

            state_grid.addWidget(card, 0, index)
            self.cards[key] = card.findChild(
                QLabel, "CardValue"
            )

        layout.addLayout(state_grid)

        # 第三行：实时功率曲线
        chart_panel = QFrame()
        chart_panel.setObjectName("Panel")

        chart_layout = QVBoxLayout(chart_panel)
        chart_layout.setContentsMargins(18, 15, 18, 15)

        chart_title = QLabel("实时功率变化")
        chart_title.setObjectName("CardTitle")

        chart_layout.addWidget(chart_title)

        self.plot_widget = pg.PlotWidget()
        # 添加图例
        self.plot_widget.addLegend(labelTextColor="#42536B")
        self.plot_curves = {
            key: self.plot_widget.plot(
                pen=pg.mkPen(CHANNELS[key][2], width=2),
                name=CHANNELS[key][0], connect="finite"
            )
            for key in POWER_KEYS
        }
        self.plot_widget.setBackground("#FFFFFF")
        self.plot_widget.setLabel("left", "功率", units="W")
        self.plot_widget.setLabel("bottom", "时间", units="s")
        self.plot_widget.showGrid(
            x=True, y=True, alpha=0.2
        )

        self.plot_widget.getAxis("left").setTextPen("#667085")
        self.plot_widget.getAxis("bottom").setTextPen("#667085")

        self.plot_widget.getAxis("left").setPen("#D0D7E2")
        self.plot_widget.getAxis("bottom").setPen("#D0D7E2")

        chart_layout.addWidget(self.plot_widget)

        layout.addWidget(chart_panel, stretch=1)

        return page

    # ==================== 数据卡片 ====================

    def create_data_card(self, title, unit):

        card = QFrame()
        card.setObjectName("DataCard")
        card.setMinimumHeight(115)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")

        value_label = QLabel("--")
        value_label.setObjectName("CardValue")

        unit_label = QLabel(unit)
        unit_label.setObjectName("CardUnit")

        layout.addWidget(title_label)
        layout.addWidget(value_label)
        layout.addWidget(unit_label)

        return card

    # ==================== 实时监控 ====================

    def create_monitor(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(26, 20, 26, 22)
        layout.setSpacing(14)
        header = QHBoxLayout()
        title = QLabel("实时监控")
        title.setObjectName("SectionTitle")
        header.addWidget(title)
        header.addStretch()
        self.stream_status = QLabel()
        header.addWidget(self.stream_status)
        layout.addLayout(header)

        # 只统计本次连接中含有可用测量值的帧。
        strip = QFrame()
        strip.setObjectName("Panel")
        row = QHBoxLayout(strip)
        row.setContentsMargins(20, 11, 20, 11)
        self.metrics = {}
        for key, name in (("count", "有效帧数"), ("rate", "接收频率"),
                          ("last", "最后接收时间"), ("age", "距上次接收")):
            cell = QVBoxLayout()
            cell.setSpacing(3)
            caption = QLabel(name)
            caption.setStyleSheet("color:#617288; font-size:12px")
            label = QLabel("--")
            label.setStyleSheet("color:#223954; font-size:18px; font-weight:bold")
            cell.addWidget(caption)
            cell.addWidget(label)
            self.metrics[key] = label
            row.addLayout(cell, 1)
        self.metrics["rate"].setToolTip("按最近最多 10 个连续接收间隔计算，超时后重新统计")
        layout.addWidget(strip)

        content = QHBoxLayout()
        content.setSpacing(14)
        layout.addLayout(content, 1)
        panel = QFrame()
        panel.setObjectName("Panel")
        panel.setFixedWidth(246)
        column = QVBoxLayout(panel)
        column.setContentsMargins(10, 13, 10, 11)
        column.setSpacing(4)
        captions = QHBoxLayout()
        captions.setContentsMargins(12, 0, 12, 6)
        captions.addWidget(QLabel("监测通道"))
        captions.addStretch()
        captions.addWidget(QLabel("当前值"))
        column.addLayout(captions)
        self.channels = QButtonGroup(self)
        self.channel_values = {}
        for key, (name, unit, color, _) in CHANNELS.items():
            button = QPushButton()
            button.setAccessibleName(name)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(34)
            button.setMaximumHeight(62)
            button.setStyleSheet("""
                QPushButton { border:1px solid transparent; border-radius:6px; background:white; }
                QPushButton:hover { background:#F3F7FC; }
                QPushButton:checked { background:#EAF4FF; border-color:#BDDBF9; }
                QPushButton:focus { border:1px solid #1677D2; }
            """)
            line = QHBoxLayout(button)
            line.setContentsMargins(10, 1, 10, 1)
            mark = QFrame()
            mark.setFixedSize(4, 15)
            mark.setStyleSheet(f"background:{color}; border-radius:2px")
            reading = QLabel("--")
            reading.setStyleSheet("font-weight:bold; color:#203C59")
            for item in (mark, QLabel(name), reading):
                item.setAttribute(Qt.WA_TransparentForMouseEvents)
                if item is reading:
                    line.addStretch()
                line.addWidget(item)
            self.channels.addButton(button)
            self.channel_values[key] = reading
            button.clicked.connect(lambda checked=False, k=key: self.select_channel(k))
            button.setChecked(key == self.selected_key)
            column.addWidget(button, 1)
        content.addWidget(panel)

        trend = QFrame()
        trend.setObjectName("Panel")
        box = QVBoxLayout(trend)
        box.setContentsMargins(18, 14, 18, 16)
        box.setSpacing(9)
        toolbar = QHBoxLayout()
        self.trend_title = QLabel()
        self.trend_title.setStyleSheet("font-size:16px; font-weight:bold; color:#21364D")
        toolbar.addWidget(self.trend_title)
        toolbar.addStretch()
        self.frame_range = QComboBox()
        for n in (30, 60, self.max_plot_points):
            self.frame_range.addItem(f"最近 {n} 帧", n)
        self.frame_range.setCurrentIndex(2)
        self.frame_range.setMinimumWidth(120)
        self.frame_range.setMinimumHeight(29)
        self.frame_range.currentIndexChanged.connect(self.draw_monitor)
        toolbar.addWidget(self.frame_range)
        box.addLayout(toolbar)

        self.trend_stack = QStackedWidget()
        self.empty_trend = QLabel("等待 STM32 发送数据")
        self.empty_trend.setAlignment(Qt.AlignCenter)
        self.empty_trend.setStyleSheet("color:#657890; background:#F7FAFD; border-radius:6px")
        self.trend_stack.addWidget(self.empty_trend)
        self.trend_plot = pg.PlotWidget(background="w")
        self.trend_plot.setMinimumSize(220, 140)
        self.trend_plot.hideButtons()
        self.trend_plot.setMouseEnabled(x=False, y=False)
        self.trend_plot.setMenuEnabled(False)
        self.trend_plot.setLabel("bottom", "距首帧时间", units="s", color="#506279")
        self.trend_plot.showGrid(x=True, y=True, alpha=0.22)
        for axis_name in ("left", "bottom"):
            axis = self.trend_plot.getAxis(axis_name)
            axis.setTextPen("#52667F")
            axis.setPen("#637B96")
            axis.enableAutoSIPrefix(False)
        self.trend_curve = self.trend_plot.plot(connect="finite")
        self.trend_stack.addWidget(self.trend_plot)
        box.addWidget(self.trend_stack, 1)
        stats = QHBoxLayout()
        self.stat_labels = []
        for name in ("最小值", "平均值", "最大值"):
            col = QVBoxLayout()
            col.setSpacing(3)
            caption = QLabel(name)
            caption.setStyleSheet("font-size:12px; color:#617288")
            value = QLabel("--")
            value.setStyleSheet("font-size:16px; font-weight:bold; color:#21364D")
            self.stat_labels.append(value)
            col.addWidget(caption)
            col.addWidget(value)
            stats.addLayout(col, 1)
        box.addLayout(stats)
        content.addWidget(trend, 1)
        self.select_channel(self.selected_key)
        return page

    def select_channel(self, key):
        self.selected_key = key
        name, unit, color, _ = CHANNELS[key]
        self.trend_title.setText(f"{name}趋势  ({unit})")
        self.trend_curve.setPen(pg.mkPen(color, width=2.5))
        self.draw_monitor()

    def draw_monitor(self, *_):
        key = self.selected_key
        limit = self.frame_range.currentData()
        xs = list(self.plot_times)[-limit:]
        ys = list(self.plot_data[key])[-limit:]
        usable = [v for v in ys if math.isfinite(v)]
        self.trend_stack.setCurrentIndex(1 if usable else 0)
        unit = CHANNELS[key][1]
        if not usable:
            self.empty_trend.setText("此范围内暂无该通道数据" if xs else "等待 STM32 发送数据")
            self.trend_curve.clear()
            for label in self.stat_labels:
                label.setText("--")
            return
        self.draw_curve(self.trend_curve, xs, ys, CHANNELS[key][2])
        values = min(usable), sum(usable) / len(usable), max(usable)
        for label, v in zip(self.stat_labels, values):
            label.setText(f"{display_value(key, v)} {unit}")

    @staticmethod
    def draw_curve(curve, xs, ys, color):
        # 恢复接收后留下断点，避免用直线跨过无数据时段。
        if not any(math.isfinite(v) for v in ys):
            curve.clear()
            return
        tx, ty = [], []
        for i, (x, y) in enumerate(zip(xs, ys)):
            if i and x - xs[i - 1] >= TIMEOUT_S:
                tx.append((xs[i - 1] + x) / 2)
                ty.append(math.nan)
            tx.append(x)
            ty.append(y)
        points = len(tx) < 15 or any(not math.isfinite(v) for v in ty)
        curve.setData(tx, ty, connect="finite", symbol="o" if points else None,
                      symbolSize=5, symbolPen=None, symbolBrush=color)

    # ==================== 其他页面 ====================

    def create_placeholder(self, name):

        page = QWidget()

        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 30, 30, 30)

        title = QLabel(name)
        title.setObjectName("SectionTitle")

        info = QLabel("该功能模块将在后续开发阶段实现。")
        info.setObjectName("SubTitle")

        layout.addWidget(title)
        layout.addWidget(info)
        layout.addStretch()

        return page

    # ==================== 底部状态栏 ====================

    def create_footer(self):

        footer = QFrame()
        footer.setFixedHeight(35)
        footer.setObjectName("FooterBar")
        footer.setStyleSheet("""
            QFrame#FooterBar {
                background-color: #FFFFFF;
                border-top: 1px solid #E5EAF0;
            }
        """)

        layout = QHBoxLayout(footer)
        layout.setContentsMargins(20, 0, 20, 0)

        self.footer_comm_status = QLabel("通信状态：等待连接")
        self.footer_comm_status.setObjectName("Footer")

        self.footer_data_status = QLabel("数据状态：暂无数据")
        self.footer_data_status.setObjectName("Footer")

        layout.addWidget(self.footer_comm_status)
        layout.addStretch()
        self.history.status_label = QLabel()
        self.history.status_label.setObjectName("Footer")
        self.history.update_status()
        layout.addWidget(self.history.status_label)
        layout.addStretch()
        layout.addWidget(self.footer_data_status)

        return footer

    # ==================== 页面切换 ====================

    def switch_page(self, index):

        self.stack.setCurrentIndex(index)
        if self.stack.currentWidget() is self.history:
            self.history.query()
        self.dirty = True
        self.refresh_display()

        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)

    # ==================== 串口管理 ====================

    def refresh_ports(self):

        current_port = self.port_combo.currentData()

        self.port_combo.clear()

        ports = SerialManager.get_available_ports()

        if not ports:
            self.port_combo.addItem("未检测到串口")
            return

        for port in ports:
            self.port_combo.addItem(
                f"{port['port']} - {port['description']}",
                port['port']
            )

        # 尽可能保留原来的选择
        index = self.port_combo.findData(current_port)

        if index >= 0:
            self.port_combo.setCurrentIndex(index)

    def connect_serial(self):

        port = self.port_combo.currentData()

        if not port:
            self.connection_label.setText("● 请先选择串口")
            return

        baudrate = int(self.baud_combo.currentText())

        success = self.serial_manager.connect_port(
            port, baudrate
        )

        if success:
            worker = self.serial_manager.worker

            worker.connection_changed.connect(
                self.on_connection_changed
            )

            worker.data_received.connect(
                self.on_data_received
            )

            worker.error_occurred.connect(
                self.on_serial_error
            )
            # 所有信号连接完成后，再启动线程
            if not self.serial_manager.start_connection():
                self.last_error = "接收线程启动失败"
                self.apply_connection(False)
                return
            self.last_error = ""
            self.refresh_button.setEnabled(False)
            self.stream_status.setText("正在连接")
            self.footer_data_status.setText("数据状态：等待连接")

            self.connect_button.setEnabled(False)
            self.port_combo.setEnabled(False)
            self.baud_combo.setEnabled(False)

            self.connection_label.setText("● 正在连接...")

    def disconnect_serial(self):
        self.serial_manager.disconnect_port()
        self.last_error = ""
        self.apply_connection(False)

    @Slot(bool)
    def on_connection_changed(self, connected):
        source = self.sender()
        if source is not None and source is not self.serial_manager.worker:
            return
        self.apply_connection(connected)

    def apply_connection(self, connected):
        self.connected = connected
        self.history.set_connected(connected)
        if connected:
            self.reset_samples()
            self.connected_at = time.monotonic()
        self.connection_label.setText("● 已连接" if connected else "● 未连接")
        color = "#13865E" if connected else "#B26A0A"
        self.connection_label.setStyleSheet(f"color:{color}; font-weight:bold")
        self.footer_comm_status.setText("通信状态：" + ("已连接" if connected else "未连接"))
        for control in (self.connect_button, self.port_combo, self.baud_combo, self.refresh_button):
            control.setEnabled(not connected)
        self.disconnect_button.setEnabled(connected)
        self.dirty = True
        self.refresh_display()

    def reset_samples(self):
        self.plot_times = deque(maxlen=self.max_plot_points)
        self.plot_data = {k: deque(maxlen=self.max_plot_points) for k in CHANNELS}
        self.rate_times = deque(maxlen=11)
        self.frame_count = 0
        self.first_frame = None
        self.last_frame = None
        self.last_time_text = "--"
        self.last_error = ""
        self.missing = 0
        self.dirty = True
        self.live_values = False

    @Slot(dict)
    def on_data_received(self, data):
        if not self.connected or not isinstance(data, dict):
            return
        if self.sender() is not None and self.sender() is not self.serial_manager.worker:
            return
        sample = {
            key: read_value(data.get(key))
            for key in CHANNELS
        }

        if not any(math.isfinite(v) for v in sample.values()):
            self.last_error = "未收到有效测量值"
            return

        # 判断当前采集模式
        required = CHANNELS

        # 光伏独立采集模式
        if "load_v" in data and not any(
                k in data for k in (
                        "wind_power",
                        "battery_power",
                        "load_power"
                )
        ):
            required = (
                "pv_voltage",
                "pv_current",
                "pv_power",
                "light",
                "temperature"
            )

        # 兼容之前的八通道测试程序
        elif "pv_voltage" not in data and "pv_current" not in data:
            required = [
                k for k in CHANNELS
                if k not in ("pv_voltage", "pv_current")
            ]

        missing = sum(
            not math.isfinite(sample[k])
            for k in required
        )
        now = time.monotonic()
        if self.first_frame is None:
            self.first_frame = now
        if self.last_frame is not None and now - self.last_frame >= TIMEOUT_S:
            self.rate_times.clear()
        self.last_frame = now
        self.last_time_text = time.strftime("%H:%M:%S")
        self.rate_times.append(now)
        self.frame_count += 1
        self.history.record(sample)  # 每个有效帧只在这里入库一次
        self.missing = missing
        self.last_error = ""
        self.plot_times.append(now - self.first_frame)
        for key, value in sample.items():
            self.plot_data[key].append(value)
        self.dirty = True

    @Slot(str)
    def on_serial_error(self, error):
        if self.sender() is not None and self.sender() is not self.serial_manager.worker:
            return
        print("串口信息：", error)
        # 下位机启动提示是普通文本，串口模块仍会向控制台报告这一行。
        if error == "JSON 数据解析失败：STM32 USART1 Start!":
            return
        self.last_error = error
        self.refresh_display()

    def refresh_display(self):
        now = time.monotonic()
        age = now - self.last_frame if self.last_frame is not None else None
        stale = self.connected and (
            age >= TIMEOUT_S if age is not None else now - self.connected_at >= TIMEOUT_S
        )
        active = self.connected and age is not None and not stale
        color = "#AC6307"
        if not self.connected and not self.connect_button.isEnabled():
            status = "正在连接"
        elif not self.connected:
            status = "串口异常" if self.last_error else "已断开" if self.frame_count else "未连接"
            if self.frame_count:
                status += " · 曲线保留上次记录"
        elif stale:
            status = f"接收超时 · 已超过 {TIMEOUT_S:g} 秒"
        elif self.last_error:
            status = "数据异常 · 悬停查看详情"
        elif age is None:
            status = "等待首帧"
        elif self.missing:
            status = f"部分数据缺失 · {self.missing} 项"
        else:
            status, color = "正常接收", "#13865E"

        if status != self.stream_status.text():
            self.stream_status.setText(status)
            self.stream_status.setStyleSheet(f"color:{color}; font-weight:bold")
            self.footer_data_status.setText("数据状态：" + status)
        self.stream_status.setToolTip(self.last_error[:160])
        self.footer_data_status.setToolTip(self.last_error[:160])
        rate = "--"
        if active and len(self.rate_times) >= 2:
            span = self.rate_times[-1] - self.rate_times[0]
            if span > 0:
                rate = f"{(len(self.rate_times) - 1) / span:.2f} Hz"
        elif stale:
            rate = "0.00 Hz"
        self.metrics["rate"].setText(rate)
        self.metrics["count"].setText(str(self.frame_count))
        self.metrics["last"].setText(self.last_time_text)
        self.metrics["age"].setText(f"{age:.1f} s" if age is not None and self.connected else "--")

        if not self.dirty and self.live_values == active:
            return
        self.live_values = active
        for key, card in self.cards.items():
            value = self.plot_data[key][-1] if active else math.nan
            text = display_value(key, value)
            card.setText(text)
            self.channel_values[key].setText(f"{text} {CHANNELS[key][1]}")
        if self.stack.currentIndex() == 0:
            for key, curve in self.plot_curves.items():
                self.draw_curve(curve, self.plot_times, self.plot_data[key], CHANNELS[key][2])
        elif self.stack.currentIndex() == 1:
            self.draw_monitor()
        self.dirty = False

    def closeEvent(self, event):
        # 若端口仍在打开，等待工作线程完成初始化后再停止，避免销毁正在运行的线程。
        worker = self.serial_manager.worker
        if worker is not None and worker.isRunning():
            if worker.running:
                worker.stop()
            if worker.isRunning():
                event.ignore()
                if not self._closing:
                    self._closing = True
                    self.setEnabled(False)
                QTimer.singleShot(100, self.close)
                return
        # 在退出前等候已接收的帧和 CSV 导出写完，避免在 GUI 线程阻塞等待磁盘。
        self.history.poll()
        if self.history.writes or self.history.job is not None:
            self.setEnabled(False)
            event.ignore()
            QTimer.singleShot(100, self.close)
            return
        self.history.shutdown()
        self.refresh_timer.stop()
        self.serial_manager.disconnect_port()
        event.accept()
