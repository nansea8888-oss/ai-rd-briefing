# -*- coding: utf-8 -*-
"""K 组：架构与行为约束（源码扫描 / 运行期插桩）。"""

import ast
import glob
import http.client
import os
import re
import socket
import sys
import unittest
import urllib.request
from unittest import mock

from ginger_erp.inventory import service as inventory_service
from ginger_erp.purchase import importer as purchase_importer
from ginger_erp.purchase import repo as purchase_repo
from ginger_erp.report import service as report_service
from ginger_erp.sale import repo as sale_repo
from tests.helpers import TempEnv, write_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, 'ginger_erp')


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

    def test_k03_no_network(self):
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

        env = TempEnv()
        csv_path = os.path.join(env.root, 'net.csv')
        write_text(csv_path,
                   '日期,供应商,品种,重量(斤),单价(元/斤),运费(元),损耗率(%),备注\n'
                   '2025-01-01,张三,小黄姜,10,3,0,0,\n', 'utf-8-sig')
        out_csv = os.path.join(env.root, 'out.csv')
        try:
            with mock.patch.object(socket, 'socket', side_effect=fake_socket), \
                    mock.patch.object(urllib.request, 'urlopen', side_effect=fake_urlopen), \
                    mock.patch.object(http.client, 'HTTPConnection', FakeHTTPConnection):
                env.add_purchase('2025-01-01', '张三', '小黄姜', '100', '2')
                env.add_sale('2025-01-02', '李四', '小黄姜', '10', '5')
                purchase_repo.query(env.db)
                sale_repo.query(env.db)
                purchase_importer.import_file(env.db, csv_path)
                inventory_service.build_rows(env.db)
                report_service.monthly_summary(env.db, '2025-01')
                report_service.variety_analysis(env.db)
                purchase_repo.export_csv(out_csv, [['1', '2025-01-01']])
                backup, _error = env.db.make_backup()
                env.db.restore(backup)
        finally:
            env.close()
        self.assertEqual(calls, {'socket': 0, 'urlopen': 0, 'http': 0})
        print('\nK03 网络调用计数=%s' % calls)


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


class InstrumentationTest(unittest.TestCase):
    def test_k02_view_does_not_execute_sql(self):
        env = TempEnv()
        log = []
        real_connect = env.db.connect
        env.db.connect = lambda: CallerRecorder(real_connect(), log)
        csv_path = os.path.join(env.root, 'k02.csv')
        write_text(csv_path,
                   '日期,供应商,品种,重量(斤),单价(元/斤),运费(元),损耗率(%),备注\n'
                   '2025-01-01,张三,小黄姜,10,3,0,0,\n', 'utf-8-sig')
        try:
            env.add_purchase('2025-01-01', '张三', '小黄姜', '100', '2')
            env.add_sale('2025-01-02', '李四', '小黄姜', '10', '5')
            purchase_repo.query(env.db, supplier='张三')
            sale_repo.query(env.db, customer='李四')
            purchase_importer.import_file(env.db, csv_path)
            inventory_service.build_rows(env.db)
            report_service.variety_analysis(env.db)
            purchase_repo.delete_purchase(env.db, 2)
            backup, _error = env.db.make_backup()
            env.db.restore(backup)
        finally:
            env.db.connect = real_connect
            env.close()

        self.assertTrue(log)
        callers = sorted(set(path for path, _sql in log))
        view_hits = [path for path in callers if path.endswith('view.py')]
        self.assertEqual(view_hits, [])
        print('\nK02 execute 调用者文件=%s' % [os.path.basename(p) for p in callers])
        print('K02 execute 次数=%d，view.py 命中=%d' % (len(log), len(view_hits)))


if __name__ == '__main__':
    unittest.main(verbosity=2)
