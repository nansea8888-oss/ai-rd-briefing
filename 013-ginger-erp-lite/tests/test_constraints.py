# -*- coding: utf-8 -*-
"""K 组：架构与行为约束（源码扫描 / 运行期插桩）。"""

import ast
import glob
import http.client
import os
import re
import socket
import sys
import tempfile
import unittest
import urllib.request
from tkinter import filedialog, messagebox
from unittest import mock

from ginger_erp.core import db as dbmod
from ginger_erp.inventory import service as inventory_service
from ginger_erp.purchase import importer as purchase_importer
from ginger_erp.purchase import repo as purchase_repo
from ginger_erp.report import service as report_service
from ginger_erp.sale import repo as sale_repo
from ginger_erp.ui.app import App
from tests.helpers import TempEnv, write_text
from tests.native_dialog import run_confirm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, 'ginger_erp')
PURCHASE_HEADER = '日期,供应商,品种,重量(斤),单价(元/斤),运费(元),损耗率(%),备注\n'


def set_entry(entry, value):
    entry.delete(0, 'end')
    entry.insert(0, str(value))


def exercise_app_ops(testcase, app, env, workdir, prefix='K'):
    """跑真实的 view 操作路径（录入/查询/删除/导入/导出/备份/恢复/库存/报表）。"""
    purchase = app.purchase_tab
    sale = app.sale_tab
    set_entry(purchase.entries['buy_date'], '2026-03-05')
    set_entry(purchase.entries['supplier'], '张三')
    set_entry(purchase.entries['variety'], '小黄姜')
    set_entry(purchase.entries['weight_jin'], '100')
    set_entry(purchase.entries['unit_price'], '3')
    set_entry(purchase.entries['freight'], '30')
    set_entry(purchase.entries['loss_rate'], '5')
    purchase.btn_save.invoke()
    testcase.assertEqual(env.count_purchases(), 1)

    set_entry(sale.entries['sell_date'], '2026-03-20')
    set_entry(sale.entries['customer'], '王五')
    set_entry(sale.entries['variety'], '小黄姜')
    set_entry(sale.entries['weight_jin'], '10')
    set_entry(sale.entries['unit_price'], '5')
    sale.btn_save.invoke()
    testcase.assertEqual(env.count_sales(), 1)

    set_entry(purchase.entries['f_supplier'], '张三')
    purchase.btn_query.invoke()
    testcase.assertEqual(purchase.table.count(), 1)

    csv_path = os.path.join(workdir, '%s-import.csv' % prefix)
    write_text(csv_path, PURCHASE_HEADER +
               '2026-03-06,李四,小黄姜,10,3,0,0,\n', 'utf-8-sig')
    with mock.patch.object(filedialog, 'askopenfilename', return_value=csv_path):
        purchase.btn_import.invoke()
    testcase.assertEqual(env.count_purchases(), 2)

    out_csv = os.path.join(workdir, '%s-export.csv' % prefix)
    purchase.refresh()
    with mock.patch.object(filedialog, 'asksaveasfilename', return_value=out_csv):
        purchase.btn_export.invoke()
    testcase.assertTrue(os.path.exists(out_csv))

    app.tools_tab.btn_backup.invoke()
    backups = [name for name in os.listdir(env.backup_dir)
               if name.startswith('ledger_')]
    testcase.assertTrue(backups)

    # 删除：真实原生确认框 + 真实鼠标消息
    item = purchase.table.tree.get_children()[0]
    purchase.table.tree.selection_set(item)
    app.update_idletasks()
    confirm = run_confirm(purchase.btn_delete.invoke, 'yes')
    testcase.assertTrue(confirm.get('clicked'), confirm)
    testcase.assertEqual(env.count_purchases(), 1)

    app.inventory_tab.btn_refresh.invoke()
    testcase.assertGreaterEqual(app.inventory_tab.table.count(), 1)

    set_entry(app.report_tab.entry_month, '2026-03')
    app.report_tab.btn_month.invoke()
    app.report_tab.btn_variety.invoke()
    testcase.assertGreater(app.report_tab.table.count(), 0)

    # 恢复：真实原生确认框
    backup, error = env.db.make_backup()
    testcase.assertIsNone(error, error)
    with mock.patch.object(filedialog, 'askopenfilename', return_value=backup):
        confirm = run_confirm(app.tools_tab.btn_restore.invoke, 'yes')
    testcase.assertTrue(confirm.get('clicked'), confirm)
    testcase.assertTrue(env.db.path)
    return {'backups': backups, 'out_csv': out_csv}


class UiMockBase(unittest.TestCase):
    """K02/K03 共用：真窗口 + 只替换 showinfo/showerror（非确认框）。"""

    def setUp(self):
        self.env = TempEnv()
        self.workdir = tempfile.mkdtemp(prefix='ginger_k_')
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

    def tearDown(self):
        for patcher in self._patchers:
            patcher.stop()
        try:
            self.app.destroy()
        except Exception:
            pass
        self.env.close()


class CallerRecorder(object):
    """K02：记录每次 execute 的调用者文件名。"""

    def __init__(self, conn, log):
        self._conn = conn
        self._log = log

    def execute(self, sql, params=()):
        frame = sys._getframe(1)
        self._log.append((os.path.normpath(frame.f_code.co_filename), sql))
        return self._conn.execute(sql, params)

    def __getattr__(self, name):
        return getattr(self._conn, name)


