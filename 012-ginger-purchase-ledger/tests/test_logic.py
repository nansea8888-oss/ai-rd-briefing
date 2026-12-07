"""业务层自测：B01~B04 F01 F02 H01~H06 I01~I05（共 17 条）。

运行：python tests/test_logic.py
"""

import csv
import hashlib
import os
import shutil
import sys
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from decimal import Decimal  # noqa: E402

from ginger_ledger import data, logic  # noqa: E402

WORK = os.path.join(ROOT, "_过程", "evidence", "tmp-logic")
RESULTS = []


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


def new_service(name):
    work = fresh_dir(name)
    conn = data.connect(os.path.join(work, "db.sqlite"))
    return logic.LedgerService(conn), work, conn


FORM = {
    "buy_date": "2026-12-01",
    "supplier": "张三姜行",
    "variety": "小黄姜",
    "weight": "100",
    "unit_price": "3.00",
    "freight": "240",
    "note": "",
}


def form(**kwargs):
    merged = dict(FORM)
    merged.update(kwargs)
    return merged


# --------------------------------------------------------------------------
# B01~B04 成本
# --------------------------------------------------------------------------
def test_b():
    service, _, conn = new_service("b")
    pid = service.add(form())
    row = service.get(pid)
    view = logic.row_view(row)
    detail = [
        "输入: 100 斤 × 3.00 元/斤 + 运费 240",
        "库里值: weight_jin=%r unit_price=%r freight=%r" % (row["weight_jin"], row["unit_price"], row["freight"]),
        "总成本 Decimal = %r" % (logic.cost_of_row(row),),
        "总成本 fmt2 = %r" % (view["total_text"],),
    ]
    report("B01", view["total_text"] == "540.00", "100×3.00+运240 → 总成本 540.00", detail)

    unit = logic.unit_cost(logic.cost_of_row(row), row["weight_jin"])
    detail = ["单价成本 = 540 ÷ 100 = %r" % (unit,), "显示 fmt2 = %r" % (logic.fmt2(unit),)]
    report("B02", logic.fmt2(unit) == "5.40", "同上 → 单价成本 5.40 元/斤（含运费）", detail)

    pid3 = service.add(form(weight="2.35", unit_price="3.65", freight="0"))
    row3 = service.get(pid3)
    total3 = logic.cost_of_row(row3)
    view3 = logic.row_view(row3)
    detail = [
        "输入: 2.35 斤 × 3.65 元/斤 + 运费 0",
        "Decimal 精确值 = %r（未舍入）" % (total3,),
        "fmt2(ROUND_HALF_UP) = %r" % (view3["total_text"],),
        "对照 ROUND_HALF_EVEN 结果 = %r" % (
            str(total3.quantize(logic.CENT, rounding="ROUND_HALF_EVEN")),
        ),
    ]
    report("B03", view3["total_text"] == "8.58", "2.35×3.65+0 = 8.5775 → 显示 8.58（ROUND_HALF_UP）", detail)

    rows = [
        service.add(form(weight="10", unit_price="2.00", freight="5")),
        service.add(form(weight="20", unit_price="3.00", freight="0")),
        service.add(form(weight="30", unit_price="1.50", freight="7.5")),
    ]
    triples = []
    for pid in rows:
        row = service.get(pid)
        triples.append((row["weight_jin"], row["unit_price"], row["freight"], logic.fmt2(logic.cost_of_row(row))))
    detail = [
        "三笔: (重量, 单价, 运费) → 总成本",
        "  10 × 2.00 + 5   = %r" % (triples[0],),
        "  20 × 3.00 + 0   = %r" % (triples[1],),
        "  30 × 1.50 + 7.5 = %r" % (triples[2],),
        "期望 25.00 / 60.00 / 52.50",
    ]
    got = [t[3] for t in triples]
    report("B04", got == ["25.00", "60.00", "52.50"], "三笔独立计算，无串值", detail)
    conn.close()


