# -*- coding: utf-8 -*-
"""销售界面：录入（斤价/公斤价）/ 列表 / 筛选 / 删除 / CSV 导入导出。"""

import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..core import calc, db as dbmod, model
from ..core.csvread import CsvImportError
from ..purchase import repo as purchase_repo
from ..ui.widgets import DataTable, labeled_combo, labeled_entry
from . import importer, repo

COLUMNS = [
    ('id', 'ID', 50),
    ('sell_date', '日期', 100),
    ('customer', '客户', 110),
    ('variety', '品种', 100),
    ('weight_jin', '重量(斤)', 90),
    ('unit_price', '单价(元/斤)', 100),
    ('amount', '销售额(元)', 100),
    ('cost', '销售成本(元)', 110),
    ('profit', '毛利(元)', 100),
    ('flag', '成本标记', 110),
    ('note', '备注', 140),
]

FLAG_TEXT = {
    calc.FLAG_EXACT: '精确',
    calc.FLAG_ESTIMATED: '估算',
    calc.FLAG_UNKNOWN: '成本未知',
}


class SaleTab(ttk.Frame):
    def __init__(self, master, app):
        ttk.Frame.__init__(self, master, padding=6)
        self.app = app
        self.db = app.db
        self.vars = {}
        self.entries = {}
        self.rows = []
        self._replay = None
        self._build_form()
        self._build_filter()
        self._build_table()

    # -- 布局 -------------------------------------------------------------
    def _build_form(self):
        form = ttk.LabelFrame(self, text='销售录入', padding=6)
        form.grid(row=0, column=0, sticky='ew', pady=(0, 6))

        today = datetime.date.today().isoformat()
        self.vars['sell_date'] = tk.StringVar(value=today)
        self.vars['customer'] = tk.StringVar()
        self.vars['variety'] = tk.StringVar()
        self.vars['weight_jin'] = tk.StringVar()
        self.vars['unit_price'] = tk.StringVar()
        self.vars['price_unit'] = tk.StringVar(value=model.UNIT_JIN)
        self.vars['note'] = tk.StringVar()

        self.entries['sell_date'] = labeled_entry(form, 0, 0, '日期', self.vars['sell_date'])
        self.entries['customer'] = labeled_entry(form, 0, 2, '客户', self.vars['customer'])
        self.entries['variety'] = labeled_entry(form, 0, 4, '品种', self.vars['variety'])
        self.entries['weight_jin'] = labeled_entry(form, 0, 6, '重量(斤)', self.vars['weight_jin'])
        self.entries['unit_price'] = labeled_entry(form, 1, 0, '售价', self.vars['unit_price'])
        self.entries['price_unit'] = labeled_combo(
            form, 1, 2, '价格单位', self.vars['price_unit'],
            [model.UNIT_JIN, model.UNIT_KG], width=10)
        self.vars['price_unit'].trace_add('write', self._on_unit_change)
        self.entries['note'] = labeled_entry(form, 1, 4, '备注', self.vars['note'])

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
        bar = ttk.LabelFrame(self, text='筛选（日期范围 / 客户 / 品种，三条件 AND）', padding=6)
        bar.grid(row=1, column=0, sticky='ew', pady=(0, 6))
        self.vars['f_from'] = tk.StringVar()
        self.vars['f_to'] = tk.StringVar()
        self.vars['f_customer'] = tk.StringVar()
        self.vars['f_variety'] = tk.StringVar()
        self.entries['f_from'] = labeled_entry(bar, 0, 0, '起始日期', self.vars['f_from'], 12)
        self.entries['f_to'] = labeled_entry(bar, 0, 2, '结束日期', self.vars['f_to'], 12)
        self.entries['f_customer'] = labeled_entry(bar, 0, 4, '客户', self.vars['f_customer'], 12)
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
    def _on_unit_change(self, *_args):
        if self.vars['price_unit'].get() == model.UNIT_KG:
            self.preview_var.set('元/公斤 将按 ÷2 折算为元/斤存储')
        else:
            self.preview_var.set('')

    def collect(self):
        return {
            'sell_date': self.vars['sell_date'].get(),
            'customer': self.vars['customer'].get(),
            'variety': self.vars['variety'].get(),
            'weight_jin': self.vars['weight_jin'].get(),
            'unit_price': self.vars['unit_price'].get(),
            'price_unit': self.vars['price_unit'].get(),
            'note': self.vars['note'].get(),
        }

    def load_replay(self):
        with self.db.read() as conn:
            purchases = purchase_repo.all_rows(conn)
            sales = repo.all_rows(conn)
        self._replay = calc.replay(purchases, sales)
        return self._replay

    def fill(self, rows):
        self.rows = list(rows)
        replay = self._replay
        self.table.clear()
        for row in self.rows:
            sale_id = int(row['id'])
            amount = calc.sale_amount(row['weight_jin'], row['unit_price'])
            cost = replay.sale_cost.get(sale_id) if replay else None
            flag = replay.sale_flag.get(sale_id) if replay else None
            profit = (amount - cost) if cost is not None else None
            if flag == calc.FLAG_ESTIMATED:
                tag = 'estimated'
                flag_text = '估算'
                profit_text = '%s（估算）' % model.fmt_money(profit)
            elif flag == calc.FLAG_UNKNOWN:
                tag = 'unknown'
                flag_text = '成本未知'
                profit_text = '%s（成本未知）' % model.fmt_money(profit)
            else:
                tag = None
                flag_text = '精确'
                profit_text = model.fmt_money(profit) if profit is not None else ''
            self.table.add((
                sale_id, row['sell_date'], row['customer'], row['variety'],
                model.fmt_weight(row['weight_jin']),
                model.fmt_price(row['unit_price']),
                model.fmt_money(amount),
                model.fmt_money(cost) if cost is not None else '',
                profit_text, flag_text, row['note'] or '',
            ), tag)
        self.table.refresh()

    def refresh(self):
        self.load_replay()
        self.fill(repo.query(self.db, limit=100))

    # -- 动作 -------------------------------------------------------------
    def on_save(self):
        self.preview_var.set('')
        values = self.collect()
        try:
            row = repo.save_sale(self.db, values)
        except model.ValidationError as exc:
            messagebox.showerror('输入有误', str(exc), parent=self)
            return None
        except dbmod.ReadOnlyError:
            self.app.show_readonly_message()
            return None
        if row.get('price_unit') == model.UNIT_KG:
            self.preview_var.set('已按 %s 元/公斤 折算为 %s 元/斤入库'
                                 % (model.fmt_price(
                                     calc.dec(row['unit_price']) * 2),
                                    model.fmt_price(row['unit_price'])))
        else:
            self.preview_var.set('已入库：单价 %s 元/斤' % model.fmt_price(row['unit_price']))
        self.refresh()
        self.app.set_status('已保存销售记录 #%d' % row['id'])
        return row

    def on_clear(self):
        for key in ('customer', 'variety', 'weight_jin', 'unit_price', 'note'):
            self.vars[key].set('')
        self.vars['price_unit'].set(model.UNIT_JIN)
        self.vars['sell_date'].set(datetime.date.today().isoformat())
        self.preview_var.set('')

    def _filter_values(self):
        date_from = self.vars['f_from'].get().strip() or None
        date_to = self.vars['f_to'].get().strip() or None
        if date_from:
            date_from = model.parse_date(date_from)
        if date_to:
            date_to = model.parse_date(date_to)
        customer = self.vars['f_customer'].get().strip() or None
        variety = self.vars['f_variety'].get().strip() or None
        return date_from, date_to, customer, variety

    def on_query(self):
        try:
            date_from, date_to, customer, variety = self._filter_values()
        except model.ValidationError as exc:
            messagebox.showerror('筛选条件有误', str(exc), parent=self)
            return
        self.load_replay()
        if date_from or date_to or customer or variety:
            rows = repo.query(self.db, date_from=date_from, date_to=date_to,
                              customer=customer, variety=variety)
        else:
            rows = repo.query(self.db, limit=100)
        self.fill(rows)
        self.app.set_status('查询到 %d 条销售记录' % len(rows))

    def on_reset(self):
        for key in ('f_from', 'f_to', 'f_customer', 'f_variety'):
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
                                   '确定删除选中的销售记录（ID=%s）吗？' % record_id,
                                   parent=self):
            return
        try:
            repo.delete_sale(self.db, record_id)
        except dbmod.ReadOnlyError:
            self.app.show_readonly_message()
            return
        self.refresh()
        self.app.set_status('已删除销售记录 #%s' % record_id)

    def on_import(self):
        path = filedialog.askopenfilename(
            parent=self, title='选择销售 CSV 文件',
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
            parent=self, title='导出销售列表', defaultextension='.csv',
            filetypes=[('CSV 文件', '*.csv')])
        if not path:
            return
        replay = self._replay
        data = []
        for row in self.rows:
            sale_id = int(row['id'])
            cost = replay.sale_cost.get(sale_id) if replay else None
            data.append([
                sale_id, row['sell_date'], row['customer'], row['variety'],
                model.fmt_weight(row['weight_jin']),
                model.fmt_price(row['unit_price']),
                model.fmt_money(calc.sale_amount(row['weight_jin'], row['unit_price'])),
                model.fmt_money(cost) if cost is not None else '',
                row['note'] or '',
            ])
        count = repo.export_csv(path, data)
        self.app.set_status('已导出 %d 行到 %s' % (count, path))
