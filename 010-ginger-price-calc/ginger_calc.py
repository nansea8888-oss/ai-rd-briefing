#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生姜价格计算器（项目 010-ginger-price-calc）。

纯标准库实现：tkinter + decimal，零依赖 / 零安装 / 零数据落盘 / 零网络。

计算口径严格按 `_过程/spec/SPEC-v0.3.md`：
  - 内部全程 Decimal，28 位精度，不提前四舍五入（SPEC §4.4）
  - 目标利润率 = 成本加成口径，基数是最低成本（SPEC §4.2 / R02）
  - 实际利润率 = 成本利润率（利润 ÷ 总成本），不是销售毛利率（SPEC §4.3）
  - 总成本 = 0 时实际利润率显示「无法计算（总成本为 0）」，不崩溃、不出 Infinity（SPEC §4.6 / R04）

用法：双击本文件，或在命令行执行 `python ginger_calc.py`。
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from typing import Optional

try:  # 计算逻辑与界面解耦：没有 tkinter 时导入本模块仍然可用（测试用）
    import tkinter as tk
except ImportError:  # pragma: no cover - Windows 官方 Python 自带 tkinter
    tk = None

# SPEC §4.4（B01）：中间计算全程 Decimal 28 位精度，只在显示时四舍五入
getcontext().prec = 28

ZERO = Decimal("0")
ONE = Decimal("1")
HUNDRED = Decimal("100")


# ---------------------------------------------------------------- 提示语（逐字对齐 SPEC §3 / ACCEPTANCE C01~C05）
MSG_INVALID = "请输入有效数字"
MSG_QTY = "进货量必须大于 0"
MSG_PRICE = "单价不能为负数"
MSG_LOSS_RANGE = "损耗率必须在 0% 到 100% 之间（不含 100%）"
MSG_LOSS_FULL = "损耗率不能是 100%，否则没有可卖的量"
MSG_FREIGHT = "运费不能为负数"
MSG_OTHER_COST = "其他成本不能为负数"
MSG_MARGIN = "利润率不能为负数"
MSG_MARKET = "售价不能为负数"
MSG_COST_ZERO = "无法计算（总成本为 0）"

# 界面上要展示的输入项：key, 中文名, 单位, 默认值（SPEC §3 默认值：损耗 5%，利润率 20%，费用 0）
INPUT_FIELDS = (
    ("qty", "进货量", "斤", ""),
    ("price", "进货单价", "元/斤", ""),
    ("loss_rate", "损耗率", "%", "5"),
    ("freight", "运费", "元", "0"),
    ("other_cost", "其他成本", "元", "0"),
    ("margin_rate", "目标利润率", "%", "20"),
    ("market_price", "市场售价", "元/斤（选填）", ""),
)

BASE_ROWS = (
    ("sellable", "实际可卖"),
    ("purchase_cost", "采购成本"),
    ("total_cost", "总成本"),
    ("unit_cost", "单位成本"),
    ("break_even", "保本价"),
    ("target_price", "目标售价"),
    ("expected_profit", "预计毛利"),
)

MARKET_ROWS = (
    ("market_price", "市场售价"),
    ("profit_per_jin", "每斤利润"),
    ("total_profit", "总利润"),
    ("margin", "实际利润率"),
)

FONT_FAMILY = "Microsoft YaHei"
FONT = (FONT_FAMILY, 10)
TEXT_COLOR = "#1a1a1a"
LOSS_COLOR = "#c00000"     # 亏损：总利润 / 每斤利润 / 实际利润率显示红色（TASK §6、SPEC §4.5）
ERROR_COLOR = "#b00000"


class InputError(ValueError):
    """输入不合法。抓到时界面只提示，不做计算。"""


# ---------------------------------------------------------------- 解析与校验（ACCEPTANCE C01~C04）
def to_decimal(raw) -> Decimal:
    """把界面文本转成 Decimal；空值 / 非数字 / NaN / Infinity 一律视为无效数字。"""
    text = "" if raw is None else str(raw).strip()
    if not text:
        raise InputError(MSG_INVALID)
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):
        raise InputError(MSG_INVALID)
    if not value.is_finite():
        raise InputError(MSG_INVALID)
    return value


