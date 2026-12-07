"""数据层自测：A01 A02 A03 C01 C02 D01 D02 E01 E02 E03（共 10 条）。

运行：python tests/test_data.py
全部 PASS 退出码 0，任一条 FAIL 退出码 1。
"""

import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import textwrap
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ginger_ledger import data, logic  # noqa: E402

WORK = os.path.join(ROOT, "_过程", "evidence", "tmp")
RESULTS = []


# --------------------------------------------------------------------------
# 小工具
# --------------------------------------------------------------------------
def report(code, ok, title, detail=None):
    RESULTS.append((code, ok))
    print("[%s] %s  %s" % (code, "PASS" if ok else "FAIL", title))
    for line in detail or []:
        print("          " + line)


def fresh_dir(name):
    path = os.path.join(WORK, name)
    shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path)
    return path


def write_child(name, code):
    path = os.path.join(WORK, name)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(textwrap.dedent(code).lstrip())
    return path


def run_py(path, env=None, cwd=None, timeout=90):
    proc = subprocess.run(
        [sys.executable, path],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        cwd=cwd,
        timeout=timeout,
    )
    return proc


def child_env(db_path):
    env = dict(os.environ)
    env["GINGER_DB"] = db_path
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def echo(label, proc):
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    return [
        "%s: rc=%d" % (label, proc.returncode),
        "%s stdout: %s" % (label, out.replace("\n", " | ")),
        "%s stderr: %s" % (label, err.replace("\n", " | ")),
    ]


def seed(conn, rows):
    service = logic.LedgerService(conn)
    ids = []
    for row in rows:
        ids.append(
            service.add(
                {
                    "buy_date": row[0],
                    "supplier": row[1],
                    "variety": row[2],
                    "weight": row[3],
                    "unit_price": row[4],
                    "freight": row[5],
                    "note": row[6] if len(row) > 6 else "",
                }
            )
        )
    return ids


# --------------------------------------------------------------------------
# A01 新增 → 关闭 → 重开 → 还在
# --------------------------------------------------------------------------
def test_a01():
    work = fresh_dir("a01")
    db = os.path.join(work, "ledger.db")

    add_code = write_child(
        "a01_add.py",
        """
        import sys
        sys.path.insert(0, %r)
        from ginger_ledger import main, logic

        conn, path = main.bootstrap()
        service = logic.LedgerService(conn)
        new_id = service.add({
            "buy_date": "2026-12-01",
            "supplier": "张三姜行",
            "variety": "小黄姜",
            "weight": "2.35",
            "unit_price": "3.65",
            "freight": "240",
            "note": "首笔",
        })
        print("db=", path)
        print("inserted id=", new_id)
        print("count_after_insert=", service.count())
        conn.close()
        """
        % ROOT,
    )
    read_code = write_child(
        "a01_read.py",
        """
        import sys
        sys.path.insert(0, %r)
        from ginger_ledger import main, logic

        conn, path = main.bootstrap()
        service = logic.LedgerService(conn)
        rows = service.rows()
        print("db=", path)
        print("count_after_reopen=", len(rows))
        for row in rows:
            print("row=", row)
        print("total=", logic.fmt2(logic.cost_of_row(rows[0]) if rows else "0"))
        """
        % ROOT,
    )

    env = child_env(db)
    first = run_py(add_code, env=env, cwd=ROOT)
    second = run_py(read_code, env=env, cwd=ROOT)

    detail = echo("开库并新增", first) + echo("重新打开", second)
    ok = False
    if first.returncode == 0 and second.returncode == 0:
        conn = data.connect(db)
        rows = data.list_purchases(conn)
        conn.close()
        detail.append("重开后直接查库 rows=%r" % (rows,))
        ok = (
            len(rows) == 1
            and rows[0]["supplier"] == "张三姜行"
            and rows[0]["weight_jin"] == "2.35"
            and rows[0]["unit_price"] == "3.65"
            and rows[0]["freight"] == "240"
            and rows[0]["buy_date"] == "2026-12-01"
            and rows[0]["note"] == "首笔"
        )
        detail.append("库里 weight_jin=%r 类型=%s" % (rows[0]["weight_jin"], type(rows[0]["weight_jin"]).__name__))
    report("A01", ok, "新增 → 关闭(进程退出) → 重开 → 记录仍在且数值完全一致", detail)


