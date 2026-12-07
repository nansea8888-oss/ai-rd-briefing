# -*- coding: utf-8 -*-
"""H 组：中文路径 / 编码（H08 / H09）。H06/H07 高 DPI 见 tests/dpi_capture.py。"""

import glob
import os
import shutil
import unittest

from ginger_erp.core import db as dbmod
from ginger_erp.purchase import repo as purchase_repo
from ginger_erp.sale import repo as sale_repo
from tests.helpers import TempEnv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, 'ginger_erp')


class ChinesePathTest(unittest.TestCase):
    """H08：库 / 备份 / 导出 全部落在中文目录。"""

    def setUp(self):
        base = 'D:\\生姜数据'
        os.makedirs(base, exist_ok=True)
        self.dir = os.path.join(base, '自测')
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(os.path.join(self.dir, '导出'), exist_ok=True)
        self.db_path = os.path.join(self.dir, 'erp.db')
        self.backup_dir = os.path.join(self.dir, '备份')
        self.db = dbmod.Database(self.db_path, self.backup_dir)
        self.db.open()

    def tearDown(self):
        self.db.close()

    def test_h08_chinese_db_backup_export(self):
        with self.db.transaction() as conn:
            purchase_repo.insert(conn, {
                'buy_date': '2025-01-01', 'supplier': '张三', 'variety': '小黄姜',
                'weight_jin': '100', 'unit_price': '3', 'freight': '30',
                'loss_rate': '0', 'note': '中文备注'})
            sale_repo.insert(conn, {
                'sell_date': '2025-01-02', 'customer': '李四', 'variety': '小黄姜',
                'weight_jin': '10', 'unit_price': '5', 'note': '中文销售'})
        self.assertTrue(os.path.exists(self.db_path))

        backup, error = self.db.make_backup()
        self.assertIsNone(error, error)
        self.assertTrue(os.path.exists(backup))

        export_dir = os.path.join(self.dir, '导出')
        csv_path = os.path.join(export_dir, '进货.csv')
        purchase_repo.export_csv(csv_path, [['1', '2025-01-01', '张三', '小黄姜']])
        self.assertTrue(os.path.exists(csv_path))
        with open(csv_path, 'r', encoding='utf-8-sig') as handle:
            text = handle.read()
        self.assertIn('张三', text)
        self.assertIn('小黄姜', text)
        print('\nH08 数据库=%s' % self.db_path)
        print('H08 备份=%s' % backup)
        print('H08 导出=%s' % csv_path)


class EncodingTest(unittest.TestCase):
    """H09：源码无 BOM；CSV 导出带 BOM。"""

    def test_source_files_have_no_bom(self):
        files = sorted(glob.glob(os.path.join(PACKAGE, '**', '*.py'), recursive=True))
        self.assertTrue(files)
        offenders = []
        for path in files:
            with open(path, 'rb') as handle:
                head = handle.read(3)
            if head == b'\xef\xbb\xbf':
                offenders.append(path)
        self.assertEqual(offenders, [])
        print('\nH09 源码文件数=%d，带 BOM 的=%d' % (len(files), len(offenders)))

    def test_export_csv_has_bom(self):
        env = TempEnv()
        try:
            env.add_purchase('2025-01-01', '张三', '小黄姜', '10', '3')
            path = os.path.join(env.root, 'out.csv')
            purchase_repo.export_csv(path, [['1', '2025-01-01', '张三']])
            with open(path, 'rb') as handle:
                head = handle.read(3)
            self.assertEqual(head, b'\xef\xbb\xbf')
            print('H09 导出 CSV 前 3 字节=%s' % head.hex(' ').upper())
        finally:
            env.close()

    def test_missing_file_header_bytes(self):
        sample = os.path.join(PACKAGE, 'core', 'calc.py')
        with open(sample, 'rb') as handle:
            head = handle.read(3)
        self.assertNotEqual(head, b'\xef\xbb\xbf')
        print('H09 源码 %s 前 3 字节=%s' % (
            os.path.relpath(sample, ROOT), head.hex(' ').upper()))


class PersistenceTest(unittest.TestCase):
    """A01：录入后关程序、重开，数据与数值一致。"""

    def test_a01_reopen(self):
        env = TempEnv()
        try:
            env.add_purchase('2025-12-01', '张三', '小黄姜', '100', '3',
                             freight='240', loss_rate='5')
            env.add_sale('2025-12-02', '李四', '小黄姜', '10', '5')
            path = env.db_path
            backup_dir = env.backup_dir
            env.db.close()

            again = dbmod.Database(path, backup_dir)
            again.open()
            try:
                with again.read() as conn:
                    purchases = purchase_repo.list_rows(conn)
                    sales = sale_repo.list_rows(conn)
                self.assertEqual(len(purchases), 1)
                self.assertEqual(len(sales), 1)
                self.assertEqual(purchases[0]['weight_jin'], '100')
                self.assertEqual(purchases[0]['loss_rate'], '5')
                self.assertEqual(sales[0]['unit_price'], '5')
            finally:
                again.close()
        finally:
            env.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