# --------------------------------------------------------------------------
# F01 F02 统计
# --------------------------------------------------------------------------
def test_f():
    service, _, conn = new_service("f")
    # F01：库里先只有这两笔已知数据
    service.add(form(weight="100", unit_price="3.00", freight="240", supplier="张三姜行"))
    service.add(form(weight="50", unit_price="4.00", freight="10", supplier="李四农贸"))
    stats = service.stats(service.rows())
    detail = [
        "数据: 100×3.00+240=540.00 / 50×4.00+10=210.00",
        "笔数 = %r（期望 2）" % stats["count_text"],
        "总重量 = %r（期望 150）" % stats["weight_text"],
        "总成本 = %r（期望 750.00）" % stats["cost_text"],
        "平均每斤 = %r（期望 750÷150=5.00）" % stats["avg_text"],
        "Decimal 原始值: weight=%r cost=%r avg=%r" % (stats["weight"], stats["cost"], stats["avg"]),
    ]
    ok = (
        stats["count_text"] == "2"
        and stats["weight_text"] == "150"
        and stats["cost_text"] == "750.00"
        and stats["avg_text"] == "5.00"
    )
    report("F01", ok, "2 笔已知数据 → 笔数/总重量/总成本/平均单价全对", detail)

    # F02：再加一笔别人的大单，然后筛选，统计必须只算筛选结果
    service.add(form(weight="1000", unit_price="10.00", freight="0", supplier="王五批发"))
    rows = service.rows(supplier="张三姜行")
    all_stats = service.stats(service.rows())
    filtered_stats = service.stats(rows)
    detail = [
        "全表统计: count=%r weight=%r cost=%r avg=%r"
        % (all_stats["count_text"], all_stats["weight_text"], all_stats["cost_text"], all_stats["avg_text"]),
        "筛选(供应商=张三姜行)后统计: count=%r weight=%r cost=%r avg=%r"
        % (filtered_stats["count_text"], filtered_stats["weight_text"], filtered_stats["cost_text"], filtered_stats["avg_text"]),
        "手算: 张三姜行 1 笔 100 斤 540.00 元 平均 5.40",
    ]
    ok = (
        filtered_stats["count"] == 1
        and filtered_stats["weight_text"] == "100"
        and filtered_stats["cost_text"] == "540.00"
        and filtered_stats["avg_text"] == "5.40"
        and all_stats["count"] == 3
    )
    report("F02", ok, "筛选后统计只算筛选结果（全表 3 笔 vs 筛选 1 笔）", detail)
    conn.close()


# --------------------------------------------------------------------------
# H01~H06 CSV
# --------------------------------------------------------------------------
def test_h01_h03():
    service, work, conn = new_service("h01")
    service.add(form(weight="2.35", unit_price="3.65", freight="0", note=""))
    rows = service.rows()
    path = logic.export_csv(rows, work)
    with open(path, "rb") as handle:
        blob = handle.read()

    head = blob[:3]
    detail = [
        "文件: %s（%d 字节）" % (os.path.basename(path), len(blob)),
        "前 3 字节 hex = %s（期望 EF BB BF）" % head.hex(" ").upper(),
        "前 3 字节 repr = %r" % (head,),
        "前 48 字节 hex = %s" % blob[:48].hex(" ").upper(),
        "UTF-8 BOM 判断 = %s" % (head == b"\xef\xbb\xbf"),
    ]
    report("H01", head == b"\xef\xbb\xbf", "文件头 3 字节是 EF BB BF（UTF-8 BOM）", detail)

    crlf = blob.count(b"\r\n")
    lf = blob.count(b"\n")
    lone_lf = lf - crlf
    first_line = blob.split(b"\r\n")[0]
    detail = [
        "CRLF 个数 = %d，LF 总数 = %d，裸 LF 个数 = %d（期望 0）" % (crlf, lf, lone_lf),
        "第一行行尾 hex = %s" % first_line[-8:].hex(" ").upper(),
        "全文含 \\r\\n = %s；含裸 \\n = %s" % (b"\r\n" in blob, b"\r\n" not in blob and b"\n" in blob),
        "按 \\r\\n 切行数 = %d" % (len(blob.split(b"\r\n")) - 1),
    ]
    report("H03", lone_lf == 0 and crlf >= 2, "换行是 CRLF，没有裸 LF", detail)

    text = blob.decode("utf-8-sig")
    lines = text.split("\r\n")
    rows_parsed = list(csv.reader(lines[:-1] if lines[-1] == "" else lines))
    header = rows_parsed[0]
    detail = [
        "解析后的表头 = %r" % (header,),
        "期望表头 = %r" % (list(logic.CSV_HEADER),),
        "数据行 = %r" % (rows_parsed[1:],),
        "列数 = %d" % len(header),
    ]
    report("H02", header == list(logic.CSV_HEADER), "列顺序 = 日期,供应商,品种,重量(斤),单价(元/斤),运费(元),总成本(元),备注", detail)
    conn.close()


def test_h04():
    service, work, conn = new_service("h04")
    payload = "=cmd|'/c calc'!A1"
    service.add(form(supplier=payload, variety=payload, note="+1+1"))
    rows = service.rows()
    path = logic.export_csv(rows, work)
    with open(path, "rb") as handle:
        blob = handle.read()
    text = blob.decode("utf-8-sig")
    parsed = list(csv.reader(text.split("\r\n")[:-1]))
    line = parsed[1]
    raw_line = text.split("\r\n")[1]
    detail = [
        "输入供应商 = %r" % payload,
        "CSV 数据行 = %r" % (raw_line,),
        "解析后字段 = %r" % (line,),
        "供应商字段 = %r（期望 %r）" % (line[1], "'" + payload),
        "品种字段   = %r" % (line[2],),
        "备注字段   = %r" % (line[7],),
        "字段里有真实竖线 = %s；有反斜杠 = %s" % ("|" in line[1], "\\" in raw_line),
    ]
    ok = (
        line[1] == "'" + payload
        and line[2] == "'" + payload
        and line[7] == "'+1+1"
        and "|" in line[1]
        and "\\" not in raw_line
    )
    report("H04", ok, "以 = 开头的供应商/品种/备注 → 前面加单引号（防 Excel 公式注入）", detail)
    conn.close()


