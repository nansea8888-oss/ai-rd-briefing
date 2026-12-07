# -*- coding: utf-8 -*-
"""报表界面：月度汇总 / 品种分析 / 供应商分析 / 客户分析。"""

import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..core import model
from ..ui.widgets import DataTable
from . import service

MONTH_COLUMNS = [('item', '指标', 220), ('value', '数值', 320)]
VARIETY_COLUMNS = [
    ('variety', '品种', 110),
    ('purchase_count', '进货笔数', 90),
    ('purchase_weight', '进货量(斤)', 110),
    ('purchase_sellable', '进货可卖量(斤)', 130),
    ('purchase_amount', '进货额(元)', 110),
    ('qty', '库存量(斤)', 100),
    ('cost', '库存成本(元)', 110),
    ('avg', '当前均价(元/斤)', 130),
    ('sale_count', '销售笔数', 90),
    ('sale_weight', '销售量(斤)', 100),
    ('sale_amount', '销售额(元)', 110),
    ('profit', '毛利(元)', 100),
    ('rate', '毛利率', 90),
]
SUPPLIER_COLUMNS = [
    ('supplier', '供应商', 140),
    ('count', '进货笔数', 90),
    ('weight', '进货量(斤)', 120),
    ('amount', '进货额(元)', 120),
    ('avg', '均价(元/斤)', 120),
]
CUSTOMER_COLUMNS = [
    ('customer', '客户', 140),
    ('count', '销售笔数', 90),
    ('weight', '销售量(斤)', 120),
    ('amount', '销售额(元)', 120),
    ('avg', '加权均价(元/斤)', 130),
]