class InstrumentationTest(UiMockBase):
    def test_k02_real_view_path(self):
        log = []
        real_connect = self.env.db.connect
        self.env.db.connect = lambda: CallerRecorder(real_connect(), log)
        self.app = App(self.env.db)
        self.app.withdraw()
        self.app.update()
        try:
            self.app.update_idletasks()
            exercise_app_ops(self, self.app, self.env, self.workdir, 'K02')
        finally:
            self.env.db.connect = real_connect

        self.assertTrue(log)
        callers = sorted(set(path for path, _sql in log))
        view_hits = [path for path in callers if path.endswith('view.py')]
        self.assertEqual(view_hits, [])
        print('\nK02 真实 UI 操作路径 execute 次数=%d，调用者文件=%s'
              % (len(log), [os.path.basename(p) for p in callers]))
        print('K02 view.py 命中=%d' % len(view_hits))


class NetworkTest(UiMockBase):
    def test_k03_no_network_full_ops(self):
        calls = {'socket': 0, 'urlopen': 0, 'http': 0}

        def fake_socket(*args, **kwargs):
            calls['socket'] += 1
            raise RuntimeError('network blocked in test')

        def fake_urlopen(*args, **kwargs):
            calls['urlopen'] += 1
            raise RuntimeError('network blocked in test')

        class FakeHTTPConnection(object):
            def __init__(self, *args, **kwargs):
                calls['http'] += 1
                raise RuntimeError('network blocked in test')

        self.app = App(self.env.db)
        self.app.withdraw()
        self.app.update()
        with mock.patch.object(socket, 'socket', side_effect=fake_socket), \
                mock.patch.object(urllib.request, 'urlopen', side_effect=fake_urlopen), \
                mock.patch.object(http.client, 'HTTPConnection', FakeHTTPConnection):
            self.app.update_idletasks()
            # 额外的纯 repo 路径（导出/查询/删除在 UI 里已覆盖）
            purchase_repo.query(self.env.db)
            sale_repo.query(self.env.db)
            inventory_service.build_rows(self.env.db)
            report_service.monthly_summary(self.env.db, '2026-03')
            exercise_app_ops(self, self.app, self.env, self.workdir, 'K03')
        self.assertEqual(calls, {'socket': 0, 'urlopen': 0, 'http': 0})
        print('\nK03 网络调用计数（含录入/查询/删除/导入/导出/备份/恢复）=%s' % calls)


def package_files(pattern='**/*.py'):
    return sorted(glob.glob(os.path.join(PACKAGE, pattern), recursive=True))


class SourceScanTest(unittest.TestCase):
    def _imports(self, path):
        with open(path, 'r', encoding='utf-8') as handle:
            tree = ast.parse(handle.read(), filename=path)
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
        return names

    def test_k01_calc_pure(self):
        imports = self._imports(os.path.join(PACKAGE, 'core', 'calc.py'))
        for name in imports:
            self.assertNotIn('sqlite3', name)
            self.assertNotIn('tkinter', name)
        print('\nK01 core/calc.py imports=%s' % imports)

    def test_k04_db_no_tkinter(self):
        imports = self._imports(os.path.join(PACKAGE, 'core', 'db.py'))
        for name in imports:
            self.assertNotIn('tkinter', name)
        print('K04 core/db.py imports=%s' % imports)

    def test_views_have_no_sql_and_no_open_write(self):
        pattern = re.compile(r'\b(SELECT|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM)\b',
                             re.IGNORECASE)
        for path in package_files():
            if not path.endswith('view.py'):
                continue
            with open(path, 'r', encoding='utf-8') as handle:
                text = handle.read()
            self.assertIsNone(pattern.search(text), 'view 里出现 SQL：%s' % path)
            tree = ast.parse(text, filename=path)
            calls = [node for node in ast.walk(tree)
                     if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Name)
                     and node.func.id == 'open']
            self.assertEqual(calls, [], 'view 里出现 open()：%s' % path)

    def test_k05_no_sql_sum_avg(self):
        pattern = re.compile(r'\b(SUM|AVG)\s*\(', re.IGNORECASE)
        hits = []
        for path in package_files():
            with open(path, 'r', encoding='utf-8') as handle:
                for lineno, line in enumerate(handle, 1):
                    if pattern.search(line):
                        hits.append('%s:%d %s' % (path, lineno, line.strip()))
        self.assertEqual(hits, [])

    def test_k05_sqlite_master_has_no_sum_avg(self):
        """K05：不只看源码，直接查 sqlite_master 里的 SQL 定义。"""
        env = TempEnv()
        try:
            env.add_purchase('2026-03-05', '张三', '小黄姜', '100', '3')
            env.add_sale('2026-03-20', '王五', '小黄姜', '10', '5')
            with env.db.read() as conn:
                rows = conn.execute(
                    'SELECT type, name, sql FROM sqlite_master').fetchall()
        finally:
            env.close()
        pattern = re.compile(r'\b(SUM|AVG)\s*\(', re.IGNORECASE)
        hits = []
        for row in rows:
            sql = row['sql'] or ''
            if pattern.search(sql):
                hits.append(row['name'])
        self.assertEqual(hits, [])
        self.assertGreaterEqual(len(rows), 9)
        definitions = [(row['type'], row['name'], row['sql']) for row in rows]
        print('\nK05 sqlite_master 对象=%d 个，SUM/AVG 命中=0'
              % len(definitions))
        for kind, name, sql in definitions:
            first = (sql or '').strip().splitlines()[0] if sql else ''
            print('  %-6s %-16s %s' % (kind, name, first[:90]))


if __name__ == '__main__':
    unittest.main(verbosity=2)