# --------------------------------------------------------------------------
# A02 GINGER_DB 绝对路径 / 相对路径
# --------------------------------------------------------------------------
def test_a02():
    work = fresh_dir("a02")
    db = os.path.join(work, "t.db")
    default_db = data.default_db_path()
    existed_before = os.path.exists(default_db)

    add_code = write_child(
        "a02_add.py",
        """
        import sys
        sys.path.insert(0, %r)
        from ginger_ledger import main, logic

        conn, path = main.bootstrap()
        service = logic.LedgerService(conn)
        service.add({
            "buy_date": "2026-12-02",
            "supplier": "李四农贸",
            "variety": "大黄姜",
            "weight": "100",
            "unit_price": "3.00",
            "freight": "240",
            "note": "",
        })
        print("resolved_db=", path)
        print("count=", service.count())
        """
        % ROOT,
    )
    proc = run_py(add_code, env=child_env(db), cwd=ROOT)

    detail = [
        "GINGER_DB=%s" % db,
        "默认库路径(程序目录)=%s" % default_db,
        "运行前默认库存在=%s" % existed_before,
    ] + echo("绝对路径启动并新增", proc)

    rel_work = fresh_dir("a02_rel")
    rel_proc = run_py(add_code, env=child_env("sub.db"), cwd=rel_work)
    detail.append("相对路径 cwd=%s GINGER_DB=sub.db" % rel_work)
    detail += echo("相对路径启动并新增", rel_proc)
    rel_db = os.path.join(rel_work, "sub.db")
    resolved_text = rel_proc.stdout or ""
    detail.append("相对路径解析结果行=%r" % [l for l in resolved_text.splitlines() if "resolved_db" in l])
    detail.append("相对库文件存在=%s" % os.path.exists(rel_db))

    ok = (
        proc.returncode == 0
        and os.path.exists(db)
        and not os.path.exists(default_db)
        and rel_proc.returncode == 0
        and os.path.exists(rel_db)
    )
    if os.path.exists(db):
        conn = data.connect(db)
        detail.append("自定义库内记录数=%d" % data.count_purchases(conn))
        conn.close()
    detail.append("运行后默认库存在=%s（必须 False）" % os.path.exists(default_db))
    report("A02", ok, "GINGER_DB 绝对/相对路径都写进指定文件，程序目录不生成默认库", detail)


