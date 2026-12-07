# -*- coding: utf-8 -*-
"""G 组性能（5 次原始数据 + 中位数）+ Q1~Q6 EXPLAIN QUERY PLAN。

运行：python -m unittest tests.test_perf -v
"""

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from ctypes import wintypes
from unittest import mock
from tkinter import filedialog, messagebox

from ginger_erp.core import calc, db as dbmod
from ginger_erp.purchase import repo as purchase_repo
from ginger_erp.sale import repo as sale_repo
from ginger_erp.ui.app import App
from tests import make_data

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOW_TITLE = '生姜进销存管理系统'

QUERIES = [
    ('Q1 首屏', 'SELECT * FROM purchases ORDER BY buy_date DESC, id DESC LIMIT 100',
     ()),
    ('Q2 日期范围', 'SELECT * FROM purchases WHERE buy_date BETWEEN ? AND ? '
                   'ORDER BY buy_date DESC', ('2025-06-01', '2025-08-31')),
    ('Q3 供应商', 'SELECT * FROM purchases WHERE supplier = ? ORDER BY buy_date DESC',
     ('供应商01',)),
    ('Q4 销售日期', 'SELECT * FROM sales WHERE sell_date BETWEEN ? AND ? '
                   'ORDER BY sell_date DESC', ('2025-06-01', '2025-08-31')),
    ('Q5 销售客户', 'SELECT * FROM sales WHERE customer = ? ORDER BY sell_date DESC',
     ('客户01',)),
    ('Q6 品种聚合', 'SELECT weight_jin, unit_price, freight, loss_rate '
                   'FROM purchases WHERE variety = ?', ('小黄姜',)),
]


def median5(values):
    return sorted(values)[2]


def measure(func, repeat=5):
    samples = []
    last = None
    for _ in range(repeat):
        start = time.perf_counter()
        last = func()
        samples.append((time.perf_counter() - start) * 1000.0)
    return samples, last


def set_entry(entry, value):
    entry.delete(0, 'end')
    entry.insert(0, str(value))


def visible_windows():
    user32 = ctypes.windll.user32
    proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    titles = []

    def callback(hwnd, _lparam):
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            if user32.IsWindowVisible(hwnd):
                titles.append(buf.value)
        return True

    user32.EnumWindows(proc_type(callback), 0)
    return titles


class PerfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='ginger_perf_')
        cls.db_path = os.path.join(cls.tmp, 'perf.db')
        cls.backup_dir = os.path.join(cls.tmp, 'backups')
        make_data.generate(cls.db_path, cls.backup_dir, 10000, 10000)
        cls.pristine_path = os.path.join(cls.tmp, 'pristine.db')
        shutil.copyfile(cls.db_path, cls.pristine_path)
        cls.csv_path = os.path.join(cls.tmp, 'import5000.csv')
        make_data.generate_csv(cls.csv_path, 5000)
        cls.db = dbmod.Database(cls.db_path, cls.backup_dir)
        cls.db.open()
        cls.app = App(cls.db)
        cls.app.withdraw()
        cls.app.update_idletasks()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.destroy()
        except Exception:
            pass
        cls.db.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # -- P1 ---------------------------------------------------------------
    def _tab_point(self, tab):
        """用真实 <Button-1> 事件扫描出该标签页的点击坐标。

        ttk.Notebook 的 identify(x,y) 只返回 'tab'/'label'（不返回 tabN），
        所以这里逐个坐标发真实鼠标事件，选中该标签的第一个坐标即为命中点。
        """
        notebook = self.app.notebook
        for x in range(2, 1400, 4):
            notebook.event_generate('<Button-1>', x=x, y=10)
            notebook.update()
            if notebook.nametowidget(notebook.select()) is tab:
                return x, 10
        return None

    def test_g01_first_screen(self):
        """G01：从真实点击标签页开始计时，到表格渲染完成。"""
        notebook = self.app.notebook
        purchase = self.app.purchase_tab
        # identify/坐标需要窗口真实映射（withdraw 状态下拿不到标签命中区）
        self.app.deiconify()
        self.app.geometry('+40+40')
        self.app.update()
        inventory_point = self._tab_point(self.app.inventory_tab)
        purchase_point = self._tab_point(purchase)
        self.assertIsNotNone(inventory_point, '找不到「库存与成本」标签坐标')
        self.assertIsNotNone(purchase_point, '找不到「进货」标签坐标')

        samples = []
        calls = {'n': 0}
        real_refresh = purchase.refresh

        def counting_refresh():
            calls['n'] += 1
            return real_refresh()

        purchase.refresh = counting_refresh
        try:
            for _ in range(5):
                notebook.event_generate('<Button-1>', x=inventory_point[0],
                                        y=inventory_point[1])
                self.app.update()
                start = time.perf_counter()
                # 真实鼠标点击标签页 → 切页 → 刷新 → 渲染
                notebook.event_generate('<Button-1>', x=purchase_point[0],
                                        y=purchase_point[1])
                self.app.update()
                purchase.table.tree.update_idletasks()
                samples.append((time.perf_counter() - start) * 1000.0)
                self.assertIs(notebook.nametowidget(notebook.select()), purchase,
                              '点击后应切到进货页')
            count = purchase.table.count()
        finally:
            purchase.refresh = real_refresh
            self.app.withdraw()
            self.app.update()
        self.assertEqual(count, 100)
        self.assertGreaterEqual(calls['n'], 5, '切换标签页必须触发进货页刷新')
        med = median5(samples)
        print('\nG01 P1 首屏（真实点击标签→渲染完成,ms）: 原始=%s 中位数=%.2f 刷新次数=%d'
              % (['%.2f' % x for x in samples], med, calls['n']))
        self.assertLess(med, 500)

    # -- P2 ---------------------------------------------------------------
    def test_g02_date_filter(self):
        tab = self.app.purchase_tab
        set_entry(tab.entries['f_from'], '2025-06-01')
        set_entry(tab.entries['f_to'], '2025-08-31')

        def run():
            tab.btn_query.invoke()
            tab.table.tree.update_idletasks()
            return tab.table.count()

        samples, count = measure(run)
        med = median5(samples)
        print('G02 P2 日期筛选(ms): 原始=%s 中位数=%.2f 行数=%d'
              % (['%.2f' % x for x in samples], med, count))
        self.assertGreaterEqual(count, 1188)
        self.assertLessEqual(count, 1313)
        self.assertLess(med, 800)

    # -- P3 ---------------------------------------------------------------
    def test_g03_monthly_summary(self):
        tab = self.app.report_tab
        set_entry(tab.entry_month, '2025-06')

        def run():
            tab.btn_month.invoke()
            tab.table.tree.update_idletasks()
            return tab.table.count()

        samples, count = measure(run)
        med = median5(samples)
        print('G03 P3 月度汇总(ms): 原始=%s 中位数=%.2f 行数=%d'
              % (['%.2f' % x for x in samples], med, count))
        self.assertEqual(count, 6)
        self.assertLess(med, 1500)

    # -- P4 ---------------------------------------------------------------
    def test_g04_variety_analysis(self):
        tab = self.app.report_tab

        def run():
            tab.btn_variety.invoke()
            tab.table.tree.update_idletasks()
            return tab.table.count()

        samples, count = measure(run)
        med = median5(samples)
        print('G04 P4 品种分析(ms): 原始=%s 中位数=%.2f 品种数=%d'
              % (['%.2f' % x for x in samples], med, count))
        self.assertEqual(count, 8)
        self.assertLess(med, 1500)

    # -- P5 ---------------------------------------------------------------
    def test_g05_cold_start(self):
        env = dict(os.environ)
        env['PYTHONPATH'] = ROOT
        env['GINGER_ERP_OFFSCREEN'] = '1'
        samples = []
        for index in range(5):
            work = os.path.join(self.tmp, 'cold%d' % index)
            os.makedirs(work, exist_ok=True)
            database = os.path.join(work, 'perf.db')
            shutil.copyfile(self.pristine_path, database)
            backup_dir = os.path.join(work, 'backups')
            marker = os.path.join(work, 'ready.txt')
            env['GINGER_ERP_DB'] = database
            env['GINGER_ERP_BACKUP_DIR'] = backup_dir
            env['GINGER_ERP_READY_FILE'] = marker
            start = time.perf_counter()
            proc = subprocess.Popen(
                [sys.executable, '-m', 'ginger_erp'], cwd=ROOT, env=env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ready = None
            shown = None
            deadline = start + 15
            try:
                while time.perf_counter() < deadline:
                    if ready is None and os.path.exists(marker):
                        ready = time.perf_counter() - start
                    if ready is not None and WINDOW_TITLE in visible_windows():
                        shown = time.perf_counter() - start
                        break
                    time.sleep(0.01)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except Exception:
                    proc.kill()
            self.assertIsNotNone(ready, '窗口未在 15 秒内就绪')
            self.assertIsNotNone(shown, '窗口未变为可见')
            backups = os.listdir(backup_dir) if os.path.isdir(backup_dir) else []
            self.assertTrue(any(name.startswith('ledger_') for name in backups),
                            '冷启动未生成当天自动备份')
            samples.append(shown * 1000.0)
        med = median5(samples)
        print('G05 P5 冷启动(ms): 原始=%s 中位数=%.2f'
              % (['%.2f' % x for x in samples], med))
        self.assertLess(med, 3000)

    # -- P6 ---------------------------------------------------------------
    def test_g06_batch_import(self):
        """G06：每轮先恢复同一个初始数据库副本（含 sqlite_sequence），再导入 5000 行。"""
        tab = self.app.purchase_tab
        samples = []
        baseline = None
        self.app.update_idletasks()
        for round_index in range(5):
            # 完整恢复同一初始副本：连序列状态（AUTOINCREMENT）一起回退
            self.db.close()
            shutil.copyfile(self.pristine_path, self.db_path)
            self.db.open()
            tab.refresh()
            self.app.update_idletasks()
            with self.db.read() as conn:
                rows_before = conn.execute(
                    'SELECT COUNT(*) FROM purchases').fetchone()[0]
                seq_row = conn.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name='purchases'").fetchone()
                seq_before = seq_row[0] if seq_row else 0
            self.assertEqual(rows_before, 10000)
            state = (rows_before, seq_before)
            if baseline is None:
                baseline = state
            else:
                self.assertEqual(state, baseline,
                                 '每轮起始状态必须与第 1 轮完全相同')

            with mock.patch.object(filedialog, 'askopenfilename',
                                   return_value=self.csv_path), \
                    mock.patch.object(messagebox, 'showinfo'), \
                    mock.patch.object(messagebox, 'showerror'):
                start = time.perf_counter()
                tab.btn_import.invoke()
                self.app.update_idletasks()
                samples.append((time.perf_counter() - start) * 1000.0)
            self.assertEqual(tab.table.count(), 100)  # 首屏仍只显示 100 条
            self.assertIn('导入 5000 行', self.app.status_var.get())
            with self.db.read() as conn:
                rows_after = conn.execute(
                    'SELECT COUNT(*) FROM purchases').fetchone()[0]
                seq_after = conn.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name='purchases'").fetchone()[0]
            self.assertEqual(rows_after, 15000)
            self.assertEqual(seq_after, seq_before + 5000)
            print('G06 第%d轮 起始行数=%d 起始seq=%d → 导入后行数=%d seq=%d'
                  % (round_index + 1, rows_before, seq_before, rows_after, seq_after))
        med = median5(samples)
        print('G06 P6 批量导入(ms): 原始=%s 中位数=%.2f'
              % (['%.2f' % x for x in samples], med))
        self.assertLess(med, 10000)

    # -- G07 --------------------------------------------------------------
    def test_g07_full_replay(self):
        # 用独立副本，避免受 G06 重置影响
        database = dbmod.Database(self.pristine_path,
                                  os.path.join(self.tmp, 'bk_g07'))
        database.open()
        try:
            purchases = purchase_repo.load_all(database)
            sales = sale_repo.load_all(database)
        finally:
            database.close()
        self.assertEqual(len(purchases), 10000)
        self.assertEqual(len(sales), 10000)
        samples, _ = measure(lambda: calc.replay(purchases, sales))
        med = median5(samples)
        print('G07 G07 全量重放(ms): 原始=%s 中位数=%.2f 事件=20000'
              % (['%.2f' % x for x in samples], med))
        self.assertLess(med, 2000)

    # -- 索引证据 ---------------------------------------------------------
    def test_q1_q6_query_plans(self):
        with self.db.read() as conn:
            for name, sql, params in QUERIES:
                plan = [tuple(row) for row in
                        conn.execute('EXPLAIN QUERY PLAN ' + sql, params)]
                text = ' | '.join(row[3] for row in plan)
                print('%s: %s' % (name, text))
                self.assertIn('USING INDEX', text.upper())
                self.assertNotIn('SUM(', sql.upper())


if __name__ == '__main__':
    unittest.main(verbosity=2)