def test_h05():
    service, _, conn = new_service("h05")
    service.add(form())
    rows = service.rows()

    detail = []
    ok = False
    for attempt in range(1, 6):
        work = fresh_dir("h05_try%d" % attempt)
        first = logic.export_csv(rows, work)
        blob1 = open(first, "rb").read()
        digest1 = hashlib.sha256(blob1).hexdigest()
        second = logic.export_csv(rows, work)
        blob1_after = open(first, "rb").read()
        digest_after = hashlib.sha256(blob1_after).hexdigest()
        same_second = os.path.basename(first)[:-4] + "_1.csv" == os.path.basename(second)
        detail.append(
            "第 %d 次尝试: 第一个=%r 第二个=%r 同秒=%s"
            % (attempt, os.path.basename(first), os.path.basename(second), same_second)
        )
        if same_second:
            detail += [
                "第一个文件仍在 = %s" % os.path.exists(first),
                "第一个文件被覆盖 = %s（必须 False，sha256 前后一致=%s）" % (digest1 != digest_after, digest1 == digest_after),
                "第一个 sha256 = %s" % digest1,
                "覆盖后 sha256 = %s" % digest_after,
                "目录内容 = %r" % (sorted(os.listdir(work)),),
            ]
            ok = os.path.exists(first) and digest1 == digest_after
            break
    report("H05", ok, "同一秒连导两次 → 第二个文件名带 _1，第一个没被覆盖", detail)
    conn.close()


def test_h06():
    service, work, conn = new_service("h06")
    service.add(form(note=""))
    service.add(form(weight="5", note="有备注"))
    rows = service.rows()
    path = logic.export_csv(rows, work)
    text = open(path, "rb").read().decode("utf-8-sig")
    lines = text.split("\r\n")[:-1]
    parsed = list(csv.reader(lines))
    data_rows = parsed[1:]
    empty_index = [i for i, row in enumerate(data_rows) if row[7] == ""]
    empty_lines = [lines[i + 1] for i in empty_index]
    detail = [
        "列表顺序（日期倒序、id 倒序）: %r" % ([(r["id"], r["weight_jin"], r["note"]) for r in rows],),
        "CSV 数据行 = %r" % (data_rows,),
        "备注字段集合 = %r" % ([row[7] for row in data_rows],),
        "空备注行原始文本 = %r" % (empty_lines,),
        "空备注行以逗号结尾 = %r" % ([line.endswith(",") for line in empty_lines],),
        "全文含 'None' = %s；含 'null' = %s" % ("None" in text, "null" in text),
    ]
    ok = (
        len(empty_index) == 1
        and all(line.endswith(",") for line in empty_lines)
        and "None" not in text
        and "null" not in text
        and any(row[7] == "有备注" for row in data_rows)
    )
    report("H06", ok, "空备注导出空字符串（不是 None / null）", detail)
    conn.close()


# --------------------------------------------------------------------------
# I01~I05 校验
# --------------------------------------------------------------------------
def test_i():
    service, _, conn = new_service("i")
    today = date.today()
    tomorrow = today + timedelta(days=1)
    cases = [
        ("I01", form(weight="0"), "重量必须大于 0", "重量填 0"),
        ("I02", form(unit_price="abc"), "请输入有效数字", "单价填 abc"),
        (
            "I03",
            form(buy_date=tomorrow.isoformat()),
            "日期不能晚于今天",
            "日期填明天 %s（今天 %s）" % (tomorrow.isoformat(), today.isoformat()),
        ),
        ("I04", form(buy_date="2026/12/06"), "日期格式应为 YYYY-MM-DD", "日期填 2026/12/06"),
        ("I05", form(freight="-5"), "运费不能为负数", "运费填 -5"),
    ]
    for code, payload, expected, label in cases:
        before = service.count()
        got = None
        try:
            service.add(payload)
        except logic.ValidationError as exc:
            got = str(exc)
        after = service.count()
        detail = [
            "%s：%r" % (label, payload),
            "抛出消息 = %r（期望 %r）" % (got, expected),
            "写入前记录数=%d 写入后记录数=%d（必须相等）" % (before, after),
        ]
        report(code, got == expected and before == after, "%s → 拦截且不写入" % label, detail)
    conn.close()


# --------------------------------------------------------------------------
def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    print("=" * 78)
    print("业务层自测（B01~B04 F01 F02 H01~H06 I01~I05）")
    print("Python:", sys.version.split()[0])
    print("=" * 78)
    for test in (test_b, test_f, test_h01_h03, test_h04, test_h05, test_h06, test_i):
        try:
            test()
        except Exception as exc:  # noqa: BLE001
            print("[异常] %s: %r" % (test.__name__, exc))
            RESULTS.append((test.__name__, False))
    failed = [code for code, ok in RESULTS if not ok]
    print("-" * 78)
    print("合计 %d 条：PASS %d / FAIL %d" % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    if failed:
        print("失败项: %r" % (failed,))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
