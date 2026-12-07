"""业务层：校验、成本计算、统计、CSV 导出。

职责边界（SPEC v0.2 §2.1 / R01）：
- 不导入数据库驱动，不导入任何界面库；
- **CSV 文件写入是本模块唯一被允许的文件写入**，且只出现在 export_csv() 里；
  除此之外本模块不读写任何文件（也不调用 os.remove / os.rename / makedirs）。

十进制（SPEC v0.2 §4.2 / §4.3）：
- 全程 Decimal；只在显示/导出时 quantize(Decimal('0.01'), ROUND_HALF_UP)；
- 不做浮点转换，不用内置的四舍五入，不在数据库里做算术。
"""

import csv
import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from . import data

CENT = Decimal("0.01")
ZERO = Decimal("0")
MAX_WEIGHT = Decimal("100000")
MAX_PRICE = Decimal("10000")

CSV_HEADER = ("日期", "供应商", "品种", "重量(斤)", "单价(元/斤)", "运费(元)", "总成本(元)", "备注")
CSV_FILE_TEMPLATE = "台账_{stamp}.csv"
CSV_STAMP_FMT = "%Y%m%d_%H%M%S"
CSV_ENCODING = "utf-8-sig"
CSV_LINE_TERMINATOR = "\r\n"
FORMULA_LEADS = ("=", "+", "-", "@", "\t", "\r")

STATS_EMPTY = "—"
ALL = "全部"


class ValidationError(Exception):
    """校验失败。消息就是给用户看的中文提示（SPEC §6）。"""


# --------------------------------------------------------------------------
# 格式化
# --------------------------------------------------------------------------
def fmt2(value):
    """金额：ROUND_HALF_UP 保留 2 位，返回字符串。"""
    return str(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP))


def plain(value):
    """重量：不补零、不截断、不用科学计数法。"""
    return format(Decimal(value), "f")


# --------------------------------------------------------------------------
# 校验（SPEC §6）
# --------------------------------------------------------------------------
def _text(raw):
    return "" if raw is None else str(raw).strip()


def _number(raw):
    text = _text(raw)
    if not text:
        raise ValidationError("请输入有效数字")
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):
        raise ValidationError("请输入有效数字")
    if not value.is_finite():
        raise ValidationError("请输入有效数字")
    return value


def check_date(raw, today=None):
    """返回校验通过的 YYYY-MM-DD 字符串。"""
    text = _text(raw)
    today = today if today is not None else date.today()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        raise ValidationError("日期格式应为 YYYY-MM-DD")
    if not (text[:4].isdigit() and text[5:7].isdigit() and text[8:10].isdigit()):
        raise ValidationError("日期格式应为 YYYY-MM-DD")
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("日期格式应为 YYYY-MM-DD")
    if parsed > today:
        raise ValidationError("日期不能晚于今天")
    return text


def check_supplier(raw):
    text = _text(raw)
    if not text:
        raise ValidationError("请填写供应商")
    return text


def check_variety(raw):
    text = _text(raw)
    if not text:
        raise ValidationError("请填写品种")
    return text


def check_weight(raw):
    value = _number(raw)
    if value <= ZERO:
        raise ValidationError("重量必须大于 0")
    if value > MAX_WEIGHT:
        raise ValidationError("重量过大")
    return value


def check_price(raw):
    value = _number(raw)
    if value <= ZERO:
        raise ValidationError("单价必须大于 0")
    if value > MAX_PRICE:
        raise ValidationError("单价过大")
    return value


def check_freight(raw):
    text = _text(raw)
    if not text:
        return ZERO
    value = _number(text)
    if value < ZERO:
        raise ValidationError("运费不能为负数")
    return value


def check_note(raw):
    text = _text(raw)
    return text or None


def build_record(form, today=None):
    """把界面表单（全是原始字符串）校验后整理成待写入的记录。

    校验顺序固定：日期 → 供应商 → 品种 → 重量 → 单价 → 运费。
    十进制字段保留**输入原文**（只去掉首尾空格），不做格式化。
    """
    get = form.get
    buy_date = check_date(get("buy_date"), today)
    supplier = check_supplier(get("supplier"))
    variety = check_variety(get("variety"))
    weight_text = _text(get("weight"))
    price_text = _text(get("unit_price"))
    freight_text = _text(get("freight")) or "0"
    weight = check_weight(weight_text)
    unit_price = check_price(price_text)
    freight = check_freight(freight_text)
    note = check_note(get("note"))
    return {
        "buy_date": buy_date,
        "supplier": supplier,
        "variety": variety,
        "weight_jin": weight_text,
        "unit_price": price_text,
        "freight": freight_text,
        "note": note,
        "weight": weight,
        "price": unit_price,
        "freight_value": freight,
    }


# --------------------------------------------------------------------------
# 成本（SPEC §3）
# --------------------------------------------------------------------------
def total_cost(weight, unit_price, freight):
    """单笔总成本 = 重量 × 单价 + 运费（Decimal 全程）。"""
    return Decimal(weight) * Decimal(unit_price) + Decimal(freight)


def cost_of_row(row):
    return total_cost(row["weight_jin"], row["unit_price"], row.get("freight") or "0")


def unit_cost(total, weight):
    """单笔单价成本 = 总成本 ÷ 重量；重量为 0 时返回 None。"""
    weight = Decimal(weight)
    if weight == ZERO:
        return None
    return Decimal(total) / weight


