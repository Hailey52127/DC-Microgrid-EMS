"""历史记录页面。查询、写入各用一个后台线程，Qt 控件只在主线程访问。"""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from uuid import uuid4
import math
import time

from PySide6.QtCore import Qt, QDateTime, QTime, QTimer
from PySide6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QDateTimeEdit, QFileDialog, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView
)
import pyqtgraph as pg

from data.database_manager import (
    DatabaseManager,
    FIELDS as DB_FIELDS,
    SOURCES,
    timestamp_text
)

# 优先显示光伏相关数据
PV_FIELDS = (
    "pv_power",
    "pv_voltage",
    "pv_current",
    "light",
    "temperature"
)

FIELDS = PV_FIELDS + tuple(
    k for k in DB_FIELDS
    if k not in PV_FIELDS
)


class HistoryPage(QWidget):
    def __init__(self, channels):
        super().__init__()
        self.channels = channels
        self.db = None
        self.session = uuid4().hex
        self.writes = deque()
        self.writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sqlite_write")
        self.reader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sqlite_read")
        self.saved = self.failed = 0
        self.job = self.result = None
        self.storage_error = ""
        self.build_ui()
        try:
            self.db = DatabaseManager()
        except Exception as exc:
            self.storage_error = str(exc)
            self.info.setText("数据库打开失败，悬停查看原因")
            self.info.setToolTip(str(exc))
            self.search.setEnabled(False)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(150)

    def build_ui(self):
        channels = self.channels
        self.setObjectName("History")
        self.setStyleSheet("""
            QWidget#History QPushButton, QWidget#History QComboBox,
            QWidget#History QDateTimeEdit {
                background:white; border:1px solid #D6E0EC; border-radius:5px;
                min-height:28px; padding:0 6px; font-size:12px;
            }
            QWidget#History QPushButton:hover {border-color:#1677D2; color:#1677D2}
            QWidget#History QPushButton#Search {background:#166FC4; color:white; padding:0 14px}
            QWidget#History QPushButton:disabled {color:#98A5B5; background:#F1F4F8}
            QWidget#History QTableWidget {background:white; alternate-background-color:#F6F9FD;
                border:0; font-size:12px; selection-background-color:#D7EAFE;
                selection-color:#193F65}
            QWidget#History QHeaderView::section {color:#465E79; border:0;
                background:#EAF1F9; font-size:12px; padding:4px 0}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 15)
        layout.setSpacing(10)
        head = QHBoxLayout()
        title = QLabel("历史数据")
        title.setObjectName("SectionTitle")
        head.addWidget(title)
        head.addStretch()
        head.addWidget(QLabel("新记录类型（连接前选择）"))
        self.mode = QComboBox()
        self.source = QComboBox()
        self.source.addItem("全部类型", None)
        for key, name in SOURCES.items():
            self.mode.addItem(name, key)
            self.source.addItem(name, key)
        self.mode.setToolTip("默认记为测试。接入真实传感器后，请在连接前选择实测。")
        head.addWidget(self.mode)
        self.export = QPushButton("导出 CSV")
        self.export.setEnabled(False)
        self.export.clicked.connect(self.choose_export)
        head.addWidget(self.export)
        layout.addLayout(head)

        filters = QHBoxLayout()
        self.start = QDateTimeEdit()
        self.end = QDateTimeEdit()
        for edit in (self.start, self.end):
            edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
            edit.setCalendarPopup(True)
            edit.setMinimumWidth(176)
        self.today = QPushButton("今天")
        self.search = QPushButton("查询")
        self.search.setObjectName("Search")
        self.set_today()
        self.today.clicked.connect(self.set_today)
        self.search.clicked.connect(self.query)
        self.start.dateTimeChanged.connect(self.invalidate)
        self.end.dateTimeChanged.connect(self.invalidate)
        self.source.currentIndexChanged.connect(self.invalidate)
        for widget in (self.start, QLabel("至"), self.end, self.source, self.today, self.search):
            filters.addWidget(widget)
        filters.addStretch()
        layout.addLayout(filters)

        trend = QFrame()
        trend.setObjectName("Panel")
        plot_layout = QVBoxLayout(trend)
        plot_layout.setContentsMargins(14, 10, 14, 7)
        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("本页趋势"))
        self.channel = QComboBox()
        for k in FIELDS:
            self.channel.addItem(channels[k][0] + " (" + channels[k][1] + ")", k)
        self.channel.currentIndexChanged.connect(self.draw)
        toolbar.addWidget(self.channel)
        toolbar.addStretch()
        self.summary = QLabel("全时段统计  —")
        self.summary.setStyleSheet("color:#355676; font-size:12px")
        toolbar.addWidget(self.summary)
        plot_layout.addLayout(toolbar)
        self.chart = pg.PlotWidget(background="w", axisItems={"bottom": pg.DateAxisItem(orientation="bottom")})
        self.chart.setMinimumHeight(108)
        self.chart.hideButtons()
        self.chart.setMenuEnabled(False)
        self.chart.showGrid(x=True, y=True, alpha=0.2)
        for pos in ("bottom", "left"):
            self.chart.getAxis(pos).setTextPen("#50637B")
            self.chart.getAxis(pos).setPen("#91A7C1")
        self.chart.getAxis("left").enableAutoSIPrefix(False)
        self.curve = self.chart.plot(connect="finite")
        plot_layout.addWidget(self.chart, 1)
        layout.addWidget(trend, 4)

        table_panel = QFrame()
        table_panel.setObjectName("Panel")
        box = QVBoxLayout(table_panel)
        box.setContentsMargins(12, 9, 12, 9)
        self.table = QTableWidget(0, 2 + len(FIELDS))
        self.table.setHorizontalHeaderLabels(["接收时间", "类型"] +
            [channels[k][0] + "\n" + channels[k][1] for k in FIELDS])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(27)
        h = self.table.horizontalHeader()
        h.setMinimumSectionSize(84)
        h.setSectionResizeMode(QHeaderView.Stretch)
        h.setSectionResizeMode(0, QHeaderView.Fixed)
        h.setSectionResizeMode(1, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 175)
        self.table.setColumnWidth(1, 64)
        self.table.setMinimumHeight(123)
        box.addWidget(self.table, 1)
        foot = QHBoxLayout()
        self.info = QLabel("选择时间范围，点击查询")
        self.info.setStyleSheet("color:#486584; font-size:12px")
        self.page_label = QLabel("0 / 0")
        self.prev = QPushButton("上一页")
        self.next = QPushButton("下一页")
        self.prev.clicked.connect(lambda: self.load(self.result["page"] - 1))
        self.next.clicked.connect(lambda: self.load(self.result["page"] + 1))
        self.prev.setEnabled(False)
        self.next.setEnabled(False)
        foot.addWidget(self.info, 1)
        for item in (self.prev, self.page_label, self.next):
            foot.addWidget(item)
        box.addLayout(foot)
        layout.addWidget(table_panel, 5)

    def set_today(self):
        now = QDateTime.currentDateTime()
        self.start.setDateTime(QDateTime(now.date(), QTime(0, 0, 0)))
        self.end.setDateTime(QDateTime(now.date(), QTime(23, 59, 59)))

    def invalidate(self, *_):
        self.result = None
        self.table.setRowCount(0)
        self.curve.clear()
        self.summary.setText("全时段统计  —")
        self.page_label.setText("0 / 0")
        for widget in (self.prev, self.next, self.export):
            widget.setEnabled(False)
        self.info.setText("条件已更改，请点击查询" if self.db else "数据库打开失败")

    def set_connected(self, connected):
        self.mode.setEnabled(not connected)
        if connected:
            self.session = uuid4().hex

    def record(self, sample):
        if self.db is None or len(self.writes) >= 2048:
            self.failed += 1
            if self.db is not None:
                self.storage_error = "写入队列已满"
            return
        # 在接收时记时，避免磁盘写入延迟造成采样时间偏移。
        millis = time.time_ns() // 1_000_000
        self.writes.append(self.writer.submit(self.db.save_record, dict(sample),
                            millis, self.mode.currentData(), self.session))

    def update_status(self):
        if not hasattr(self, "status_label"):
            return
        label = self.status_label
        text = f"{self.mode.currentText()} · 本次启动已保存 {self.saved} 帧"
        if self.db is None:
            text = "数据库打开失败"
        if self.failed:
            text += f" · 未保存 {self.failed} 帧"
        label.setText(text)
        label.setToolTip(self.storage_error or (str(self.db.path) if self.db else "数据库不可用"))
        label.setStyleSheet("color:#B74425" if self.storage_error else "color:#416887")

    def query(self):
        if self.job is not None or self.db is None:
            return
        self.invalidate()
        self.range_args = (self.start.dateTime().toMSecsSinceEpoch(),
                           self.end.dateTime().toMSecsSinceEpoch() + 1000,
                           self.source.currentData())
        if self.range_args[0] >= self.range_args[1]:
            self.info.setText("起始时间不能晚于结束时间")
            return
        self.load(0)

    def load(self, page):
        snapshot = self.result["snapshot"] if self.result else None
        self.run_job("查询", self.db.query, *self.range_args, snapshot, page)

    def choose_export(self):
        if not self.result or self.job is not None:
            return
        name = datetime.now().strftime("microgrid_%Y%m%d_%H%M%S.csv")
        filename, _ = QFileDialog.getSaveFileName(self, "导出全部查询结果", name,
                          "CSV (*.csv)", options=QFileDialog.DontConfirmOverwrite)
        if filename:
            if not filename.lower().endswith(".csv"):
                filename += ".csv"
            if Path(filename).exists():
                self.info.setText("文件已存在，请换一个文件名")
                return
            self.run_job("导出", self.db.export_csv, filename, *self.range_args,
                         self.result["snapshot"])

    def run_job(self, kind, fn, *args):
        self.job_kind = kind
        self.info.setText(f"正在{kind}…")
        for w in (self.start,self.end,self.source,self.today,self.search,self.prev,self.next,self.export):
            w.setEnabled(False)
        self.job = self.reader.submit(fn, *args)

    def poll(self):
        while self.writes and self.writes[0].done():
            try:
                self.writes.popleft().result()
                self.saved += 1
            except Exception as exc:
                self.failed += 1
                self.storage_error = str(exc)
                print("数据库写入失败", exc)
        self.update_status()
        if self.job is None or not self.job.done():
            return
        job, self.job = self.job, None
        for widget in (self.start,self.end,self.source,self.today,self.search):
            widget.setEnabled(True)
        try:
            answer = job.result()
            if self.job_kind == "查询":
                self.result = answer
                self.show_rows()
            else:
                self.info.setText(f"已导出全部 {answer} 条记录")
        except Exception as exc:
            self.info.setText(f"{self.job_kind}失败，悬停查看原因")
            self.info.setToolTip(str(exc))
            print("历史数据处理失败", exc)
        if self.result:
            r = self.result
            self.prev.setEnabled(r["page"] > 0)
            self.next.setEnabled((r["page"] + 1) * r["size"] < r["count"])
            self.export.setEnabled(bool(r["count"]))

    def show_rows(self):
        r = self.result
        pages = (r["count"] + r["size"] - 1) // r["size"]
        self.page_label.setText(f'{r["page"] + 1 if pages else 0} / {pages}')
        self.info.setText(f'共 {r["count"]} 条 · 最新在前，点击查询刷新' if pages else "该时段暂无记录")
        self.table.setRowCount(len(r["rows"]))
        for i, row in enumerate(r["rows"]):
            values = [timestamp_text(row["received_ms"]), SOURCES[row["source"]]]
            for k in FIELDS:
                v = row[k]
                values.append("--" if v is None else f"{v:.{self.channels[k][3]}f}")
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, col, cell)
        self.table.scrollToTop()
        self.draw()

    def draw(self, *_):
        if not self.result:
            return
        key = self.channel.currentData()
        _, unit, color, digits = self.channels[key]
        lo, mean, hi, count = self.result["stats"][key]
        if count:
            text = (
                f"所选时段   "
                f"最小 {lo:.{digits}f}    "
                f"平均 {mean:.{digits}f}    "
                f"最大 {hi:.{digits}f} {unit}"
            )
        else:
            text = "所选时段无该通道数据"
        self.summary.setText(text)
        xs, ys = [], []
        previous = None
        for row in reversed(self.result["rows"]):
            x = row["received_ms"] / 1000
            if previous and (previous["session_id"] != row["session_id"] or x-xs[-1] >= 3):
                xs.append(x)
                ys.append(math.nan)
            xs.append(x)
            ys.append(math.nan if row[key] is None else row[key])
            previous = row
        if any(math.isfinite(y) for y in ys):
            self.curve.setData(xs, ys, pen=pg.mkPen(color, width=2),
                connect="finite", symbol="o", symbolSize=5, symbolPen=None, symbolBrush=color)
            self.chart.enableAutoRange()
        else:
            self.curve.clear()

    def shutdown(self):
        self.timer.stop()
        self.writer.shutdown(wait=True)
        self.reader.shutdown(wait=True)
        self.poll()