def parse_inputs(qty, price, loss_rate="5", freight="0", other_cost="0",
                 margin_rate="20", market_price="") -> dict:
    """逐项转 Decimal 并校验；任何一项不合法立即抛 InputError（带规格原文提示语）。"""
    quantity = to_decimal(qty)
    if quantity <= ZERO:                      # C01
        raise InputError(MSG_QTY)

    unit_price = to_decimal(price)
    if unit_price < ZERO:                     # C03
        raise InputError(MSG_PRICE)

    loss = to_decimal(loss_rate)
    if loss == HUNDRED:                       # C02：100% 单独提示
        raise InputError(MSG_LOSS_FULL)
    if loss < ZERO or loss >= HUNDRED:        # R01：0 ≤ 损耗率 < 100
        raise InputError(MSG_LOSS_RANGE)

    fee = to_decimal(freight)
    if fee < ZERO:
        raise InputError(MSG_FREIGHT)

    extra = to_decimal(other_cost)
    if extra < ZERO:
        raise InputError(MSG_OTHER_COST)

    margin = to_decimal(margin_rate)
    if margin < ZERO:
        raise InputError(MSG_MARGIN)

    market: Optional[Decimal] = None
    if market_price is not None and str(market_price).strip() != "":
        market = to_decimal(market_price)
        if market < ZERO:
            raise InputError(MSG_MARKET)

    return {
        "qty": quantity,
        "price": unit_price,
        "loss_rate": loss,
        "freight": fee,
        "other_cost": extra,
        "margin_rate": margin,
        "market_price": market,
    }


# ---------------------------------------------------------------- 显示舍入（只在展示环节发生）
def round2(value: Decimal) -> Decimal:
    """显示用：2 位小数，四舍五入；-0.00 归一成 0.00。"""
    quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return quantized.copy_abs() if quantized.is_zero() else quantized


def round1(value: Decimal) -> Decimal:
    """显示用：1 位小数，四舍五入；-0.0 归一成 0.0。"""
    quantized = value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return quantized.copy_abs() if quantized.is_zero() else quantized


def fmt_money(value: Decimal) -> str:
    """金额/数量：千分位 + 2 位小数，例如 3240 → '3,240.00'。"""
    return f"{round2(value):,}"


def fmt_rate(value: Decimal) -> str:
    """利润率：1 位小数，例如 46.6049… → '46.6'。"""
    return f"{round1(value)}"


def fmt_rate_plain(value: Decimal) -> str:
    """目标售价尾巴上的「赚 X%」：去掉无意义的末尾零，20.0 → '20'、12.50 → '12.5'。"""
    text = format(round1(value), "f").rstrip("0").rstrip(".")
    return text if text not in ("", "-") else "0"


# ---------------------------------------------------------------- 计算结果
@dataclass(frozen=True)
class CalcResult:
    """一次计算的完整结果。原始值全是 Decimal，未做任何提前舍入。"""

    qty: Decimal
    price: Decimal
    loss_rate: Decimal
    freight: Decimal
    other_cost: Decimal
    margin_rate: Decimal
    market_price: Optional[Decimal]

    sellable: Decimal
    purchase_cost: Decimal
    total_cost: Decimal
    unit_cost: Decimal
    target_price: Decimal
    expected_profit: Decimal

    profit_per_jin: Optional[Decimal]
    total_profit: Optional[Decimal]
    margin: Optional[Decimal]
    margin_text: Optional[str]

    @property
    def break_even(self) -> Decimal:
        """保本价 = 单位成本（卖到这个价刚好不亏）。"""
        return self.unit_cost

    @property
    def has_market_price(self) -> bool:
        return self.market_price is not None

    @property
    def is_loss(self) -> bool:
        """总利润为负即亏损，界面据此标红。"""
        return self.total_profit is not None and self.total_profit < ZERO

    def display(self):
        """界面/报告用的 (key, 中文名, 展示文本) 列表，已按规格做显示舍入。"""
        rows = [
            ("sellable", "实际可卖", f"{fmt_money(self.sellable)} 斤"),
            ("purchase_cost", "采购成本", f"{fmt_money(self.purchase_cost)} 元"),
            ("total_cost", "总成本", f"{fmt_money(self.total_cost)} 元"),
            ("unit_cost", "单位成本", f"{fmt_money(self.unit_cost)} 元/斤"),
            ("break_even", "保本价", f"{fmt_money(self.break_even)} 元/斤"),
            ("target_price", "目标售价",
             f"{fmt_money(self.target_price)} 元/斤（赚 {fmt_rate_plain(self.margin_rate)}%）"),
            ("expected_profit", "预计毛利", f"{fmt_money(self.expected_profit)} 元"),
        ]
        if self.has_market_price:
            rows.extend([
                ("market_price", "市场售价", f"{fmt_money(self.market_price)} 元/斤"),
                ("profit_per_jin", "每斤利润", f"{fmt_money(self.profit_per_jin)} 元"),
                ("total_profit", "总利润", f"{fmt_money(self.total_profit)} 元"),
                ("margin", "实际利润率", self.margin_text or ""),
            ])
        return rows

    def as_dict(self):
        """给测试/证据用的原始值字典（Decimal 原样，未舍入）。"""
        return {
            "sellable": self.sellable,
            "purchase_cost": self.purchase_cost,
            "total_cost": self.total_cost,
            "unit_cost": self.unit_cost,
            "break_even": self.break_even,
            "target_price": self.target_price,
            "expected_profit": self.expected_profit,
            "profit_per_jin": self.profit_per_jin,
            "total_profit": self.total_profit,
            "margin": self.margin,
            "margin_text": self.margin_text,
            "is_loss": self.is_loss,
        }


