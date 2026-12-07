# -*- coding: utf-8 -*-
"""主窗口：标签页装配、状态栏、只读保护、备份/恢复入口。"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..core import db as dbmod
from ..inventory.view import InventoryTab
from ..purchase.view import PurchaseTab
from ..report.view import ReportTab
from ..sale.view import SaleTab
from ..ui.widgets import STATUS_COLORS, DataTable

APP_TITLE = '生姜进销存管理系统'


def enable_dpi_awareness():
    """声明 DPI 感知；返回缩放百分比（150 表示 150%）。

    显式设置 GINGER_ERP_DPI 时用该值；否则取系统 DPI（避免 150% 缩放下被系统位图拉伸发糊）。
    """
    raw = os.environ.get('GINGER_ERP_DPI', '').strip()
    try:
        import ctypes
    except Exception:
        return None
    try:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                return None
    except Exception:
        return None
    if raw:
        try:
            return float(raw)
        except ValueError:
            return None
    try:
        dpi = ctypes.windll.user32.GetDpiForSystem()
        if dpi:
            return dpi / 96.0 * 100.0
    except Exception:
        pass
    return 100.0


class ToolsTab(ttk.Frame):
    def __init__(self, master, app):
        ttk.Frame.__init__(self, master, padding=6)
        self.app = app
        self.db = app.db
        self._build()

    def _build(self):
        info = ttk.LabelFrame(self, text='数据库', padding=6)
        info.grid(row=0, column=0, sticky='ew', pady=(0, 6))
        ttk.Label(info, text='数据库文件：').grid(row=0, column=0, sticky='e')
        self.path_var = tk.StringVar(value=self.db.path)
        ttk.Entry(info, textvariable=self.path_var, width=90,
                  state='readonly').grid(row=0, column=1, sticky='w', pady=2)
        ttk.Label(info, text='备份目录：').grid(row=1, column=0, sticky='e')
        self.backup_var = tk.StringVar(value=self.db.backup_dir)
        ttk.Entry(info, textvariable=self.backup_var, width=90,
                  state='readonly').grid(row=1, column=1, sticky='w', pady=2)

        buttons = ttk.Frame(info)
        buttons.grid(row=2, column=0, columnspan=2, sticky='w', pady=(6, 0))
        self.btn_backup = ttk.Button(buttons, text='手动备份', command=self.on_backup)
        self.btn_backup.pack(side='left', padx=4)
        self.btn_restore = ttk.Button(buttons, text='从备份恢复', command=self.on_restore)
        self.btn_restore.pack(side='left', padx=4)
        self.btn_audit = ttk.Button(buttons, text='刷新审计日志',
                                    command=self.refresh_audit)
        self.btn_audit.pack(side='left', padx=4)

        self.table = DataTable(self, height=12, scale=self.app.scale)
        self.table.grid(row=1, column=0, sticky='nsew')
        self.table.set_columns([
            ('id', 'ID', 60), ('at', '时间', 150), ('action', '动作', 110),
            ('target', '对象', 100), ('affected', '影响行数', 90),
            ('detail', '详情', 720),
        ])
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        self.refresh_audit()

    def refresh_audit(self):
        try:
            rows = self.db.audit_rows(100)
        except Exception:
            rows = []
        self.table.clear()
        for row in rows:
            detail = row['detail'] or ''
            if len(detail) > 160:
                detail = detail[:160] + '…'
            self.table.add((row['id'], row['at'], row['action'], row['target'],
                            row['affected'], detail))
        self.table.refresh()

    def on_backup(self):
        if self.db.read_only:
            self.app.show_readonly_message()
            return
        path, error = self.db.make_backup()
        if path:
            messagebox.showinfo('备份成功', path, parent=self)
            self.app.set_status('已备份到 %s' % path)
        else:
            messagebox.showerror('备份失败', error, parent=self)
            self.app.set_status(error, 'warn')
        self.refresh_audit()

    def on_restore(self):
        if self.db.read_only:
            self.app.show_readonly_message()
            return
        path = filedialog.askopenfilename(
            parent=self, title='选择要恢复的备份文件',
            initialdir=self.db.backup_dir,
            filetypes=[('SQLite 备份', '*.db'), ('所有文件', '*.*')])
        if not path:
            return
        if not messagebox.askyesno(
                '确认恢复',
                '恢复会用所选文件覆盖当前全部数据，该操作不可撤销。\n\n来源：%s\n\n确定继续吗？'
                % path, parent=self):
            return
        try:
            result = self.db.restore(path)
        except dbmod.ReadOnlyError:
            self.app.show_readonly_message()
            return
        except Exception as exc:  # 兜底：恢复流程内部已处理已知失败点
            self.app.set_status('恢复异常：%s' % exc, 'error')
            messagebox.showerror('恢复失败', str(exc), parent=self)
            return
        self.app.after_restore(result)
        if result.get('ok'):
            messagebox.showinfo('恢复', result['message'], parent=self)
        else:
            messagebox.showerror('恢复失败', result['message'], parent=self)
        self.refresh_audit()


class App(tk.Tk):
    def __init__(self, database):
        # DPI 感知必须在创建 Tk 根窗口之前声明，否则窗口被系统虚拟化放大（发糊）
        percent = enable_dpi_awareness()
        tk.Tk.__init__(self)
        self.db = database
        self.scale = 1.0
        if percent:
            self.scale = percent / 100.0
            try:
                # tk scaling = 每 point 多少像素；96 DPI 基准是 96/72 = 1.333
                self.tk.call('tk', 'scaling', percent * 96.0 / 100.0 / 72.0)
            except Exception:
                pass
        self.title(APP_TITLE)
        width = int(1180 * self.scale)
        height = int(780 * self.scale)
        try:
            screen_w = self.winfo_screenwidth()
            screen_h = self.winfo_screenheight()
            width = min(width, max(900, screen_w - 80))
            height = min(height, max(600, screen_h - 120))
        except Exception:
            pass
        self.geometry('%dx%d' % (width, height))
        self.minsize(int(900 * self.scale), int(600 * self.scale))
        style = ttk.Style(self)
        try:
            style.configure('Treeview', rowheight=int(22 * self.scale))
        except Exception:
            pass

        self._build_status()
        self._build_tabs()
        self.protocol('WM_DELETE_WINDOW', self.on_close)

        self.purchase_tab.refresh()
        if self.db.read_only:
            self.update_protection()
        for message in self.db.warnings:
            self.set_status(message, 'warn')

    # -- 布局 -------------------------------------------------------------
    def _build_tabs(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=0, column=0, sticky='nsew')
        self.purchase_tab = PurchaseTab(self.notebook, self)
        self.sale_tab = SaleTab(self.notebook, self)
        self.inventory_tab = InventoryTab(self.notebook, self)
        self.report_tab = ReportTab(self.notebook, self)
        self.tools_tab = ToolsTab(self.notebook, self)
        self.notebook.add(self.purchase_tab, text='进货')
        self.notebook.add(self.sale_tab, text='销售')
        self.notebook.add(self.inventory_tab, text='库存与成本')
        self.notebook.add(self.report_tab, text='报表')
        self.notebook.add(self.tools_tab, text='数据库')
        self.notebook.bind('<<NotebookTabChanged>>', self.on_tab_changed)
        self._last_tab = self.purchase_tab
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

    def _build_status(self):
        bar = tk.Frame(self, bd=1, relief='sunken')
        bar.grid(row=1, column=0, sticky='ew')
        self.status_var = tk.StringVar(value='就绪')
        self.status_label = tk.Label(bar, textvariable=self.status_var,
                                     anchor='w', fg=STATUS_COLORS['info'])
        self.status_label.pack(side='left', padx=8)
        self.protection_var = tk.StringVar(value='')
        self.protection_label = tk.Label(bar, textvariable=self.protection_var,
                                         anchor='e', fg=STATUS_COLORS['error'])
        self.protection_label.pack(side='right', padx=8)
        self.columnconfigure(0, weight=1)

    # -- 状态 -------------------------------------------------------------
    def set_status(self, text, level='info'):
        self.status_var.set(text)
        self.status_label.configure(fg=STATUS_COLORS.get(level, STATUS_COLORS['info']))

    def show_readonly_message(self):
        self.update_protection()
        messagebox.showerror('禁止写入', dbmod.READONLY_MESSAGE, parent=self)

    def update_protection(self):
        if self.db.read_only:
            self.protection_var.set('⚠ 只读保护模式')
        else:
            self.protection_var.set('')

    def on_close(self):
        try:
            self.db.close()
        finally:
            self.destroy()

    # -- 刷新 -------------------------------------------------------------
    def refresh_all(self, raise_report_errors=False):
        self.purchase_tab.refresh()
        self.sale_tab.refresh()
        self.inventory_tab.refresh()
        self.report_tab.refresh(raise_on_error=raise_report_errors)
        self.tools_tab.refresh_audit()
        self.update_protection()

    def _clear_tab_data(self):
        """清空所有依赖数据库的展示区（含报表导出缓存）。"""
        for tab in (self.purchase_tab, self.sale_tab, self.inventory_tab,
                    self.report_tab, self.tools_tab):
            tab.table.clear()
        self.report_tab.export_header = []
        self.report_tab.export_rows = []
        self.report_tab.hint_var.set('')

    def _force_reload(self):
        """F16：清空所有依赖数据库的标签页（含报表）后重新加载。

        报表加载异常在此仍然向上传播：只有全部标签页（含报表）真的重载成功，
        恢复流程才算完成；再次失败由 after_restore 进入只读保护。
        """
        self._clear_tab_data()
        self.refresh_all(raise_report_errors=True)
        self.update()

    def on_tab_changed(self, _event=None):
        try:
            current = self.notebook.nametowidget(self.notebook.select())
        except Exception:
            return
        if current is getattr(self, '_last_tab', None):
            # 同一个标签重复事件（含启动时排队的首次事件）：不刷新，
            # 避免把用户已选中的行清掉
            return
        self._last_tab = current
        if current is self.purchase_tab:
            self.purchase_tab.refresh()
        elif current is self.sale_tab:
            self.sale_tab.refresh()
        elif current is self.inventory_tab:
            self.inventory_tab.refresh()
        elif current is self.report_tab:
            self.report_tab.refresh()
        elif current is self.tools_tab:
            self.tools_tab.refresh_audit()

    def after_restore(self, result):
        self.update_protection()
        if not result.get('ok'):
            self.set_status(result.get('message', '恢复失败'), 'error')
            return
        try:
            self.refresh_all(raise_report_errors=True)
            if result.get('degraded_log'):
                self.set_status(result.get('message', '已恢复但审计日志写入失败'),
                                'warn')
            else:
                self.set_status(result.get('message', '恢复成功'))
        except Exception as exc:
            self.set_status('界面刷新失败，正在强制重载：%s' % exc, 'error')
            try:
                self._force_reload()
            except Exception as exc2:
                self.db.enter_read_only('界面重新加载失败：%s' % exc2)
                # 两次加载都失败：绝不残留恢复前的旧报表/旧导出缓存
                self._clear_tab_data()
                self.update_protection()
                messagebox.showerror('请重启程序',
                                     '界面重新加载失败：%s\n请重启程序' % exc2,
                                     parent=self)

    def run(self, on_ready=None):
        if os.environ.get('GINGER_ERP_OFFSCREEN') == '1':
            self.geometry('+%d+%d' % (-4000, -4000))
        self.update()
        if on_ready is not None:
            on_ready()
        self.mainloop()
