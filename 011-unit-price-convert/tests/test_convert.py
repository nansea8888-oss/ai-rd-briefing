#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/test_convert.py —— 覆盖 ACCEPTANCE.md 的 A01~A04、B01~B02、C01~C05，
外加 D01~D03（真实控件操作，非直接调函数）、E02（高亮）、以及
TASK-T01 §四「禁止 float() / 禁止内置 round()」的源码守卫。

运行：python -m unittest discover -s tests -v
"""

import io
import os
import re
import sys
import tokenize
import unittest
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import unit_convert as uc   # noqa: E402


# ---------------------------------------------------------------- 基础用例
class TestConvertCorrectness(unittest.TestCase):
    """A01~A04 换算正确性（全 BLOCKER）。"""

    def test_A01_8_yuan_per_kg(self):
        self.assertEqual(uc.compute('8', uc.UNIT_KG), ('4.00', '8.00'))

    def test_A02_4_yuan_per_jin(self):
        self.assertEqual(uc.compute('4', uc.UNIT_JIN), ('4.00', '8.00'))

    def test_A03_2_35_yuan_per_jin(self):
        self.assertEqual(uc.compute('2.35', uc.UNIT_JIN), ('2.35', '4.70'))

    def test_A04_3_65_yuan_per_kg(self):
        self.assertEqual(uc.compute('3.65', uc.UNIT_KG), ('1.83', '3.65'))


class TestRounding(unittest.TestCase):
    """B01/B02 舍入（ROUND_HALF_UP，中间不舍入）。"""

    def test_B01_half_up_not_bankers(self):
        jin, kg = uc.convert(uc.parse_price('3.65'), uc.UNIT_KG)
        self.assertEqual(jin, Decimal('1.825'))       # 精确中间值
        self.assertEqual(uc.fmt2(jin), '1.83')        # 不是 1.82
        self.assertNotEqual(uc.fmt2(jin), '1.82')

    def test_B02_1_005_per_kg(self):
        jin, _ = uc.convert(uc.parse_price('1.005'), uc.UNIT_KG)
        self.assertEqual(jin, Decimal('0.5025'))
        self.assertEqual(uc.fmt2(jin), '0.50')        # 不是 0.51，也不是 0.500

    def test_quantize_uses_half_up_object(self):
        # 与内置 round() 的银行家舍入行为对比，证明走的是 ROUND_HALF_UP
        self.assertEqual(uc.fmt2(Decimal('2.675')), '2.68')   # round() 会给 2.67
        self.assertEqual(uc.fmt2(Decimal('0.125')), '0.13')   # round() 会给 0.12
        self.assertEqual(Decimal('2.675').quantize(Decimal('0.01'),
                                                   rounding=ROUND_HALF_UP),
                         Decimal('2.68'))

    def test_no_premature_rounding_in_middle(self):
        # 0.35/2 = 0.175 -> 0.18；若先 float 会得 0.1749999 -> 0.17
        self.assertEqual(uc.compute('0.35', uc.UNIT_KG)[0], '0.18')

    def test_two_decimals_always(self):
        self.assertEqual(uc.fmt2(Decimal('8')), '8.00')
        self.assertEqual(uc.fmt2(Decimal('1.5')), '1.50')
        self.assertEqual(uc.fmt2(Decimal('0.004')), '0.00')


class TestInputValidation(unittest.TestCase):
    """C01~C05 输入校验。"""

    def _err(self, raw, unit=uc.UNIT_JIN):
        with self.assertRaises(uc.InputError) as ctx:
            uc.compute(raw, unit)
        return str(ctx.exception)

    def test_C01_empty(self):
        for raw in ('', '   ', '\t', None):
            self.assertEqual(self._err(raw), uc.ERR_EMPTY, repr(raw))

    def test_C02_not_a_number(self):
        for raw in ('abc', '1.2.3', '1,5', 'abc123', '1e', '--3', '元'):
            self.assertEqual(self._err(raw), uc.ERR_NOT_A_NUMBER, repr(raw))

    def test_C03_not_positive(self):
        for raw in ('0', '0.0', '0.00', '-5', '-0.001', '-1000000'):
            self.assertEqual(self._err(raw), uc.ERR_NOT_POSITIVE, repr(raw))

    def test_C04_nan_inf_rejected_no_nan_displayed(self):
        for raw in ('nan', 'NaN', 'inf', '-inf', 'Infinity', '-Infinity',
                    'snan', 'INF', 'nan '):
            self.assertEqual(self._err(raw), uc.ERR_NOT_A_NUMBER, repr(raw))
        # 任何合法结果里都不可能出现 nan / inf 字样
        for raw in ('1', '3.65', '999999.99'):
            for unit in (uc.UNIT_JIN, uc.UNIT_KG):
                jin, kg = uc.compute(raw, unit)
                self.assertNotIn('nan', jin.lower() + kg.lower())
                self.assertNotIn('inf', jin.lower() + kg.lower())

    def test_C05_too_large(self):
        for raw in ('2000000', '1000000', '1000000.01', '1e7'):
            self.assertEqual(self._err(raw), uc.ERR_TOO_LARGE, repr(raw))

    def test_range_boundaries_ok(self):
        self.assertEqual(uc.compute('999999.99', uc.UNIT_JIN), ('999999.99',
                                                               '1999999.98'))
        self.assertEqual(uc.compute('0.01', uc.UNIT_KG), ('0.01', '0.01'))

    def test_decimal_parsing_not_float(self):
        # 0.1+0.2 类误差在 float 下会出现 0.30000000000000004，Decimal 不会
        jin, _ = uc.convert(uc.parse_price('0.3'), uc.UNIT_KG)
        self.assertEqual(jin, Decimal('0.15'))
        self.assertIsInstance(uc.parse_price('1.1'), Decimal)


# ---------------------------------------------------------------- 源码守卫
def code_only(src):
    """去掉注释与字符串字面量，只留可执行代码，避免文档里的示例词触发误报。"""
    keep = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type in (tokenize.COMMENT, tokenize.STRING):
            continue
        if tok.type in (tokenize.NAME, tokenize.OP, tokenize.NUMBER):
            keep.append(tok.string)
        else:
            keep.append(' ')
    return ' '.join(keep)


class TestSourceConstraints(unittest.TestCase):
    """F02 类静态守卫：零网络、不用 float()、不用内置 round()。"""

    SRC_PATH = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), 'unit_convert.py')

    def setUp(self):
        with io.open(self.SRC_PATH, 'r', encoding='utf-8') as fh:
            self.src = fh.read()
        self.code = code_only(self.src)

    def test_no_network_import(self):
        for bad in ('import socket', 'import urllib', 'import http',
                    'import requests', 'from socket', 'from urllib',
                    'from http'):
            self.assertNotIn(bad, self.code, bad)

    def test_no_float_conversion(self):
        self.assertIsNone(re.search(r'\bfloat\s*\(', self.code),
                          '禁止 float()，必须用 Decimal(raw)')
        self.assertNotIn('math.isfinite', self.code)

    def test_no_builtin_round(self):
        self.assertIsNone(re.search(r'(?<![\w.])round\s*\(', self.code),
                          '禁止内置 round()，必须用 quantize(ROUND_HALF_UP)')
        self.assertIn('ROUND_HALF_UP', self.code)

    def test_no_file_writing(self):
        for bad in ('open(', 'json.dump', 'sqlite3', 'os.remove',
                    'pathlib', 'shutil'):
            self.assertNotIn(bad, self.code, bad)


# ---------------------------------------------------------------- UI 层
def _tk_available():
    if uc.tk is None:
        return False
    try:
        root = uc.tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


TK_OK = _tk_available()


@unittest.skipUnless(TK_OK, '无可用显示环境或 tkinter')
class TestRealtimeUI(unittest.TestCase):
    """D01~D03 / E02：驱动真实控件（Entry、Radiobutton），不直接调 compute。"""

    def setUp(self):
        self.root = uc.tk.Tk()
        self.root.withdraw()
        self.app = uc.ConverterApp(self.root)
        self.root.update_idletasks()

    def tearDown(self):
        self.root.destroy()

    def _type(self, text):
        """模拟「用户改输入框」：先清空再插入，走 Entry 的真实编辑路径。"""
        self.app.entry.delete(0, 'end')
        if text:
            self.app.entry.insert(0, text)
        self.root.update_idletasks()

    def test_D01_realtime_without_button(self):
        self.assertEqual(self.app.var_jin.get(), uc.PLACEHOLDER)
        self._type('4')
        self.assertEqual((self.app.var_jin.get(), self.app.var_kg.get()),
                         ('4.00', '8.00'))
        self._type('4.2')                      # 连续编辑，无需点任何按钮
        self.assertEqual((self.app.var_jin.get(), self.app.var_kg.get()),
                         ('4.20', '8.40'))

    def test_D02_switch_unit_recalcs(self):
        self._type('4')
        self.assertEqual((self.app.var_jin.get(), self.app.var_kg.get()),
                         ('4.00', '8.00'))
        self.app.rb_kg.invoke()                # 真实点击单选按钮
        self.root.update_idletasks()
        self.assertEqual(self.app.var_unit.get(), uc.UNIT_KG)
        self.assertEqual((self.app.var_jin.get(), self.app.var_kg.get()),
                         ('2.00', '4.00'))
        self.app.rb_jin.invoke()
        self.root.update_idletasks()
        self.assertEqual((self.app.var_jin.get(), self.app.var_kg.get()),
                         ('4.00', '8.00'))

    def test_D03_clear_resets_to_placeholder(self):
        self._type('8')
        self.assertEqual(self.app.var_kg.get(), '16.00')
        self._type('')                          # 清空输入框
        self.assertEqual(self.app.var_jin.get(), uc.PLACEHOLDER)
        self.assertEqual(self.app.var_kg.get(), uc.PLACEHOLDER)
        self.assertEqual(self.app.var_msg.get(), uc.ERR_EMPTY)

    def test_C_ui_invalid_clears_previous_result(self):
        self._type('8')                        # 默认单位 元/斤 -> 8.00 / 16.00
        self.assertEqual(self.app.var_jin.get(), '8.00')
        for raw, msg in (('abc', uc.ERR_NOT_A_NUMBER),
                         ('0', uc.ERR_NOT_POSITIVE),
                         ('nan', uc.ERR_NOT_A_NUMBER),
                         ('inf', uc.ERR_NOT_A_NUMBER),
                         ('-inf', uc.ERR_NOT_A_NUMBER),
                         ('2000000', uc.ERR_TOO_LARGE)):
            self._type(raw)
            self.assertEqual(self.app.var_jin.get(), uc.PLACEHOLDER, raw)
            self.assertEqual(self.app.var_kg.get(), uc.PLACEHOLDER, raw)
            self.assertEqual(self.app.var_msg.get(), msg, raw)
            self.assertNotIn('nan', self.app.var_jin.get().lower())
            self.assertNotIn('inf', self.app.var_kg.get().lower())

    def test_E02_highlight_follows_unit(self):
        self._type('4')
        jin_font = str(self.app.lbl_jin.cget('font'))
        kg_font = str(self.app.lbl_kg.cget('font'))
        self.assertIn('bold', jin_font)
        self.assertNotIn('bold', kg_font)
        self.assertEqual(str(self.app.lbl_jin.cget('fg')), uc.ConverterApp.C_HL)
        self.assertEqual(str(self.app.lbl_kg.cget('fg')),
                         uc.ConverterApp.C_NORMAL)

        self.app.rb_kg.invoke()
        self.root.update_idletasks()
        self.assertIn('bold', str(self.app.lbl_kg.cget('font')))
        self.assertNotIn('bold', str(self.app.lbl_jin.cget('font')))
        self.assertEqual(str(self.app.lbl_kg.cget('fg')), uc.ConverterApp.C_HL)
        self.assertEqual(str(self.app.lbl_jin.cget('fg')),
                         uc.ConverterApp.C_NORMAL)

    def test_E01_title_mentions_both_units(self):
        self.assertIn('斤', self.root.title() or uc.APP_TITLE)
        self.assertIn('公斤', uc.APP_TITLE)


if __name__ == '__main__':
    unittest.main(verbosity=2)
