# -*- coding: utf-8 -*-
"""R06 / J 组：非法输入必须通过**真实保存控件**提交并取证（J01~J21）。

ACCEPTANCE 统一断言（非法输入类）：
  1. 记录未被写入（表行数不变）
  2. 结果区已清空（不清业务列表）
  3. 程序未崩溃且仍可交互
每条都在真实控件上跑：Entry.delete/insert → Button.invoke → 读 Label/数据库。

J06 是合法输入，单独验证（公斤→斤 1.56175 原文入库）。
运行：python -m unittest tests.test_ui_validation -v
"""

import datetime
import os
import unittest
from tkinter import messagebox
from unittest import mock

from ginger_erp.ui.app import App
from tests.helpers import TempEnv

PURCHASE_HEADER = '日期,供应商,品种,重量(斤),单价(元/斤),运费(元),损耗率(%),备注\n'


def set_entry(entry, value):
    entry.delete(0, 'end')
    entry.insert(0, str(value))


class ValidationUiBase(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()
        self.app = App(self.env.db)
        self.app.withdraw()
        self.errors = []
        self.infos = []
        self._patchers = [
            mock.patch.object(messagebox, 'showerror',
                              side_effect=lambda *a, **k: self.errors.append(a)),
            mock.patch.object(messagebox, 'showinfo',
                              side_effect=lambda *a, **k: self.infos.append(a)),
        ]
        for patcher in self._patchers:
            patcher.start()
        self.app.update_idletasks()

    def tearDown(self):
        for patcher in self._patchers:
            patcher.stop()
        try:
            self.app.destroy()
        except Exception:
            pass
        self.env.close()

    # -- 真实控件 ---------------------------------------------------------
    def fill_purchase(self, date='2025-01-01', supplier='张三', variety='小黄姜',
                      weight='100', price='3', freight='0', loss='0', note=''):
        tab = self.app.purchase_tab
        set_entry(tab.entries['buy_date'], date)
        set_entry(tab.entries['supplier'], supplier)
        set_entry(tab.entries['variety'], variety)
        set_entry(tab.entries['weight_jin'], weight)
        set_entry(tab.entries['unit_price'], price)
        set_entry(tab.entries['freight'], freight)
        set_entry(tab.entries['loss_rate'], loss)
        set_entry(tab.entries['note'], note)
        return tab

    def save_valid(self, **overrides):
        """先存一笔合法记录：让结果区有内容，也建立行数基线。"""
        tab = self.fill_purchase(**overrides)
        tab.btn_save.invoke()
        self.assertEqual(self.errors, [], '合法记录不应报错')
        self.assertNotEqual(tab.preview_var.get(), '', '合法保存后结果区应有内容')
        return tab

    def expect_rejected(self, message, **overrides):
        """真实点保存 → 断言：提示/未入库/结果区清空/仍可交互。"""
        tab = self.save_valid()
        before = self.env.count_purchases()
        preview_before = tab.preview_var.get()
        self.assertNotEqual(preview_before, '')

        self.errors[:] = []
        self.fill_purchase(**overrides)
        tab.btn_save.invoke()

        # ① 结果提示（真实保存控件提交后弹的）
        self.assertEqual(len(self.errors), 1,
                         '应恰好一条错误提示，实际 %r' % (self.errors,))
        text = str(self.errors[0][1])
        self.assertIn(message, text)
        # ② 未被写入
        self.assertEqual(self.env.count_purchases(), before)
        # ③ 结果区已清空（清除的是结果区，不是业务列表）
        self.assertEqual(tab.preview_var.get(), '',
                         '非法输入后结果区必须清空，实际=%r'
                         % tab.preview_var.get())
        self.assertGreaterEqual(tab.table.count(), 1)
        # ④ 程序仍可交互：再真实保存一笔合法记录
        self.app.update()
        self.assertTrue(tab.btn_save.winfo_exists())
        self.errors[:] = []
        self.fill_purchase(supplier='李四')
        tab.btn_save.invoke()
        self.assertEqual(self.errors, [])
        self.assertEqual(self.env.count_purchases(), before + 1)
        self.assertNotEqual(tab.preview_var.get(), '')
        print('\nJ 拒绝=%r | 结果区 %r→%r | 行数 %d→%d→%d（未写入→仍可交互）'
              % (text, preview_before, '', before, before, before + 1))
        return text


class PurchaseValidationUiTest(ValidationUiBase):
    def test_j01_weight_zero(self):
        self.expect_rejected('重量必须大于 0', weight='0')

    def test_j02_price_not_number(self):
        self.expect_rejected('请输入有效数字', price='abc')

    def test_j03_loss_rate_100(self):
        self.expect_rejected('损耗率必须在 0 到 100 之间（不含 100）', loss='100')

    def test_j04_future_date(self):
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        self.expect_rejected('日期不能晚于今天', date=tomorrow)

    def test_j05_weight_four_decimals(self):
        self.expect_rejected('重量最多 3 位小数', weight='1.2345')

    def test_j07_nan_inf(self):
        self.expect_rejected('请输入有效数字', weight='nan')
        self.expect_rejected('请输入有效数字', weight='inf')

    def test_j08_weight_too_large(self):
        self.expect_rejected('重量过大', weight='100001')

    def test_j09_price_too_large(self):
        self.expect_rejected('单价过大', price='10001')

    def test_j10_freight_too_large(self):
        self.expect_rejected('运费过大', freight='100001')

    def test_j11_amount_too_large(self):
        self.expect_rejected('单笔金额过大', weight='1000', price='2000')

    def test_j12_negative_weight(self):
        self.expect_rejected('重量必须大于 0', weight='-5')

    def test_j13_negative_loss(self):
        self.expect_rejected('损耗率必须在 0 到 100 之间', loss='-1')

    def test_j14_supplier_too_long(self):
        self.expect_rejected('供应商最多 50 字', supplier='张' * 60)

    def test_j15_bad_date(self):
        self.expect_rejected('日期格式应为 YYYY-MM-DD', date='2026-13-45')

    def test_j16_empty_supplier(self):
        self.expect_rejected('请填写供应商', supplier='   ')

    def test_j17_negative_price(self):
        self.expect_rejected('单价必须大于 0', price='-3')

    def test_j18_negative_freight(self):
        self.expect_rejected('运费不能为负数', freight='-10')

    def test_j19_decimals(self):
        self.expect_rejected('单价最多 4 位小数', price='3.12345')
        self.expect_rejected('运费最多 2 位小数', freight='1.234')
        self.expect_rejected('损耗率最多 2 位小数', loss='5.123')

    def test_j20_note_too_long(self):
        self.expect_rejected('备注最多 200 字', note='备' * 250)

    def test_j21_negative_inf(self):
        self.expect_rejected('请输入有效数字', price='-inf')


class KilogramUiTest(ValidationUiBase):
    """J06：合法输入，必须真实保存成功且原文入库为 1.56175。"""

    def test_j06_ui_kilogram_keeps_five_decimals(self):
        tab = self.app.sale_tab
        set_entry(tab.entries['sell_date'], '2025-12-02')
        set_entry(tab.entries['customer'], '李四')
        set_entry(tab.entries['variety'], '小黄姜')
        set_entry(tab.entries['weight_jin'], '10')
        set_entry(tab.entries['unit_price'], '3.1235')
        tab.vars['price_unit'].set('元/公斤')
        self.app.update()
        before = self.env.count_sales()
        tab.btn_save.invoke()
        self.assertEqual(self.errors, [])
        self.assertEqual(self.env.count_sales(), before + 1)
        with self.env.db.read() as conn:
            stored = conn.execute(
                'SELECT unit_price FROM sales ORDER BY id DESC LIMIT 1').fetchone()[0]
        self.assertEqual(stored, '1.56175')
        self.assertEqual(tab.rows[-1]['unit_price'], '1.56175')
        # 界面提示按 2 位显示属展示格式；这里以数据库原文与列表原始值为准
        self.assertIn('元/斤入库', tab.preview_var.get())
        print('\nJ06 公斤价 3.1235 → 入库原文=%r（5 位，未截断为 1.5618）'
              % stored)
        print('J06 界面提示=%r' % tab.preview_var.get())


if __name__ == '__main__':
    unittest.main(verbosity=2)
