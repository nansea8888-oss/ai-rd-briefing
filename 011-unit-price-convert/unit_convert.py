#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""斤 <-> 公斤 价格换算器（SPEC-v0.2 / TASK-T01 实现）

计算口径（规格 §2、§4，已冻结）：
    1 公斤 = 2 斤
    公斤价 = 斤价 * 2
    斤价   = 公斤价 / 2

精度（规格 §4.2）：
    Decimal 全程参与，中间不提前舍入，
    只在显示时 quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)。

运行环境（规格 §6）：
    Python 3.9+，零 pip 依赖，零网络，零数据落盘。
"""

from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

try:                      # 纯计算层不依赖 tkinter，缺失时仍可跑单元测试
    import tkinter as tk
except ImportError:       # pragma: no cover - 仅在未装 tkinter 的环境触发
    tk = None

APP_TITLE = '斤 ↔ 公斤 价格换算'

UNIT_JIN = '元/斤'
UNIT_KG = '元/公斤'

PRICE_MAX = Decimal('1000000')
CENT = Decimal('0.01')
TWO = Decimal(2)

ERR_EMPTY = '请输入价格'
ERR_NOT_A_NUMBER = '请输入有效数字'
ERR_NOT_POSITIVE = '价格必须大于 0'
ERR_TOO_LARGE = '价格过大（上限 100 万）'

PLACEHOLDER = '—'

HINT_TEXT = '输入价格后自动换算，无需点按钮'


class InputError(ValueError):
    """输入不合法（消息可直接展示给用户）。"""


# --------------------------------------------------------------------------
# 纯计算层：可单元测试，不依赖 tkinter
# --------------------------------------------------------------------------
def parse_price(raw):
    """把用户输入解析成 Decimal，并做范围校验。

    规格 §5 / TASK-T01 §4.2：必须直接用 Decimal(raw) 与 Decimal.is_finite()，
    禁止先 float()（会丢精度），禁止 math.isfinite(float(raw))。
    """
    s = (raw or '').strip()
    if not s:
        raise InputError(ERR_EMPTY)
    try:
        d = Decimal(s)
    except (InvalidOperation, ValueError, TypeError):
        raise InputError(ERR_NOT_A_NUMBER)
    if not d.is_finite():                     # 拦 NaN / Infinity / -Infinity
        raise InputError(ERR_NOT_A_NUMBER)
    if d <= 0:
        raise InputError(ERR_NOT_POSITIVE)
    if d >= PRICE_MAX:
        raise InputError(ERR_TOO_LARGE)
    return d


def convert(price, unit):
    """返回 (元/斤 精确值, 元/公斤 精确值)，均为 Decimal，不做舍入。"""
    if unit == UNIT_JIN:
        jin = price
        kg = price * TWO
    elif unit == UNIT_KG:
        kg = price
        jin = price / TWO
    else:
        raise ValueError('未知单位: %r' % (unit,))
    return jin, kg


def fmt2(value):
    """显示用：ROUND_HALF_UP 保留 2 位小数（禁止内置 round()）。"""
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def compute(raw, unit):
    """把字符串输入直接算成两行显示文本。

    返回 (元/斤 文本, 元/公斤 文本)。
    输入非法时抛 InputError，由调用方负责清空旧结果。
    """
    jin, kg = convert(parse_price(raw), unit)
    return fmt2(jin), fmt2(kg)


# --------------------------------------------------------------------------
# 界面层
# --------------------------------------------------------------------------
class ConverterApp(object):
    """tkinter 界面。实时更新：输入变化 / 切换单位立即重算。"""

    FONT_TITLE = ('Microsoft YaHei UI', 13, 'bold')
    FONT_LABEL = ('Microsoft YaHei UI', 11)
    FONT_ENTRY = ('Consolas', 15)
    FONT_RESULT = ('Consolas', 17)
    FONT_RESULT_HL = ('Consolas', 17, 'bold')
    FONT_SMALL = ('Microsoft YaHei UI', 9)

    C_HL = '#0B3D91'      # 当前单位：深色
    C_NORMAL = '#7A7A7A'  # 另一个单位：正常灰
    C_ERR = '#C62828'
    C_OK = '#2E7D32'
    C_BG = '#F5F7FA'
    C_CARD = '#FFFFFF'

    def __init__(self, master):
        if tk is None:
            raise RuntimeError('缺少 tkinter，无法启动界面（请安装自带 tkinter 的 Python 3.9+）')
        self.master = master
        master.title(APP_TITLE)
        master.configure(bg=self.C_BG)
        master.resizable(False, False)

        self.var_price = tk.StringVar(master, value='')
        self.var_unit = tk.StringVar(master, value=UNIT_JIN)
        self.var_jin = tk.StringVar(master, value=PLACEHOLDER)
        self.var_kg = tk.StringVar(master, value=PLACEHOLDER)
        self.var_msg = tk.StringVar(master, value=HINT_TEXT)

        self._build()
        # 实时更新：每次输入框内容变化（键盘、粘贴、程序写入）都立刻重算
        self._trace = self.var_price.trace_add('write', self._on_price_changed)
        # 切换单位也立刻重算
        self.var_unit.trace_add('write', self._on_unit_changed)

        self.entry.focus_set()
        self.entry.icursor('end')
        self.recalc()      # 启动即按当前（空）输入算一次 -> 显示「请输入价格」

    # ---------------- 布局 ----------------
    def _build(self):
        pad = {'padx': 18}
        tk.Label(self.master, text=APP_TITLE, font=self.FONT_TITLE,
                 bg=self.C_BG, fg='#1A1A1A').grid(
            row=0, column=0, columnspan=3, sticky='w', padx=18, pady=(14, 6))

        form = tk.Frame(self.master, bg=self.C_BG)
        form.grid(row=1, column=0, columnspan=3, sticky='we', **pad)

        tk.Label(form, text='价格', font=self.FONT_LABEL,
                 bg=self.C_BG).grid(row=0, column=0, sticky='w')
        # 输入框：所有换算都由它的内容驱动（trace_add 监听）
        self.entry = tk.Entry(form, textvariable=self.var_price,
                              font=self.FONT_ENTRY, width=16, justify='right',
                              relief='solid', bd=1, highlightthickness=1)
        self.entry.grid(row=0, column=1, sticky='we', padx=(8, 0), pady=(4, 2))
        tk.Label(form, text='元', font=self.FONT_LABEL,
                 bg=self.C_BG).grid(row=0, column=2, sticky='w', padx=(6, 0))
        form.grid_columnconfigure(1, weight=1)

        unit_row = tk.Frame(form, bg=self.C_BG)
        unit_row.grid(row=1, column=0, columnspan=3, sticky='w', pady=(8, 2))
        tk.Label(unit_row, text='单位', font=self.FONT_LABEL,
                 bg=self.C_BG).pack(side='left')
        self.rb_jin = tk.Radiobutton(
            unit_row, text=UNIT_JIN, value=UNIT_JIN, variable=self.var_unit,
            font=self.FONT_LABEL, bg=self.C_BG, activebackground=self.C_BG,
            takefocus=True)
        self.rb_jin.pack(side='left', padx=(10, 0))
        self.rb_kg = tk.Radiobutton(
            unit_row, text=UNIT_KG, value=UNIT_KG, variable=self.var_unit,
            font=self.FONT_LABEL, bg=self.C_BG, activebackground=self.C_BG,
            takefocus=True)
        self.rb_kg.pack(side='left', padx=(12, 0))

        card = tk.Frame(self.master, bg=self.C_CARD, relief='solid', bd=1)
        card.grid(row=2, column=0, columnspan=3, sticky='we',
                  padx=18, pady=(10, 4))

        self.lbl_jin = tk.Label(card, textvariable=self.var_jin,
                                font=self.FONT_RESULT_HL, bg=self.C_CARD,
                                fg=self.C_HL, anchor='e', width=12)
        self.lbl_jin.grid(row=0, column=0, sticky='e', padx=(14, 6), pady=(10, 2))
        self.unit_jin_lbl = tk.Label(card, text=UNIT_JIN, font=self.FONT_LABEL,
                                     bg=self.C_CARD, fg=self.C_HL, anchor='w')
        self.unit_jin_lbl.grid(row=0, column=1, sticky='w', padx=(0, 14))

        self.lbl_kg = tk.Label(card, textvariable=self.var_kg,
                               font=self.FONT_RESULT, bg=self.C_CARD,
                               fg=self.C_NORMAL, anchor='e', width=12)
        self.lbl_kg.grid(row=1, column=0, sticky='e', padx=(14, 6), pady=(2, 10))
        self.unit_kg_lbl = tk.Label(card, text=UNIT_KG, font=self.FONT_LABEL,
                                    bg=self.C_CARD, fg=self.C_NORMAL, anchor='w')
        self.unit_kg_lbl.grid(row=1, column=1, sticky='w', padx=(0, 14))

        self.lbl_msg = tk.Label(self.master, textvariable=self.var_msg,
                                font=self.FONT_SMALL, bg=self.C_BG,
                                fg=self.C_NORMAL, anchor='w')
        self.lbl_msg.grid(row=3, column=0, columnspan=3, sticky='we',
                          padx=18, pady=(2, 14))

        self.master.bind('<Escape>', lambda e: self.master.destroy())

    # ---------------- 实时更新 ----------------
    def _on_price_changed(self, *_args):
        self.recalc()

    def _on_unit_changed(self, *_args):
        self.recalc()

    def recalc(self):
        """唯一的结果更新入口：合法->显示两个价，非法->清空 + 提示。"""
        raw = self.var_price.get()
        unit = self.var_unit.get()
        try:
            jin_txt, kg_txt = compute(raw, unit)
        except InputError as exc:
            self._show_empty()
            self._set_msg(str(exc), error=True)
            return
        self.var_jin.set(jin_txt)
        self.var_kg.set(kg_txt)
        self._set_msg(HINT_TEXT, error=False)
        self._apply_highlight(unit)

    def _show_empty(self):
        """非法输入：清空旧结果，绝不保留上一次的数字。"""
        self.var_jin.set(PLACEHOLDER)
        self.var_kg.set(PLACEHOLDER)
        self._apply_highlight(self.var_unit.get())

    def _set_msg(self, text, error):
        self.var_msg.set(text)
        self.lbl_msg.configure(fg=self.C_ERR if error else self.C_OK)

    def _apply_highlight(self, unit):
        """当前单位的那个价格：加粗 + 深色；另一个正常。"""
        if unit == UNIT_JIN:
            self.lbl_jin.configure(font=self.FONT_RESULT_HL, fg=self.C_HL)
            self.unit_jin_lbl.configure(fg=self.C_HL,
                                        font=('Microsoft YaHei UI', 11, 'bold'))
            self.lbl_kg.configure(font=self.FONT_RESULT, fg=self.C_NORMAL)
            self.unit_kg_lbl.configure(fg=self.C_NORMAL, font=self.FONT_LABEL)
        else:
            self.lbl_kg.configure(font=self.FONT_RESULT_HL, fg=self.C_HL)
            self.unit_kg_lbl.configure(fg=self.C_HL,
                                       font=('Microsoft YaHei UI', 11, 'bold'))
            self.lbl_jin.configure(font=self.FONT_RESULT, fg=self.C_NORMAL)
            self.unit_jin_lbl.configure(fg=self.C_NORMAL, font=self.FONT_LABEL)


def main():
    if tk is None:
        raise SystemExit('缺少 tkinter：请使用自带 tkinter 的 Python 3.9+ 运行本程序')
    root = tk.Tk()
    ConverterApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
