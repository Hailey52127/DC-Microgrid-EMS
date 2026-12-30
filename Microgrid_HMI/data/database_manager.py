"""微网智衡的 SQLite 存储。单独运行本文件只建表并显示记录数，不插入测试值。"""
import csv
import math
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().with_name("microgrid.db")
FIELDS = (
    "pv_power",
    "wind_power",
    "battery_power",
    "load_power",
    "battery_voltage",
    "battery_current",
    "battery_soc",
    "light",
    "pv_voltage",
    "pv_current",
    "temperature"
)
SOURCES = {"test": "测试", "sensor": "实测"}
COLUMNS = ", ".join(FIELDS)


def timestamp_text(ms):
    seconds, rest = divmod(ms, 1000)
    return datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M:%S") + f".{rest:03d}"


def _number(v):
    if isinstance(v, bool):
        return None
    try:
        n = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return n if math.isfinite(n) else None


class DatabaseManager:
    """方法各自打开、关闭连接，可由不同线程调用。时间戳为接收时的 Unix 毫秒。"""

    def __init__(self, path=DEFAULT_PATH):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._open()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS telemetry (
                    id INTEGER PRIMARY KEY,
                    received_ms INTEGER NOT NULL,
                    source TEXT NOT NULL CHECK(source IN ('test','sensor')),
                    session_id TEXT NOT NULL,
                    pv_power REAL, wind_power REAL, battery_power REAL, load_power REAL,
                    battery_voltage REAL, battery_current REAL, battery_soc REAL, light REAL
                )
            """)
            # 获取已有数据库字段
            cols = {
                row[1]
                for row in db.execute(
                    "PRAGMA table_info(telemetry)"
                )
            }

            # 检查需要增加的字段
            missing = [
                k for k in (
                    "pv_voltage",
                    "pv_current",
                    "temperature"
                )
                if k not in cols
            ]

            # 升级前自动备份已有数据
            if missing and db.execute(
                "SELECT 1 FROM telemetry LIMIT 1"
            ).fetchone():

                backup = self.path.with_name(
                    f"{self.path.stem}_before_pv_{time.time_ns()}.db"
                )

                with closing(sqlite3.connect(backup)) as dst:
                    db.backup(dst)

            # 增加缺失字段
            db.execute("BEGIN IMMEDIATE")

            for key in missing:
                db.execute(
                    f"ALTER TABLE telemetry ADD COLUMN {key} REAL"
                )
            db.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_date ON telemetry(received_ms,id)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_source ON telemetry(source,received_ms,id)")
            db.execute(f"SELECT id, received_ms, source, session_id, {COLUMNS} FROM telemetry LIMIT 0")

    def _open(self):
        return sqlite3.connect(str(self.path), timeout=2.0)

    def save_record(self, sample, received_ms=None, source="test", session_id="manual"):
        """至少有一个有效字段才存一行。相同测量值可来自连续多帧，逐帧保留。"""
        if source not in SOURCES:
            raise ValueError("无效的数据来源")
        values = [_number(sample.get(field)) for field in FIELDS]
        if all(v is None for v in values):
            raise ValueError("没有可用的测量值")
        if received_ms is None:
            received_ms = time.time_ns() // 1_000_000
        with closing(self._open()) as db, db:
            cur = db.execute(
                f"INSERT INTO telemetry(received_ms,source,session_id,{COLUMNS}) "
                f"VALUES({','.join('?' for _ in range(3 + len(FIELDS)))})",
                (int(received_ms), source, session_id, *values))
            return cur.lastrowid

    @staticmethod
    def _filter(start_ms, end_ms, source, snapshot):
        if start_ms >= end_ms:
            raise ValueError("起始时间不能晚于结束时间")
        # 左闭右开。界面将结束时刻加一秒，使用户选中的最后一秒完整计入。
        sql = "received_ms >= ? AND received_ms < ? AND id <= ?"
        args = [start_ms, end_ms, snapshot]
        if source is not None:
            if source not in SOURCES:
                raise ValueError("无效的数据来源")
            sql += " AND source = ?"
            args.append(source)
        return sql, args

    def query(self, start_ms, end_ms, source=None, snapshot=None, page=0, size=100):
        """按时间倒序分页。翻页和导出时沿用 snapshot，避免后续写入打乱结果。"""
        if page < 0 or not 1 <= size <= 1000:
            raise ValueError("分页参数不正确")
        with closing(self._open()) as db:
            db.row_factory = sqlite3.Row
            if snapshot is None:
                snapshot = db.execute("SELECT IFNULL(MAX(id),0) FROM telemetry").fetchone()[0]
            where, args = self._filter(start_ms, end_ms, source, snapshot)
            metrics = ", ".join(f"MIN({k}),AVG({k}),MAX({k}),COUNT({k})" for k in FIELDS)
            summary = db.execute(
                f"SELECT COUNT(*), {metrics} FROM telemetry WHERE {where}", args
            ).fetchone()
            stats = {k: tuple(summary[1+i*4:5+i*4]) for i,k in enumerate(FIELDS)}
            rows = db.execute(
                f"SELECT id,received_ms,source,session_id,{COLUMNS} FROM telemetry "
                f"WHERE {where} ORDER BY received_ms DESC,id DESC LIMIT ? OFFSET ?",
                (*args, size, page * size))
            return dict(snapshot=snapshot, count=summary[0], stats=stats,
                        rows=[dict(r) for r in rows], page=page, size=size)

    def export_csv(self, filename, start_ms, end_ms, source, snapshot):
        """按采集时间正序流式导出全部查询结果，拒绝覆盖已有文件。"""
        path = Path(filename)
        if path.suffix.lower() != ".csv":
            raise ValueError("导出文件必须使用 .csv 后缀")
        where, args = self._filter(start_ms, end_ms, source, snapshot)
        n = 0
        with closing(self._open()) as db:
            rows = db.execute(
                f"SELECT received_ms,source,session_id,{COLUMNS} FROM telemetry "
                f"WHERE {where} ORDER BY received_ms,id", args)
            stream = path.open("x", encoding="utf-8-sig", newline="")
            try:
                with stream:
                    writer = csv.writer(stream)
                    writer.writerow(("local_time", "received_ms", "source", "session_id", *FIELDS))
                    for row in rows:
                        writer.writerow((timestamp_text(row[0]), *row))
                        n += 1
            except Exception:
                path.unlink(missing_ok=True)
                raise
        return n

    def count(self):
        with closing(self._open()) as db:
            return db.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]


if __name__ == "__main__":
    manager = DatabaseManager()
    print("数据库已就绪", manager.path)
    print("当前记录数", manager.count())