def compute(qty, price, loss_rate="5", freight="0", other_cost="0",
            margin_rate="20", market_price="") -> CalcResult:
    """主计算入口：接受界面文本（或 Decimal），校验 → 计算 → 返回 CalcResult。

    公式逐条对应 SPEC §4.1 / §4.2 / §4.5 / §4.6，不做任何自行发挥。
    """
    data = parse_inputs(qty, price, loss_rate, freight, other_cost, margin_rate, market_price)
    quantity = data["qty"]
    unit_price = data["price"]
    loss = data["loss_rate"]
    fee = data["freight"]
    extra = data["other_cost"]
    margin_rate_value = data["margin_rate"]
    market = data["market_price"]

    # §4.1 基础计算
    sellable = quantity * (ONE - loss / HUNDRED)      # 实际可卖量
    purchase_cost = quantity * unit_price             # 采购成本
    total_cost = purchase_cost + fee + extra          # 总成本
    unit_cost = total_cost / sellable                 # 单位成本（烂掉的摊到好货上）

    # §4.2 目标售价：成本加成口径（R02），毛利等价写法 = 总成本 × 利润率
    target_price = unit_cost * (ONE + margin_rate_value / HUNDRED)
    expected_profit = total_cost * margin_rate_value / HUNDRED

    # §4.5 市场售价反算（成本利润率口径）
    profit_per_jin: Optional[Decimal] = None
    total_profit: Optional[Decimal] = None
    margin: Optional[Decimal] = None
    margin_text: Optional[str] = None
    if market is not None:
        total_profit = market * sellable - total_cost
        profit_per_jin = market - unit_cost
        if total_cost == ZERO:                        # §4.6 R04：不除零、不出 Infinity/NaN
            margin_text = MSG_COST_ZERO
        else:
            margin = total_profit / total_cost * HUNDRED
            margin_text = f"{fmt_rate(margin)}%（成本利润率）"

    return CalcResult(
        qty=quantity,
        price=unit_price,
        loss_rate=loss,
        freight=fee,
        other_cost=extra,
        margin_rate=margin_rate_value,
        market_price=market,
        sellable=sellable,
        purchase_cost=purchase_cost,
        total_cost=total_cost,
        unit_cost=unit_cost,
        target_price=target_price,
        expected_profit=expected_profit,
        profit_per_jin=profit_per_jin,
        total_profit=total_profit,
        margin=margin,
        margin_text=margin_text,
    )