# --------------------------------------------------------------------------
# A03 目录不存在 → 报错退出，不自动创建
# --------------------------------------------------------------------------
def test_a03():
    work = fresh_dir("a03")
    ghost_dir = os.path.join(work, "no_such_dir")
    ghost_db = os.path.join(ghost_dir, "t.db")
    env = child_env(ghost_db)

    proc = subprocess.run(
        [sys.executable, "-m", "ginger_ledger.main"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        cwd=ROOT,
        timeout=60,
    )
    detail = [
        "命令: python -m ginger_ledger.main  (GINGER_DB=%s)" % ghost_db,
        "退出码=%d" % proc.returncode,
        "stdout=%r" % (proc.stdout or ""),
        "stderr=%r" % (proc.stderr or "").strip(),
        "目录是否被创建=%s（必须 False）" % os.path.exists(ghost_dir),
        "文件是否存在=%s（必须 False）" % os.path.exists(ghost_db),
    ]
    ok = (
        proc.returncode != 0
        and "数据库目录不存在" in (proc.stderr or "")
        and not os.path.exists(ghost_dir)
        and not os.path.exists(ghost_db)
    )
    report("A03", ok, "GINGER_DB 指向不存在目录 → 非 0 退出 + stderr 提示 + 不建目录", detail)


# --------------------------------------------------------------------------
# C01 存 3.65 → 读回 Decimal('3.65')
# --------------------------------------------------------------------------
def test_c01():
    work = fresh_dir("c01")
    db = os.path.join(work, "c01.db")
    conn = data.connect(db)
    service = logic.LedgerService(conn)
    service.add(
        {
            "buy_date": "2026-12-03",
            "supplier": "精度测试行",
            "variety": "小黄姜",
            "weight": "1",
            "unit_price": "3.65",
            "freight": "0",
            "note": "",
        }
    )
    row = data.list_purchases(conn)[0]
    raw = row["unit_price"]
    back = Decimal(raw)
    detail = [
        "库里原值 repr=%r  类型=%s" % (raw, type(raw).__name__),
        "Decimal(原值) repr=%r" % (back,),
        "等于 Decimal('3.65') = %s" % (back == Decimal("3.65")),
        "比 float 路径: float('3.65')=%r  (Decimal(float('3.65'))=%r)" % (float("3.65"), Decimal(float("3.65"))),
        "算术验证 3.65*1 = %r" % (back * Decimal("1"),),
    ]
    conn.close()
    ok = isinstance(raw, str) and raw == "3.65" and back == Decimal("3.65") and str(back) == "3.65"
    report("C01", ok, "存 3.65 → 读回 Decimal('3.65')，不是 3.6500000000000001", detail)


# --------------------------------------------------------------------------
# C02 库里 weight_jin 是字符串 "2.35"（贴原始查询结果）
# --------------------------------------------------------------------------
def test_c02():
    work = fresh_dir("c02")
    db = os.path.join(work, "c02.db")
    conn = data.connect(db)
    service = logic.LedgerService(conn)
    service.add(
        {
            "buy_date": "2026-12-04",
            "supplier": "原始值测试行",
            "variety": "大黄姜",
            "weight": "2.35",
            "unit_price": "3.65",
            "freight": "0",
            "note": "",
        }
    )
    conn.close()

    # 直接用 sqlite3 打开文件查询，不经过 data.py，避免"自己证明自己"
    raw_conn = sqlite3.connect(db)
    rows = raw_conn.execute(
        "SELECT id, weight_jin, unit_price, freight, typeof(weight_jin), typeof(unit_price)"
        " FROM purchases ORDER BY id"
    ).fetchall()
    columns = raw_conn.execute("PRAGMA table_info(purchases)").fetchall()
    raw_conn.close()

    detail = [
        "sqlite3 直查: SELECT id, weight_jin, unit_price, freight, typeof(...) FROM purchases",
        "fetchall()=%r" % (rows,),
        "PRAGMA table_info 列类型: %r" % ([(c[1], c[2]) for c in columns],),
        "weight_jin 值 repr=%r" % (rows[0][1],),
        "weight_jin 类型=%s" % type(rows[0][1]).__name__,
        "weight_jin 声明类型=%s" % [c[2] for c in columns if c[1] == "weight_jin"][0],
        "weight_jin 存储类型(typeof)=%s" % rows[0][4],
    ]
    ok = (
        rows[0][1] == "2.35"
        and isinstance(rows[0][1], str)
        and rows[0][4] == "text"
        and [c[2] for c in columns if c[1] == "weight_jin"][0].upper() == "TEXT"
    )
    report("C02", ok, "库里 weight_jin 存的是字符串 \"2.35\"（TEXT 列）", detail)


# --------------------------------------------------------------------------
# D01 / D02 排序
# --------------------------------------------------------------------------
def test_d01_d02():
    work = fresh_dir("d01")
    conn = data.connect(os.path.join(work, "d01.db"))
    seed(
        conn,
        [
            ("2026-11-20", "张三姜行", "小黄姜", "10", "3.00", "0"),
            ("2026-12-01", "李四农贸", "大黄姜", "20", "2.50", "0"),
            ("2026-11-25", "王五批发", "小黄姜", "30", "2.80", "0"),
        ],
    )
    rows = logic.LedgerService(conn).rows()
    dates = [r["buy_date"] for r in rows]
    detail = [
        "按录入顺序: 2026-11-20(id1), 2026-12-01(id2), 2026-11-25(id3)",
        "列表返回顺序: %r" % (dates,),
        "id 顺序: %r" % ([r["id"] for r in rows],),
    ]
    ok = dates == ["2026-12-01", "2026-11-25", "2026-11-20"]
    report("D01", ok, "3 笔不同日期 → 列表按日期倒序", detail)
    conn.close()

    work2 = fresh_dir("d02")
    conn2 = data.connect(os.path.join(work2, "d02.db"))
    seed(
        conn2,
        [
            ("2026-12-05", "先录的", "小黄姜", "10", "3.00", "0"),
            ("2026-12-05", "后录的", "大黄姜", "20", "2.50", "0"),
        ],
    )
    rows2 = logic.LedgerService(conn2).rows()
    detail2 = [
        "同日期两笔：先录 id1(先录的) / 后录 id2(后录的)",
        "列表返回: %r" % ([(r["id"], r["supplier"], r["buy_date"]) for r in rows2],),
    ]
    ok2 = [r["id"] for r in rows2] == [2, 1]
    report("D02", ok2, "同日期 2 笔 → 同日期内 id 倒序（后录的在上）", detail2)
    conn2.close()


# --------------------------------------------------------------------------
# E01 / E02 / E03 筛选
# --------------------------------------------------------------------------
def test_e():
    work = fresh_dir("e")
    conn = data.connect(os.path.join(work, "e.db"))
    seed(
        conn,
        [
            ("2026-11-01", "张三姜行", "小黄姜", "100", "3.00", "240"),
            ("2026-11-15", "李四农贸", "大黄姜", "200", "2.50", "0"),
            ("2026-12-01", "张三姜行", "大黄姜", "50", "3.20", "10"),
            ("2026-12-05", "王五批发", "小黄姜", "80", "2.80", "20"),
        ],
    )
    service = logic.LedgerService(conn)
    base = [(r["id"], r["buy_date"], r["supplier"], r["variety"]) for r in service.rows()]
    print("          全部记录: %r" % (base,))

    e01 = service.rows(start_date="2026-11-10", end_date="2026-12-01")
    detail = [
        "条件: 起始 2026-11-10 结束 2026-12-01（供应商/品种=全部）",
        "返回: %r" % ([(r["id"], r["buy_date"]) for r in e01],),
    ]
    ok = [r["id"] for r in e01] == [3, 2]
    report("E01", ok, "只填日期起止 → 只显示区间内记录", detail)

    e02 = service.rows(supplier="张三姜行")
    detail = [
        "条件: 供应商=张三姜行（日期空）",
        "返回: %r" % ([(r["id"], r["supplier"], r["buy_date"]) for r in e02],),
    ]
    ok = [r["id"] for r in e02] == [3, 1]
    report("E02", ok, "只选供应商 → 只显示该供应商", detail)

    e03 = service.rows(
        start_date="2026-11-01", end_date="2026-12-31", supplier="张三姜行", variety="大黄姜"
    )
    detail = [
        "条件: 2026-11-01~2026-12-31 且 供应商=张三姜行 且 品种=大黄姜",
        "返回: %r" % ([(r["id"], r["buy_date"], r["supplier"], r["variety"]) for r in e03],),
    ]
    ok = [r["id"] for r in e03] == [3]
    report("E03", ok, "日期+供应商+品种 组合 → 三条件同时生效（AND）", detail)

    # 组合为空的对照组，证明 AND 不是"或"
    e03b = service.rows(supplier="张三姜行", variety="小黄姜")
    print("          对照: 供应商=张三姜行 且 品种=小黄姜 → %r" % ([r["id"] for r in e03b],))
    conn.close()


# --------------------------------------------------------------------------
# 补充检查（不计入 35 条）：R03 的另外两条错误路径
# --------------------------------------------------------------------------
def run_main(db_path, cwd=None, timeout=60):
    env = child_env(db_path)
    return subprocess.run(
        [sys.executable, "-m", "ginger_ledger.main"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        cwd=cwd or ROOT,
        timeout=timeout,
    )


def extra_error_paths():
    print("-" * 78)
    print("补充检查（不计入 35 条）：数据库不可写 / 文件损坏")

    work = fresh_dir("extra")
    ro = os.path.join(work, "readonly.db")
    conn = data.connect(ro)
    service = logic.LedgerService(conn)
    service.add(
        {
            "buy_date": "2026-12-01",
            "supplier": "只读测试",
            "variety": "小黄姜",
            "weight": "1",
            "unit_price": "1",
            "freight": "0",
            "note": "",
        }
    )
    conn.close()
    os.chmod(ro, stat.S_IREAD)
    ro_proc = run_main(ro)
    os.chmod(ro, stat.S_IWRITE)
    print("[补充] 只读数据库 → 退出码 %d，stderr=%r" % (ro_proc.returncode, (ro_proc.stderr or "").strip()))
    print("        期望：退出码 3 + 「无法写入数据库：<路径>。原因：...」")

    bad = os.path.join(work, "broken.db")
    with open(bad, "wb") as handle:
        handle.write(b"this is not a database" * 100)
    bad_proc = run_main(bad)
    print("[补充] 损坏的数据库文件 → 退出码 %d，stderr=%r" % (bad_proc.returncode, (bad_proc.stderr or "").strip()))
    print("        期望：退出码 4 + 「数据库初始化失败：...」")
    print(
        "        判定：只读=%s，损坏=%s，两个文件都还在=%s"
        % (
            ro_proc.returncode == 3 and "无法写入数据库" in (ro_proc.stderr or ""),
            bad_proc.returncode == 4 and "数据库初始化失败" in (bad_proc.stderr or ""),
            os.path.exists(ro) and os.path.exists(bad),
        )
    )


# --------------------------------------------------------------------------
def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    print("=" * 78)
    print("数据层自测（A01 A02 A03 C01 C02 D01 D02 E01 E02 E03）")
    print("Python:", sys.version.split()[0], " 工作目录:", ROOT)
    print("=" * 78)

    for test in (test_a01, test_a02, test_a03, test_c01, test_c02, test_d01_d02, test_e):
        try:
            test()
        except Exception as exc:  # noqa: BLE001
            print("[异常] %s: %r" % (test.__name__, exc))
            RESULTS.append((test.__name__, False))

    try:
        extra_error_paths()
    except Exception as exc:  # noqa: BLE001
        print("[异常] extra_error_paths: %r" % (exc,))

    failed = [code for code, ok in RESULTS if not ok]
    print("-" * 78)
    print("合计 %d 条：PASS %d / FAIL %d" % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    if failed:
        print("失败项: %r" % (failed,))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
