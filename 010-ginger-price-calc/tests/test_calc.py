#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生姜价格计算器 · 单元测试（覆盖 ACCEPTANCE A01~A05，以及 B/C/D 的可自动验证部分）。

运行：
    python -m unittest discover -s tests -v
或：
    python tests/test_calc.py -v

只依赖标准库 unittest；把项目根目录加进 sys.path 后直接 import ginger_calc。
"""

import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ginger_calc as gc  # noqa: E402


def a01_inputs():
    """A01 标准案例：1000 斤 × 3 元，损耗 5%，运费 240 元，利润率 20%。"""
    return dict(qty="1000", price="3", loss_rate="5", freight="240",
                other_cost="0", margin_rate="20", market_price="")


def a01(**overrides):
    data = a01_inputs()
    data.update(overrides)
    return gc.compute(**data)


def label_text(result, key):
    """取展示文本，例如 '3.41 元/斤'。"""
    return dict((k, t) for k, _label, t in result.display())[key]


class TestA01StandardCase(unittest.TestCase):
    """A01 标准案例（BLOCKER）"""

    def setUp(self):
        self.r = a01()

    def test_sellable_950(self):
        self.assertEqual(self.r.sellable, Decimal("950"))
        self.assertEqual(label_text(self.r, "sellable"), "950.00 斤")

    def test_total_cost_3240(self):
        self.assertEqual(self.r.purchase_cost, Decimal("3000"))
        self.assertEqual(self.r.total_cost, Decimal("3240"))
        self.assertEqual(label_text(self.r, "total_cost"), "3,240.00 元")

    def test_unit_cost_3_41(self):
        # 3240 / 950 = 3.41052631…，只在显示时舍入到 3.41
        self.assertEqual(gc.round2(self.r.unit_cost), Decimal("3.41"))
        self.assertEqual(label_text(self.r, "unit_cost"), "3.41 元/斤")

    def test_target_price_4_09(self):
        self.assertEqual(gc.round2(self.r.target_price), Decimal("4.09"))
        self.assertEqual(label_text(self.r, "target_price"), "4.09 元/斤（赚 20%）")

    def test_expected_profit_648(self):
        self.assertEqual(self.r.expected_profit, Decimal("648"))
        self.assertEqual(label_text(self.r, "expected_profit"), "648.00 元")

    def test_break_even_equals_unit_cost(self):
        self.assertEqual(self.r.break_even, self.r.unit_cost)


class TestA02NoLoss(unittest.TestCase):
    """A02 无损耗：100 斤 × 5 元，损耗 0%，无费用，利润率 20%"""

    def setUp(self):
        self.r = gc.compute(qty="100", price="5", loss_rate="0", freight="0",
                            other_cost="0", margin_rate="20", market_price="")

    def test_values(self):
        self.assertEqual(self.r.sellable, Decimal("100"))
        self.assertEqual(self.r.total_cost, Decimal("500"))
        self.assertEqual(label_text(self.r, "unit_cost"), "5.00 元/斤")
        self.assertEqual(label_text(self.r, "target_price"), "6.00 元/斤（赚 20%）")
        self.assertEqual(label_text(self.r, "expected_profit"), "100.00 元")


class TestA03HighLoss(unittest.TestCase):
    """A03 高损耗：100 斤 × 4 元，损耗 50%，利润率 0%"""

    def setUp(self):
        self.r = gc.compute(qty="100", price="4", loss_rate="50", freight="0",
                            other_cost="0", margin_rate="0", market_price="")

    def test_values(self):
        self.assertEqual(self.r.sellable, Decimal("50"))
        self.assertEqual(self.r.total_cost, Decimal("400"))
        self.assertEqual(label_text(self.r, "unit_cost"), "8.00 元/斤")
        self.assertEqual(label_text(self.r, "break_even"), "8.00 元/斤")
        self.assertEqual(label_text(self.r, "target_price"), "8.00 元/斤（赚 0%）")
        self.assertEqual(self.r.expected_profit, Decimal("0"))


class TestA04ReverseProfit(unittest.TestCase):
    """A04 反算·盈利：A01 + 市场售价 5.00"""

    def setUp(self):
        self.r = a01(market_price="5")

    def test_profit_per_jin(self):
        # 5 - 3.41052631… = 1.58947368…
        self.assertEqual(gc.round2(self.r.profit_per_jin), Decimal("1.59"))
        self.assertEqual(label_text(self.r, "profit_per_jin"), "1.59 元")

    def test_total_profit(self):
        self.assertEqual(self.r.total_profit, Decimal("1510"))
        self.assertEqual(label_text(self.r, "total_profit"), "1,510.00 元")

    def test_margin(self):
        self.assertEqual(gc.round1(self.r.margin), Decimal("46.6"))
        self.assertEqual(label_text(self.r, "margin"), "46.6%（成本利润率）")

    def test_not_loss(self):
        self.assertFalse(self.r.is_loss)


class TestA05ReverseLoss(unittest.TestCase):
    """A05 反算·亏损：A01 + 市场售价 3.00"""

    def setUp(self):
        self.r = a01(market_price="3")

    def test_values(self):
        self.assertEqual(gc.round2(self.r.profit_per_jin), Decimal("-0.41"))
        self.assertEqual(label_text(self.r, "profit_per_jin"), "-0.41 元")
        self.assertEqual(self.r.total_profit, Decimal("-390"))
        self.assertEqual(label_text(self.r, "total_profit"), "-390.00 元")
        self.assertEqual(gc.round1(self.r.margin), Decimal("-12.0"))
        self.assertEqual(label_text(self.r, "margin"), "-12.0%（成本利润率）")

    def test_loss_flag_for_red_display(self):
        # 界面按 is_loss 把三项刷成红色
        self.assertTrue(self.r.is_loss)


class TestBPrecisionAndBasis(unittest.TestCase):
    """B01 / B02 / B03：精度与口径（BLOCKER）"""

    def test_b01_no_early_rounding(self):
        r = a01()
        # 提前舍入会得到 646（(4.09-3.41)×950），正确值是 648
        self.assertEqual(r.expected_profit, Decimal("648"))
        self.assertEqual(label_text(r, "expected_profit"), "648.00 元")
        self.assertNotEqual(label_text(r, "expected_profit"), "646.00 元")
        # 毛利也可以用「(目标售价-单位成本)×可卖量」独立验算：648.0000…
        self.assertEqual(gc.round2((r.target_price - r.unit_cost) * r.sellable), Decimal("648.00"))

    def test_b02_margin_on_cost_not_revenue(self):
        r = a01()
        self.assertEqual(r.total_cost * Decimal("0.2"), Decimal("648"))
        # 若误用销售额为基数：4750 × 20% = 950，明显不同
        self.assertNotEqual(r.expected_profit, Decimal("950"))

    def test_b03_margin_is_cost_based(self):
        r = a01(market_price="5")
        self.assertEqual(gc.round1(r.margin), Decimal("46.6"))
        # 销售毛利率（1510 ÷ 4750 = 31.8%）不是本项目口径
        self.assertNotEqual(gc.round1(r.margin), Decimal("31.8"))

    def test_internal_values_stay_high_precision(self):
        r = a01()
        # 未提前舍入：单位成本不是 3.41 本身
        self.assertNotEqual(r.unit_cost, Decimal("3.41"))
        self.assertTrue(str(r.unit_cost).startswith("3.4105263157"))


class TestCValidation(unittest.TestCase):
    """C01~C05 输入校验与 R04 除零（C01/C02/C05 BLOCKER，C03/C04 MAJOR）"""

    def test_c01_qty_zero(self):
        with self.assertRaises(gc.InputError) as ctx:
            gc.compute(qty="0", price="3", loss_rate="5", freight="240",
                       other_cost="0", margin_rate="20", market_price="")
        self.assertEqual(str(ctx.exception), "进货量必须大于 0")

    def test_c01_qty_negative(self):
        with self.assertRaises(gc.InputError) as ctx:
            gc.compute(qty="-1", price="3", loss_rate="5", freight="0",
                       other_cost="0", margin_rate="20", market_price="")
        self.assertEqual(str(ctx.exception), "进货量必须大于 0")

    def test_c02_loss_100(self):
        with self.assertRaises(gc.InputError) as ctx:
            gc.compute(qty="100", price="3", loss_rate="100", freight="0",
                       other_cost="0", margin_rate="20", market_price="")
        self.assertEqual(str(ctx.exception), "损耗率不能是 100%，否则没有可卖的量")

    def test_c02_loss_out_of_range(self):
        with self.assertRaises(gc.InputError) as ctx:
            gc.compute(qty="100", price="3", loss_rate="120", freight="0",
                       other_cost="0", margin_rate="20", market_price="")
        self.assertEqual(str(ctx.exception), "损耗率必须在 0% 到 100% 之间（不含 100%）")

    def test_c03_negative_price(self):
        with self.assertRaises(gc.InputError) as ctx:
            gc.compute(qty="100", price="-3", loss_rate="5", freight="0",
                       other_cost="0", margin_rate="20", market_price="")
        self.assertEqual(str(ctx.exception), "单价不能为负数")

    def test_c03_other_negatives(self):
        cases = (
            ("freight", "运费不能为负数"),
            ("other_cost", "其他成本不能为负数"),
            ("margin_rate", "利润率不能为负数"),
            ("market_price", "售价不能为负数"),
        )
        data = a01_inputs()
        for key, message in cases:
            with self.subTest(key=key):
                bad = dict(data, **{key: "-1"})
                with self.assertRaises(gc.InputError) as ctx:
                    gc.compute(**bad)
                self.assertEqual(str(ctx.exception), message)

    def test_c04_blank_and_text(self):
        for bad in ("", "   ", "abc", "1.2.3", "nan", "inf"):
            with self.subTest(value=bad):
                with self.assertRaises(gc.InputError) as ctx:
                    gc.compute(qty=bad, price="3", loss_rate="5", freight="0",
                               other_cost="0", margin_rate="20", market_price="")
                self.assertEqual(str(ctx.exception), "请输入有效数字")

    def test_c04_accepts_signed_and_leading_space(self):
        r = gc.compute(qty=" 1000 ", price="3.0", loss_rate="5", freight="240",
                       other_cost="0", margin_rate="20", market_price="")
        self.assertEqual(r.sellable, Decimal("950"))

    def test_c05_total_cost_zero(self):
        r = gc.compute(qty="100", price="0", loss_rate="0", freight="0",
                       other_cost="0", margin_rate="20", market_price="5")
        self.assertEqual(label_text(r, "sellable"), "100.00 斤")
        self.assertEqual(label_text(r, "total_cost"), "0.00 元")
        self.assertEqual(label_text(r, "unit_cost"), "0.00 元/斤")
        self.assertEqual(label_text(r, "break_even"), "0.00 元/斤")
        self.assertEqual(label_text(r, "target_price"), "0.00 元/斤（赚 20%）")
        self.assertEqual(label_text(r, "expected_profit"), "0.00 元")
        self.assertEqual(label_text(r, "total_profit"), "500.00 元")
        self.assertEqual(label_text(r, "profit_per_jin"), "5.00 元")
        self.assertEqual(label_text(r, "margin"), "无法计算（总成本为 0）")
        self.assertIsNone(r.margin)

    def test_c05_no_infinity_or_nan_in_output(self):
        r = gc.compute(qty="100", price="0", loss_rate="0", freight="0",
                       other_cost="0", margin_rate="20", market_price="5")
        joined = " ".join(text for _k, _l, text in r.display())
        for bad in ("Infinity", "inf", "NaN", "nan", "∞"):
            self.assertNotIn(bad, joined)

    def test_c05_without_market_price(self):
        # 总成本为 0 且没填市场售价：不能因缺反算而报错，也不能显示占位符成数字
        r = gc.compute(qty="100", price="0", loss_rate="0", freight="0",
                       other_cost="0", margin_rate="20", market_price="")
        self.assertFalse(r.has_market_price)
        self.assertIsNone(r.margin_text)
        self.assertEqual(label_text(r, "total_cost"), "0.00 元")


class TestDRepeatAndDisplay(unittest.TestCase):
    """D02 改输入重算：同一入口连续调用互相独立；界面控件渲染（无显示器时跳过）"""

    def test_d02_repeat_calc_independent(self):
        first = a01()
        second = a01(qty="500", price="2", market_price="4")
        third = a01(market_price="3")
        self.assertEqual(first.sellable, Decimal("950"))
        self.assertEqual(second.sellable, Decimal("475"))
        self.assertEqual(third.total_profit, Decimal("-390"))
        self.assertEqual(first.total_profit, None)   # 没填市场售价就没有反算结果

    def test_d02_gui_renders_and_turns_red(self):
        if gc.tk is None:
            self.skipTest("本机没有 tkinter")
        try:
            root = gc.tk.Tk()
        except gc.tk.TclError as exc:               # 无图形会话
            self.skipTest(f"无图形界面：{exc}")
        try:
            root.withdraw()                        # 不弹窗，只验证控件行为
            app = gc.GingerApp(root)

            for key, value in a01_inputs().items():
                app.vars[key].set(value)
            app.on_calc()
            self.assertEqual(app.values["total_cost"].cget("text"), "3,240.00 元")
            self.assertEqual(app.values["expected_profit"].cget("text"), "648.00 元")

            app.vars["market_price"].set("3")      # D02 改输入重算
            app.on_calc()
            self.assertEqual(app.values["total_profit"].cget("text"), "-390.00 元")
            self.assertEqual(app.values["total_profit"].cget("fg"), gc.LOSS_COLOR)
            self.assertEqual(app.values["margin"].cget("fg"), gc.LOSS_COLOR)
            self.assertEqual(app.values["profit_per_jin"].cget("fg"), gc.LOSS_COLOR)
            self.assertEqual(app.values["unit_cost"].cget("fg"), gc.TEXT_COLOR)

            app.vars["market_price"].set("5")      # 回到盈利：红色要撤销
            app.on_calc()
            self.assertEqual(app.values["total_profit"].cget("fg"), gc.TEXT_COLOR)
            self.assertEqual(app.values["margin"].cget("text"), "46.6%（成本利润率）")

            app.vars["qty"].set("0")               # 校验失败：提示 + 不计算
            app.on_calc()
            self.assertEqual(app.status.cget("text"), "进货量必须大于 0")
            self.assertEqual(app.values["total_cost"].cget("text"), "—")
        finally:
            root.destroy()

    def test_e02_no_network_imports(self):
        source = Path(gc.__file__).read_text(encoding="utf-8")
        for module in ("urllib", "requests", "socket", "http.client", "ftplib"):
            self.assertNotIn(f"import {module}", source)
            self.assertNotIn(f"from {module}", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
