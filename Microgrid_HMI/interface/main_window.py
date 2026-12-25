
import sys

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QStackedWidget,
    QGridLayout, QSizePolicy, QComboBox
)
from communication.serial_manager import SerialManager
from PySide6.QtCore import Qt
import pyqtgraph as pg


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



        for name in self.page_names[1:]:
            self.stack.addWidget(self.create_placeholder(name))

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
        layout.setContentsMargins(25, 0, 25, 0)
        layout.setSpacing(12)

        title = QLabel("智能能源管理系统")
        title.setObjectName("SystemTitle")
        layout.addWidget(title)

        layout.addStretch()

        # 串口选择
        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(125)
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
        self.baud_combo.setMinimumWidth(100)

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

        card_configs = [
            ("光伏功率", "pv_power", "W"),
            ("风电功率", "wind_power", "W"),
            ("储能功率", "battery_power", "W"),
            ("负载功率", "load_power", "W"),
        ]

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

        state_configs = [
            ("电池电压", "battery_voltage", "V"),
            ("电池电流", "battery_current", "A"),
            ("电池 SOC", "battery_soc", "%"),
            ("环境光照", "light", "Lux"),
        ]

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
        footer.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border-top: 1px solid #E5EAF0;
            }
        """)

        layout = QHBoxLayout(footer)
        layout.setContentsMargins(20, 0, 20, 0)

        status = QLabel("通信状态：等待连接")
        status.setObjectName("Footer")

        data_status = QLabel("数据状态：暂无数据")
        data_status.setObjectName("Footer")

        layout.addWidget(status)
        layout.addStretch()
        layout.addWidget(data_status)

        return footer

    # ==================== 页面切换 ====================

    def switch_page(self, index):

        self.stack.setCurrentIndex(index)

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
            self.serial_manager.start_connection()

            self.connect_button.setEnabled(False)
            self.port_combo.setEnabled(False)
            self.baud_combo.setEnabled(False)

            self.connection_label.setText("● 正在连接...")

    def disconnect_serial(self):

        self.serial_manager.disconnect_port()

        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)

        self.port_combo.setEnabled(True)
        self.baud_combo.setEnabled(True)

        self.connection_label.setText("● 未连接")

    def on_connection_changed(self, connected):

        if connected:

            self.connection_label.setText("● 已连接")
            self.connection_label.setStyleSheet(
                "color: #16A36A; font-weight: bold;"
            )

            self.connect_button.setEnabled(False)
            self.disconnect_button.setEnabled(True)

        else:

            self.connection_label.setText("● 未连接")
            self.connection_label.setStyleSheet(
                "color: #E69A27; font-weight: bold;"
            )

            self.connect_button.setEnabled(True)
            self.disconnect_button.setEnabled(False)

            self.port_combo.setEnabled(True)
            self.baud_combo.setEnabled(True)

    def on_data_received(self, data):

        # 暂时打印接收到的数据
        print("STM32数据：", data)

    def on_serial_error(self, error):

        print("串口信息：", error)

