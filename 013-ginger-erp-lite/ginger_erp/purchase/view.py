# -*- coding: utf-8 -*-
"""进货界面：录入 / 列表 / 筛选 / 删除 / CSV 导入导出。

约束：本文件不写 SQL、不 open() 文件，全部经 repo / importer 间接完成。
"""

import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..core import calc, db as dbmod, model
from ..core.csvread import CsvImportError
from ..ui.widgets import DataTable, labeled_entry
from . import importer, repo

COLUMNS = [
    ('id', 'ID', 50),
    ('buy_date', '日期', 100),
    ('supplier', '供应商', 110),
    ('variety', '品种', 100),
    ('weight_jin', '重量(斤)', 90),
    ('unit_price', '单价(元/斤)', 100),
    ('freight', '运费(元)', 80),
    ('loss_rate', '损耗率(%)', 90),
    ('sellable', '可卖量(斤)', 100),
    ('note', '备注', 160),
]


class PurchaseTab(ttk.Frame):
    def __init__(self, master, app):
        ttk.Frame.__init__(self, master, padding=6)
        self.app = app
        self.db = app.db
        self.vars = {}
        self.entries = {}
        self.rows = []
        self._build_form()
        self._build_filter()
        self._build_table()
        self.refresh()

    # -- 布局 -------------------------------------------------------------
    def _build_form(self):
        form = ttk.LabelFrame(self, text='进货录入', padding=6)
        form.grid(row=0, column=0, sticky='ew', pady=(0, 6))

        today = datetime.date.today().isoformat()
        defaults = [
            ('buy_date', '日期', today),
            ('supplier', '供应商', ''),
            ('variety', '品种', ''),
            ('weight_jin', '重量(斤)', ''),
            ('unit_price', '单价(元/斤)', ''),
            ('freight', '运费(元)', '0'),
            ('loss_rate', '损耗率(%)', '0'),
            ('note', '备注', ''),
        ]
        for index, (key, label, default) in enumerate(defaults):
            row = index // 4
            column = (index % 4) * 2
            var = tk.StringVar(value=default)
            entry = labeled_entry(form, row, column, label, var)
            self.vars[key] = var
            self.entries[key] = entry

        buttons = ttk.Frame(form)
        buttons.grid(row=2, column=0, columnspan=8, sticky='w', pady=(6, 0))
        self.btn_save = ttk.Button(buttons, text='保存', command=self.on_save)
        self.btn_save.pack(side='left', padx=4)
        self.btn_clear = ttk.Button(buttons, text='清空表单', command=self.on_clear)
        self.btn_clear.pack(side='left', padx=4)
        self.preview_var = tk.StringVar(value='')
        self.preview_label = tk.Label(buttons, textvariable=self.preview_var,
                                      fg='#1F6F3F', anchor='w')
        self.preview_label.pack(side='left', padx=10)

    def _build_filter(self):
        bar = ttk.LabelFrame(self, text='筛选（日期范围 / 供应商 / 品种，三条件 AND）', padding=6)
        bar.grid(row=1, column=0, sticky='ew', pady=(0, 6))
        self.vars['f_from'] = tk.StringVar()
        self.vars['f_to'] = tk.StringVar()
        self.vars['f_supplier'] = tk.StringVar()
        self.vars['f_variety'] = tk.StringVar()
        self.entries['f_from'] = labeled_entry(bar, 0, 0, '起始日期', self.vars['f_from'], 12)
        self.entries['f_to'] = labeled_entry(bar, 0, 2, '结束日期', self.vars['f_to'], 12)
        self.entries['f_supplier'] = labeled_entry(bar, 0, 4, '供应商', self.vars['f_supplier'], 12)
        self.entries['f_variety'] = labeled_entry(bar, 0, 6, '品种', self.vars['f_variety'], 12)

        self.btn_query = ttk.Button(bar, text='查询', command=self.on_query)
        self.btn_query.grid(row=1, column=0, padx=4, pady=(4, 0), sticky='w')
        self.btn_reset = ttk.Button(bar, text='重置', command=self.on_reset)
        self.btn_reset.grid(row=1, column=1, padx=4, pady=(4, 0), sticky='w')
        self.btn_delete = ttk.Button(bar, text='删除选中', command=self.on_delete)
        self.btn_delete.grid(row=1, column=2, padx=4, pady=(4, 0), sticky='w')
        self.btn_import = ttk.Button(bar, text='导入 CSV', command=self.on_import)
        self.btn_import.grid(row=1, column=3, padx=4, pady=(4, 0), sticky='w')
        self.btn_export = ttk.Button(bar, text='导出 CSV', command=self.on_export)
        self.btn_export.grid(row=1, column=4, padx=4, pady=(4, 0), sticky='w')

    def _build_table(self):
        self.table = DataTable(self, height=14, scale=self.app.scale)
        self.table.grid(row=2, column=0, sticky='nsew')
        self.table.set_columns(COLUMNS)
        self.rowconfigure(2, weight=1)
        self.columnconfigure(0, weight=1)

    # -- 数据 -------------------------------------------------------------
    def collect(self):
        return {
            'buy_date': self.vars['buy_date'].get(),
            'supplier': self.vars['supplier'].get(),
            'variety': self.vars['variety'].get(),
            'weight_jin': self.vars['weight_jin'].get(),
            'unit_price': self.vars['unit_price'].get(),
            'freight': self.vars['freight'].get(),
            'loss_rate': self.vars['loss_rate'].get(),
            'note': self.vars['note'].get(),
        }

    def fill(self, rows):
        self.rows = list(rows)
        self.table.clear()
        for row in self.rows:
            sellable = calc.sellable_qty(row['weight_jin'], row['loss_rate'])
            self.table.add((
                row['id'], row['buy_date'], row['supplier'], row['variety'],
                model.fmt_weight(row['weight_jin']),
                model.fmt_price(row['unit_price']),
                model.fmt_money(row['freight']),
                model.fmt_pct(row['loss_rate']) if row['loss_rate'] not in ('0', '0.0', '0.00') else '0',
                model.fmt_weight(sellable),
                row['note'] or '',
            ))
        self.table.refresh()

    def refresh(self):
        self.fill(repo.query(self.db, limit=100))

    # -- 动作 -------------------------------------------------------------
    def on_save(self):
        self.preview_var.set('')
        values = self.collect()
        try:
            row = repo.save_purchase(self.db, values)
        except model.ValidationError as exc:
            messagebox.showerror('输入有误', str(exc), parent=self)
            return None
        except dbmod.ReadOnlyError:
            self.app.show_readonly_message()
            return None
        self.preview_var.set('可卖量 %s 斤 ／ 总成本 %s 元' % (
            model.fmt_weight(calc.sellable_qty(row['weight_jin'], row['loss_rate'])),
            model.fmt_money(calc.purchase_cost(
                row['weight_jin'], row['unit_price'], row['freight'])),
        ))
        self.refresh()
        self.app.set_status('已保存进货记录 #%d' % row['id'])
        return row

    def on_clear(self):
        for key in ('supplier', 'variety', 'weight_jin', 'unit_price', 'note'):
            self.vars[key].set('')
        self.vars['freight'].set('0')
        self.vars['loss_rate'].set('0')
        self.vars['buy_date'].set(datetime.date.today().isoformat())
        self.preview_var.set('')

    def _filter_values(self):
        date_from = self.vars['f_from'].get().strip() or None
        date_to = self.vars['f_to'].get().strip() or None
        if date_from:
            date_from = model.parse_date(date_from)
        if date_to:
            date_to = model.parse_date(date_to)
        supplier = self.vars['f_supplier'].get().strip() or None
        variety = self.vars['f_variety'].get().strip() or None
        return date_from, date_to, supplier, variety

    def on_query(self):
        try:
            date_from, date_to, supplier, variety = self._filter_values()
        except model.ValidationError as exc:
            messagebox.showerror('筛选条件有误', str(exc), parent=self)
            return
        if date_from or date_to or supplier or variety:
            rows = repo.query(self.db, date_from=date_from, date_to=date_to,
                              supplier=supplier, variety=variety)
        else:
            rows = repo.query(self.db, limit=100)
        self.fill(rows)
        self.app.set_status('查询到 %d 条进货记录' % len(rows))

    def on_reset(self):
        for key in ('f_from', 'f_to', 'f_supplier', 'f_variety'):
            self.vars[key].set('')
        self.refresh()

    def on_delete(self):
        if self.db.read_only:
            self.app.show_readonly_message()
            return
        values = self.table.selected_values()
        if not values:
            messagebox.showinfo('提示', '请先选中一行', parent=self)
            return
        record_id = int(values[0])
        if not messagebox.askyesno('确认删除',
                                   '确定删除选中的进货记录（ID=%s）吗？' % record_id,
                                   parent=self):
            return
        try:
            repo.delete_purchase(self.db, record_id)
        except dbmod.ReadOnlyError:
            self.app.show_readonly_message()
            return
        self.refresh()
        self.app.set_status('已删除进货记录 #%s' % record_id)

    def on_import(self):
        path = filedialog.askopenfilename(
            parent=self, title='选择进货 CSV 文件',
            filetypes=[('CSV 文件', '*.csv'), ('所有文件', '*.*')])
        if not path:
            return
        try:
            result = importer.import_file(self.db, path)
        except CsvImportError as exc:
            messagebox.showerror('导入失败', str(exc), parent=self)
            self.app.set_status('导入失败：%s' % exc, 'error')
            return
        except dbmod.ReadOnlyError:
            self.app.show_readonly_message()
            return
        if result.failed:
            messagebox.showerror('导入失败（整批回滚）', result.message(), parent=self)
            self.app.set_status('导入失败：共 %d 行，失败 %d 行'
                                % (result.total, result.failed), 'error')
        else:
            messagebox.showinfo('导入成功', result.message(), parent=self)
            self.app.set_status(result.message())
        self.refresh()

    def on_export(self):
        if not self.rows:
            messagebox.showinfo('提示', '当前列表没有数据', parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self, title='导出进货列表', defaultextension='.csv',
            filetypes=[('CSV 文件', '*.csv')])
        if not path:
            return
        data = []
        for row in self.rows:
            data.append([
                row['id'], row['buy_date'], row['supplier'], row['variety'],
                model.fmt_weight(row['weight_jin']),
                model.fmt_price(row['unit_price']),
                model.fmt_money(row['freight']),
                model.fmt_pct(row['loss_rate']),
                model.fmt_weight(calc.sellable_qty(row['weight_jin'], row['loss_rate'])),
                row['note'] or '',
            ])
        count = repo.export_csv(path, data)
        self.app.set_status('已导出 %d 行到 %s' % (count, path))
