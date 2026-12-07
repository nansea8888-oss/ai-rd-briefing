"""数据层：数据库路径解析、建表、增删改查。

职责边界（SPEC v0.2 §2.1）：
- 本模块是**唯一**出现数据库语句（结构化查询）的模块；
- 不导入任何界面库，不生成 CSV。

十进制字段（SPEC v0.2 §4.2 / R02）：
- weight_jin / unit_price / freight 全部 TEXT 存十进制原文；
- 本模块**不做任何算术**，也不做类型转换；算术全部在 logic.py 用 Decimal 完成。
"""

import os
import sqlite3
from datetime import datetime

DEFAULT_DB_NAME = "ginger_ledger.db"
ENV_DB = "GINGER_DB"
CREATED_AT_FMT = "%Y-%m-%d %H:%M:%S"

SCHEMA = (
    """    CREATE TABLE IF NOT EXISTS purchases (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        buy_date    TEXT NOT NULL,
        supplier    TEXT NOT NULL,
        variety     TEXT NOT NULL,
        weight_jin  TEXT NOT NULL,
        unit_price  TEXT NOT NULL,
        freight     TEXT NOT NULL DEFAULT '0',
        note        TEXT,
        created_at  TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_buy_date ON purchases(buy_date)",
    "CREATE INDEX IF NOT EXISTS idx_supplier ON purchases(supplier)",
)

COLUMNS = (
    "id",
    "buy_date",
    "supplier",
    "variety",
    "weight_jin",
    "unit_price",
    "freight",
    "note",
    "created_at",
)

COLUMN_SQL = ", ".join(COLUMNS)


class LedgerError(Exception):
    """数据层异常基类。"""


class DbPathError(LedgerError):
    """路径/目录问题（目录不存在、路径非法）。"""


class DbWriteError(LedgerError):
    """数据库不可写（只读、占用、权限）。"""


class DbInitError(LedgerError):
    """建表/索引初始化失败。"""


# --------------------------------------------------------------------------
# 路径（SPEC v0.2 §4.1 / R03）
# --------------------------------------------------------------------------
def program_dir():
    """程序目录 = main.py 所在目录（本包的目录），不是当前工作目录。"""
    return os.path.dirname(os.path.abspath(__file__))


def default_db_path():
    return os.path.join(program_dir(), DEFAULT_DB_NAME)


def resolve_db_path(environ=None, cwd=None):
    """按 SPEC §4.1 决定数据库绝对路径。

    - 环境变量有值且绝对 → 直接用；
    - 环境变量有值且相对 → 相对当前工作目录解析为绝对；
    - 无 → <程序目录>/ginger_ledger.db。
    """
    env = os.environ if environ is None else environ
    base_cwd = os.path.abspath(cwd if cwd is not None else os.getcwd())
    raw = env.get(ENV_DB)
    raw = "" if raw is None else str(raw).strip()
    if not raw:
        return os.path.normpath(default_db_path())
    if os.path.isabs(raw):
        return os.path.normpath(raw)
    return os.path.normpath(os.path.join(base_cwd, raw))


def connect(db_path):
    """打开连接并建表。所有失败都抛本层异常，绝不静默换位置、不自动删库。"""
    parent = os.path.dirname(os.path.abspath(db_path)) or "."
    if not os.path.isdir(parent):
        raise DbPathError("数据库目录不存在：%s" % parent)
    if os.path.isdir(db_path):
        raise DbPathError("数据库路径是一个目录，不是文件：%s" % db_path)

    try:
        conn = sqlite3.connect(db_path)
    except Exception as exc:  # noqa: BLE001 - 任何底层错误都转成契约里的提示
        raise DbWriteError("无法写入数据库：%s。原因：%s" % (db_path, exc))

    conn.row_factory = sqlite3.Row
    try:
        # 先确认这是不是一个能读的数据库文件（文件损坏在这里暴露）。
        conn.execute("PRAGMA schema_version").fetchone()
    except Exception as exc:  # noqa: BLE001
        try:
            conn.close()
        finally:
            raise DbInitError("数据库初始化失败：%s" % exc)

    try:
        # 写探针：真正写一次再回滚。只读文件/被占用会在这里暴露，
        # 而不是等到用户点保存才报错。
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS _write_probe (probe INTEGER)")
        conn.rollback()
    except Exception as exc:  # noqa: BLE001
        try:
            conn.close()
        finally:
            raise DbWriteError("无法写入数据库：%s。原因：%s" % (db_path, exc))

    try:
        for statement in SCHEMA:
            conn.execute(statement)
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        try:
            conn.close()
        finally:
            raise DbInitError("数据库初始化失败：%s" % (exc))
    return conn


# --------------------------------------------------------------------------
# 增删查
# --------------------------------------------------------------------------
def add_purchase(
    conn,
    buy_date,
    supplier,
    variety,
    weight_raw,
    unit_price_raw,
    freight_raw,
    note=None,
    created_at=None,
):
    """插入一笔。十进制字段原样按字符串写入 TEXT，不做格式化。"""
    stamp = created_at or datetime.now().strftime(CREATED_AT_FMT)
    cursor = conn.execute(
        "INSERT INTO purchases (buy_date, supplier, variety, weight_jin,"
        " unit_price, freight, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (buy_date, supplier, variety, weight_raw, unit_price_raw, freight_raw, note, stamp),
    )
    conn.commit()
    return cursor.lastrowid


def _filters(start_date=None, end_date=None, supplier=None, variety=None):
    clauses = []
    params = []
    if start_date:
        clauses.append("buy_date >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("buy_date <= ?")
        params.append(end_date)
    if supplier:
        clauses.append("supplier = ?")
        params.append(supplier)
    if variety:
        clauses.append("variety = ?")
        params.append(variety)
    return clauses, params


def list_purchases(conn, start_date=None, end_date=None, supplier=None, variety=None):
    """列表：日期倒序，同日期按 id 倒序。筛选条件之间是 AND。"""
    clauses, params = _filters(start_date, end_date, supplier, variety)
    sql = "SELECT %s FROM purchases" % COLUMN_SQL
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY buy_date DESC, id DESC"
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def get_purchase(conn, purchase_id):
    row = conn.execute(
        "SELECT %s FROM purchases WHERE id = ?" % COLUMN_SQL, (purchase_id,)
    ).fetchone()
    return dict(row) if row is not None else None


def delete_purchase(conn, purchase_id):
    cursor = conn.execute("DELETE FROM purchases WHERE id = ?", (purchase_id,))
    conn.commit()
    return cursor.rowcount


def distinct_suppliers(conn):
    rows = conn.execute(
        "SELECT DISTINCT supplier FROM purchases ORDER BY supplier"
    ).fetchall()
    return [row["supplier"] for row in rows]


def distinct_varieties(conn):
    rows = conn.execute(
        "SELECT DISTINCT variety FROM purchases ORDER BY variety"
    ).fetchall()
    return [row["variety"] for row in rows]


def count_purchases(conn):
    return conn.execute("SELECT COUNT(*) FROM purchases").fetchone()[0]


def table_info(conn):
    """表结构原始信息（用于取证：确认十进制列是 TEXT）。"""
    return [dict(row) for row in conn.execute("PRAGMA table_info(purchases)").fetchall()]


def raw_rows(conn):
    """未加工的原始查询结果（用于取证：证明库里存的是字符串原文）。"""
    return [
        tuple(row)
        for row in conn.execute(
            "SELECT id, buy_date, supplier, variety, weight_jin, unit_price, freight,"
            " note, created_at, typeof(weight_jin) FROM purchases ORDER BY id"
        ).fetchall()
    ]


def close(conn):
    try:
        conn.close()
    except Exception:  # noqa: BLE001
        pass