# ---------------------------------------------------------------- 界面
class GingerApp:
    """tkinter 单窗口应用：7 个输入 → 点「计算」→ 下方出结果。"""

    def __init__(self, root):
        self.root = root
        root.title("生姜价格计算器")
        root.resizable(False, False)
        self.vars = {}
        self.values = {}
        self._build()

    def _build(self):
        tk.Label(self.root, text="生姜价格计算器",
                 font=(FONT_FAMILY, 15, "bold")).grid(row=0, column=0, padx=16, pady=(12, 6), sticky="w")

        form = tk.LabelFrame(self.root, text=" 输入 ", font=FONT, padx=12, pady=10)
        form.grid(row=1, column=0, padx=16, sticky="ew")
        for row, (key, label, unit, default) in enumerate(INPUT_FIELDS):
            tk.Label(form, text=label, font=FONT, anchor="e", width=10).grid(
                row=row, column=0, sticky="e", pady=3)
            var = tk.StringVar(value=default)
            entry = tk.Entry(form, textvariable=var, font=FONT, width=14, justify="right")
            entry.grid(row=row, column=1, padx=8, pady=3)
            tk.Label(form, text=unit, font=FONT, anchor="w", width=13).grid(
                row=row, column=2, sticky="w")
            entry.bind("<Return>", self.on_calc)   # 回车等同点「计算」
            self.vars[key] = var

        tk.Button(self.root, text="计 算", font=(FONT_FAMILY, 11, "bold"), width=14,
                  command=self.on_calc).grid(row=2, column=0, pady=8)

        self.status = tk.Label(self.root, text="", font=FONT, fg=ERROR_COLOR,
                               anchor="w", justify="left", wraplength=380)
        self.status.grid(row=3, column=0, padx=16, sticky="w")

        box = tk.LabelFrame(self.root, text=" 结果 ", font=FONT, padx=12, pady=10)
        box.grid(row=4, column=0, padx=16, pady=(0, 16), sticky="ew")

        base_box = tk.Frame(box)
        base_box.grid(row=0, column=0, sticky="ew")
        for row, (key, label) in enumerate(BASE_ROWS):
            self._row(base_box, row, key, label)

        self.sep = tk.Frame(box, height=1, bg="#c8c8c8")
        self.sep.grid(row=1, column=0, sticky="ew", pady=8)

        self.market_box = tk.Frame(box)
        self.market_box.grid(row=2, column=0, sticky="ew")
        for row, (key, label) in enumerate(MARKET_ROWS):
            self._row(self.market_box, row, key, label)

        self._show_market(False)
        self._clear_result()

    def _row(self, parent, row, key, label):
        tk.Label(parent, text=label, font=FONT, anchor="w", width=12).grid(
            row=row, column=0, sticky="w", pady=2)
        value = tk.Label(parent, text="—", font=FONT, anchor="w", fg=TEXT_COLOR)
        value.grid(row=row, column=1, sticky="w", pady=2)
        self.values[key] = value

    def _show_market(self, visible: bool):
        if visible:
            self.sep.grid()
            self.market_box.grid()
        else:
            self.sep.grid_remove()
            self.market_box.grid_remove()

    def _set_status(self, text: str):
        self.status.configure(text=text)

    def _clear_result(self):
        """校验失败时清空结果，避免上一次的旧数字被误当成新结果。"""
        for key, widget in self.values.items():
            widget.configure(text="—", fg=TEXT_COLOR)
        self._show_market(False)

    def on_calc(self, event=None):
        raw = {key: var.get() for key, var in self.vars.items()}
        try:
            result = compute(**raw)
        except InputError as exc:
            self._clear_result()
            self._set_status(str(exc))
            return
        self._set_status("")
        self._render(result)
        return result

    def _render(self, result: CalcResult):
        for key, _label, text in result.display():
            self.values[key].configure(text=text, fg=TEXT_COLOR)
        if result.has_market_price:
            self._show_market(True)
            if result.is_loss:                       # A05：亏损三项标红
                for key in ("profit_per_jin", "total_profit", "margin"):
                    self.values[key].configure(fg=LOSS_COLOR)
        else:
            self._show_market(False)
            for key in ("profit_per_jin", "total_profit", "margin"):
                self.values[key].configure(text="—", fg=TEXT_COLOR)


def main():
    if tk is None:  # pragma: no cover
        raise SystemExit("未找到 tkinter，请使用自带 Tk 的官方 Python 3（Windows 安装包默认勾选）。")
    root = tk.Tk()
    GingerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
