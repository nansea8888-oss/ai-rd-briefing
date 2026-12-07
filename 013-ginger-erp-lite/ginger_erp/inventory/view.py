# -*- coding: utf-8 -*-
"""库存界面：按品种展示库存量 / 库存成本 / 移动均价。"""

from tkinter import filedialog, messagebox, ttk

from ..core import model
from ..ui.widgets import DataTable
from . import service

COLUMNS = [
    ('variety', '品种', 140),
    ('qty', '库存量(斤)', 130),
    ('cost', '库存成本(元)', 140),
    ('avg', '均价(元/斤)', 130),
    ('status', '状态', 100),
]


class InventoryTab(ttk.Frame):
    def __init__(self, master, app):
        ttk.Frame.__init__(self, master, padding=6)
        self.app = app
        self.db = app.db
        self.rows = []
        self._build()

    def _build(self):
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky='ew', pady=(0, 6))
        self.btn_refresh = ttk.Button(bar, text='刷新库存', command=self.refresh)
        self.btn_refresh.pack(side='left', padx=4)
        self.btn_export = ttk.Button(bar, text='导出 CSV', command=self.on_export)
        self.btn_export.pack(side='left', padx=4)
        ttk.Label(bar, text='成本/毛利不落库，每次按时间重放现算').pack(side='left', padx=10)

        self.table = DataTable(self, height=16, scale=self.app.scale)
        self.table.grid(row=1, column=0, sticky='nsew')
        self.table.set_columns(COLUMNS)
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

    def fill(self, rows):
        self.rows = list(rows)
        self.table.clear()
        for row in self.rows:
            avg = row['avg']
            tag = 'negative' if row['qty'] < 0 else None
            self.table.add((
                row['variety'],
                model.fmt_weight(row['qty']),
                model.fmt_money(row['cost']),
                model.fmt_unit_cost(avg) if avg is not None else '—',
                row['status'],
            ), tag)
        self.table.refresh()

    def refresh(self):
        rows = service.build_rows(self.db)
        self.fill(rows)
        self.app.set_status('库存已刷新，共 %d 个品种' % len(rows))
        return rows

    def on_export(self):
        if not self.rows:
            messagebox.showinfo('提示', '当前没有库存数据', parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self, title='导出库存', defaultextension='.csv',
            filetypes=[('CSV 文件', '*.csv')])
        if not path:
            return
        data = []
        for row in self.rows:
            avg = row['avg']
            data.append([
                row['variety'],
                model.fmt_weight(row['qty']),
                model.fmt_money(row['cost']),
                model.fmt_unit_cost(avg) if avg is not None else '—',
                row['status'],
            ])
        count = service.export_csv(path, data)
        self.app.set_status('已导出 %d 行到 %s' % (count, path))