class ReportTab(ttk.Frame):
    def __init__(self, master, app):
        ttk.Frame.__init__(self, master, padding=6)
        self.app = app
        self.db = app.db
        self.export_header = []
        self.export_rows = []
        self._last_action = None
        self._build()

    def _build(self):
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky='ew', pady=(0, 6))
        ttk.Label(bar, text='月份').pack(side='left', padx=(4, 2))
        self.vars_month = tk.StringVar(value=datetime.date.today().strftime('%Y-%m'))
        self.entry_month = ttk.Entry(bar, textvariable=self.vars_month, width=10)
        self.entry_month.pack(side='left', padx=(0, 8))
        self.btn_month = ttk.Button(bar, text='月度汇总', command=self.on_month)
        self.btn_month.pack(side='left', padx=4)
        self.btn_variety = ttk.Button(bar, text='品种分析', command=self.on_variety)
        self.btn_variety.pack(side='left', padx=4)
        self.btn_supplier = ttk.Button(bar, text='供应商分析', command=self.on_supplier)
        self.btn_supplier.pack(side='left', padx=4)
        self.btn_customer = ttk.Button(bar, text='客户分析', command=self.on_customer)
        self.btn_customer.pack(side='left', padx=4)
        self.btn_export = ttk.Button(bar, text='导出 CSV', command=self.on_export)
        self.btn_export.pack(side='left', padx=4)

        self.hint_var = tk.StringVar(value='')
        self.hint_label = tk.Label(self, textvariable=self.hint_var,
                                   fg='#C87000', anchor='w')
        self.hint_label.grid(row=1, column=0, sticky='ew', pady=(0, 4))

        self.table = DataTable(self, height=16, scale=self.app.scale)
        self.table.grid(row=2, column=0, sticky='nsew')
        self.table.set_columns(MONTH_COLUMNS)
        self.rowconfigure(2, weight=1)
        self.columnconfigure(0, weight=1)

    # -- 月度汇总 ---------------------------------------------------------
    def refresh(self, raise_on_error=False):
        """F16：清空旧报表，并按上一次生成的报表类型重新加载。

        恢复账本后必须让报表反映新数据。重新加载失败时先把表格与导出缓存清空，
        保证旧数据不残留：
        · 普通标签页切换（raise_on_error=False）：只显示友好提示，不升级故障；
        · 恢复流程（raise_on_error=True）：异常继续向上抛，由 App.after_restore
          执行「强制重载 → 再失败则只读保护」。
        """
        self.table.clear()
        self.export_header = []
        self.export_rows = []
        self.hint_var.set('')
        action = self._last_action
        handlers = {
            'month': self.on_month,
            'variety': self.on_variety,
            'supplier': self.on_supplier,
            'customer': self.on_customer,
        }
        handler = handlers.get(action)
        if handler is None:
            self.table.refresh()
            return
        try:
            handler()
        except Exception as exc:
            # 失败即丢弃旧报表与导出缓存，界面保持清空
            self.table.clear()
            self.export_header = []
            self.export_rows = []
            self.table.refresh()
            if raise_on_error:
                raise
            # 普通切换：保持友好提示，不把界面刷新失败升级为只读保护
            self.hint_var.set('报表重新加载失败，请重新生成：%s' % exc)

    def on_month(self):
        self._last_action = 'month'
        month = self.vars_month.get().strip()
        try:
            data = service.monthly_summary(self.db, month)
        except model.ValidationError as exc:
            messagebox.showerror('月份有误', str(exc), parent=self)
            return
        rate = data['rate']
        rows = [
            ('月进货额', model.fmt_money(data['purchase_amount'])),
            ('月销售额', model.fmt_money(data['sales_amount'])),
            ('月毛利', model.fmt_money(data['profit_all'])),
            ('月毛利率', model.fmt_pct(rate) + '%' if rate is not None else '—'),
            ('已知成本毛利', model.fmt_money(data['profit_exact'])),
        ]
        if data['estimated_count']:
            rows.append(('含估算毛利', '%s（估算，含 %d 笔）' % (
                model.fmt_money(data['profit_all']), data['estimated_count'])))
            self.hint_var.set('含 %d 笔估算成本销售，毛利仅供参考' % data['estimated_count'])
        else:
            rows.append(('含估算毛利', model.fmt_money(data['profit_all'])))
            self.hint_var.set('')

        self.table.set_columns(MONTH_COLUMNS)
        self.table.clear()
        for item, value in rows:
            tag = 'estimated' if ('估算' in str(value)) else None
            self.table.add((item, value), tag)
        self.table.refresh()
        self.export_header = ['指标', '数值']
        self.export_rows = [list(row) for row in rows]
        self.app.set_status('%s 月度汇总：进货额 %s，销售额 %s，毛利 %s'
                            % (month, rows[0][1], rows[1][1], rows[2][1]))
        return data

    # -- 品种分析 ---------------------------------------------------------
    def on_variety(self):
        self._last_action = 'variety'
        data = service.variety_analysis(self.db)
        self.table.set_columns(VARIETY_COLUMNS)
        self.table.clear()
        export = []
        for item in data:
            avg = item['avg']
            rate = item['rate']
            values = (
                item['variety'],
                item['purchase_count'],
                model.fmt_weight(item['purchase_weight']),
                model.fmt_weight(item['purchase_sellable']),
                model.fmt_money(item['purchase_amount']),
                model.fmt_weight(item['qty']),
                model.fmt_money(item['cost']),
                model.fmt_unit_cost(avg) if avg is not None else '—',
                item['sale_count'],
                model.fmt_weight(item['sale_weight']),
                model.fmt_money(item['sale_amount']),
                model.fmt_money(item['profit']),
                model.fmt_pct(rate) + '%' if rate is not None else '—',
            )
            tag = 'negative' if item['qty'] < 0 else None
            self.table.add(values, tag)
            export.append(list(values))
        self.table.refresh()
        self.export_header = [spec[1] for spec in VARIETY_COLUMNS]
        self.export_rows = export
        self.app.set_status('品种分析：%d 个品种' % len(data))
        return data

    # -- 供应商分析 -------------------------------------------------------
    def on_supplier(self):
        self._last_action = 'supplier'
        data = service.supplier_analysis(self.db)
        self.table.set_columns(SUPPLIER_COLUMNS)
        self.table.clear()
        export = []
        for item in data:
            avg = item['avg']
            values = (
                item['supplier'], item['count'],
                model.fmt_weight(item['weight']),
                model.fmt_money(item['amount']),
                model.fmt_unit_cost(avg) if avg is not None else '—',
            )
            self.table.add(values)
            export.append(list(values))
        self.table.refresh()
        self.export_header = [spec[1] for spec in SUPPLIER_COLUMNS]
        self.export_rows = export
        self.app.set_status('供应商分析：%d 家' % len(data))
        return data

    # -- 客户分析 ---------------------------------------------------------
    def on_customer(self):
        self._last_action = 'customer'
        data = service.customer_analysis(self.db)
        self.table.set_columns(CUSTOMER_COLUMNS)
        self.table.clear()
        export = []
        for item in data:
            avg = item['avg']
            values = (
                item['customer'], item['count'],
                model.fmt_weight(item['weight']),
                model.fmt_money(item['amount']),
                model.fmt_unit_cost(avg) if avg is not None else '—',
            )
            self.table.add(values)
            export.append(list(values))
        self.table.refresh()
        self.export_header = [spec[1] for spec in CUSTOMER_COLUMNS]
        self.export_rows = export
        self.app.set_status('客户分析：%d 位客户' % len(data))
        return data

    def on_export(self):
        if not self.export_rows:
            messagebox.showinfo('提示', '请先生成报表', parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self, title='导出报表', defaultextension='.csv',
            filetypes=[('CSV 文件', '*.csv')])
        if not path:
            return
        count = service.export_csv(path, self.export_header, self.export_rows)
        self.app.set_status('已导出 %d 行到 %s' % (count, path))