def row_view(row):
    """列表/CSV 共用的一行展示数据（全部字符串，已格式化）。"""
    weight = Decimal(row["weight_jin"])
    price = Decimal(row["unit_price"])
    freight = Decimal(row.get("freight") or "0")
    total = total_cost(weight, price, freight)
    return {
        "id": row.get("id"),
        "buy_date": row["buy_date"],
        "supplier": row["supplier"],
        "variety": row["variety"],
        "weight_text": plain(weight),
        "price_text": fmt2(price),
        "freight_text": fmt2(freight),
        "total_text": fmt2(total),
        "note": row.get("note"),
    }


def compute_stats(rows):
    """统计：笔数 / 总重量 / 总成本 / 平均每斤成本。

    总重量与总成本在 Python 端用 Decimal 累加（不在数据库里做算术）。
    总重量为 0 时平均每斤成本显示「—」。
    """
    count = len(rows)
    weight_total = ZERO
    cost_total = ZERO
    for row in rows:
        weight = Decimal(row["weight_jin"])
        freight = Decimal(row.get("freight") or "0")
        weight_total += weight
        cost_total += total_cost(weight, row["unit_price"], freight)
    avg = unit_cost(cost_total, weight_total) if weight_total != ZERO else None
    return {
        "count": count,
        "weight": weight_total,
        "cost": cost_total,
        "avg": avg,
        "count_text": str(count),
        "weight_text": plain(weight_total),
        "cost_text": fmt2(cost_total),
        "avg_text": fmt2(avg) if avg is not None else STATS_EMPTY,
    }


# --------------------------------------------------------------------------
# CSV 导出（SPEC §4.5 / §4.6，R01 显式例外 + R04 全部细节）
# --------------------------------------------------------------------------
def _guard_formula(value):
    """以 = + - @ 制表符 回车 开头 → 前面加单引号，防 Excel 公式注入。"""
    if value is None:
        return ""
    text = str(value)
    if text[:1] in FORMULA_LEADS:
        return "'" + text
    return text


def _weight_export(value):
    """重量原样输出：库里的原文是什么就写什么。"""
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def _csv_path(out_dir, when=None):
    stamp = (when or datetime.now()).strftime(CSV_STAMP_FMT)
    base = CSV_FILE_TEMPLATE.format(stamp=stamp)
    candidate = os.path.join(out_dir, base)
    if not os.path.exists(candidate):
        return candidate
    index = 0
    while True:
        index += 1
        stem, ext = os.path.splitext(base)
        candidate = os.path.join(out_dir, "%s_%d%s" % (stem, index, ext))
        if not os.path.exists(candidate):
            return candidate


def export_csv(rows, out_dir):
    """把 rows 写成 CSV，返回完整路径。

    **本模块唯一允许写文件的地方。**
    """
    if not out_dir:
        out_dir = data.program_dir()
    if not os.path.isdir(out_dir):
        raise ValidationError("导出目录不存在：%s" % out_dir)

    target = _csv_path(out_dir)
    with open(target, "w", encoding=CSV_ENCODING, newline="") as handle:
        writer = csv.writer(
            handle,
            delimiter=",",
            quotechar='"',
            quoting=csv.QUOTE_MINIMAL,
            lineterminator=CSV_LINE_TERMINATOR,
        )
        writer.writerow(CSV_HEADER)
        for row in rows:
            weight = Decimal(row["weight_jin"])
            price = Decimal(row["unit_price"])
            freight = Decimal(row.get("freight") or "0")
            total = total_cost(weight, price, freight)
            writer.writerow(
                [
                    row["buy_date"],
                    _guard_formula(row["supplier"]),
                    _guard_formula(row["variety"]),
                    _weight_export(row["weight_jin"]),
                    fmt2(price),
                    fmt2(freight),
                    fmt2(total),
                    _guard_formula(row.get("note")),
                ]
            )
    return target


# --------------------------------------------------------------------------
# 服务层：界面只跟这里打交道（界面不碰数据库、不碰文件）
# --------------------------------------------------------------------------
def _filter_value(value):
    text = "" if value is None else str(value).strip()
    if text == ALL:
        return ""
    return text


class LedgerService:
    """界面层的唯一入口。内部把调用转给 data，并完成校验与格式化。"""

    def __init__(self, conn):
        self.conn = conn

    def add(self, form, today=None):
        record = build_record(form, today)
        return data.add_purchase(
            self.conn,
            record["buy_date"],
            record["supplier"],
            record["variety"],
            record["weight_jin"],
            record["unit_price"],
            record["freight"],
            record["note"],
        )

    def rows(self, start_date="", end_date="", supplier="", variety=""):
        return data.list_purchases(
            self.conn,
            _filter_value(start_date),
            _filter_value(end_date),
            _filter_value(supplier),
            _filter_value(variety),
        )

    def views(self, start_date="", end_date="", supplier="", variety=""):
        return [row_view(row) for row in self.rows(start_date, end_date, supplier, variety)]

    def stats(self, rows):
        return compute_stats(rows)

    def stats_for(self, start_date="", end_date="", supplier="", variety=""):
        return compute_stats(self.rows(start_date, end_date, supplier, variety))

    def remove(self, purchase_id):
        return data.delete_purchase(self.conn, purchase_id)

    def get(self, purchase_id):
        return data.get_purchase(self.conn, purchase_id)

    def count(self):
        return data.count_purchases(self.conn)

    def suppliers(self):
        return data.distinct_suppliers(self.conn)

    def varieties(self):
        return data.distinct_varieties(self.conn)

    def export(self, rows, out_dir=None):
        return export_csv(rows, out_dir or data.program_dir())

    def close(self):
        data.close(self.conn)
