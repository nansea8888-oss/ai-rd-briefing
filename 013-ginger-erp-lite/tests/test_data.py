# -*- coding: utf-8 -*-
"""A/B/C/I/J 组：路径、进货、销售、CSV 导入、字段校验。"""

import os
import stat
import subprocess
import sys
import tempfile
import unittest

from ginger_erp.core import db as dbmod, model
from ginger_erp.core.csvread import CsvImportError
from ginger_erp.purchase import importer as purchase_importer
from ginger_erp.purchase import repo as purchase_repo
from ginger_erp.sale import importer as sale_importer
from ginger_erp.sale import repo as sale_repo
from tests.helpers import TempEnv, write_bytes, write_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PURCHASE_HEADER = '日期,供应商,品种,重量(斤),单价(元/斤),运费(元),损耗率(%),备注\n'
SALE_HEADER = '日期,客户,品种,重量(斤),售价(元/斤),备注\n'


class PathTest(unittest.TestCase):
    def test_a02_absolute_env(self):
        target = os.path.join(tempfile.mkdtemp(prefix='ginger_a02_'), 'e.db')
        resolved = dbmod.resolve_db_path({'GINGER_ERP_DB': target})
        self.assertEqual(resolved, os.path.abspath(target))
        database = dbmod.Database(resolved, os.path.join(os.path.dirname(target), 'bk'))
        database.open()
        with database.transaction() as conn:
            purchase_repo.insert(conn, {
                'buy_date': '2025-01-01', 'supplier': '张三', 'variety': '小黄姜',
                'weight_jin': '1', 'unit_price': '2', 'freight': '0',
                'loss_rate': '0', 'note': ''})
        database.close()
        self.assertTrue(os.path.exists(target))

    def test_a03_missing_directory_exit_2(self):
        missing = os.path.join(tempfile.mkdtemp(prefix='ginger_a03_'), 'no_such_dir', 'e.db')
        env = dict(os.environ)
        env['GINGER_ERP_DB'] = missing
        env['PYTHONPATH'] = ROOT
        proc = subprocess.run(
            [sys.executable, '-c',
             'import sys; from ginger_erp.main import main; sys.exit(main())'],
            cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn('目录不存在', proc.stderr)
        self.assertFalse(os.path.exists(missing))

    def test_a04_readonly_file_exit_3(self):
        folder = tempfile.mkdtemp(prefix='ginger_a04_')
        path = os.path.join(folder, 'e.db')
        database = dbmod.Database(path, os.path.join(folder, 'bk'))
        database.open()
        database.close()
        os.chmod(path, stat.S_IREAD)
        try:
            env = dict(os.environ)
            env['GINGER_ERP_DB'] = path
            env['PYTHONPATH'] = ROOT
            proc = subprocess.run(
                [sys.executable, '-c',
                 'import sys; from ginger_erp.main import main; sys.exit(main())'],
                cwd=ROOT, env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 3, proc.stderr)
            self.assertIn('不可写', proc.stderr)
        finally:
            os.chmod(path, stat.S_IWRITE)

    def test_a05_relative_path(self):
        resolved = dbmod.resolve_db_path(
            {'GINGER_ERP_DB': os.path.join('sub', 'e.db')}, cwd='D:\\tmp\\rel')
        self.assertEqual(resolved, os.path.abspath('D:\\tmp\\rel\\sub\\e.db'))

    def test_a05_startup_prints_absolute_path(self):
        import contextlib
        import io
        from ginger_erp import main as app_main
        folder = tempfile.mkdtemp(prefix='ginger_a05_')
        env = dict(os.environ)
        env['GINGER_ERP_DB'] = os.path.join('sub', 'e.db')
        env['GINGER_ERP_BACKUP_DIR'] = os.path.join(folder, 'bk')
        os.makedirs(os.path.join(folder, 'sub'))
        old_cwd = os.getcwd()
        buffer = io.StringIO()
        os.chdir(folder)
        try:
            with contextlib.redirect_stdout(buffer):
                database = app_main.create_database(env)
            database.close()
        finally:
            os.chdir(old_cwd)
        expected = os.path.join(folder, 'sub', 'e.db')
        self.assertIn(expected, buffer.getvalue())
        self.assertTrue(os.path.exists(expected))

    def test_a06_backup_dir_unwritable(self):
        env = TempEnv()
        try:
            blocker = os.path.join(env.root, 'blocker')
            write_text(blocker, 'not a directory')
            env.db.backup_dir = os.path.join(blocker, 'backups')
            path, error = env.db.make_backup()
            self.assertIsNone(path)
            self.assertIn('备份失败', error)
            env.add_purchase('2025-01-01', '张三', '小黄姜', '10', '2')
            self.assertEqual(env.count_purchases(), 1)
        finally:
            env.close()


class PurchaseSaleTest(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()

    def tearDown(self):
        self.env.close()

    def test_b01_b02_purchase(self):
        row = self.env.add_purchase('2025-11-01', '张三', '小黄姜', '100', '3',
                                    freight='240', loss_rate='5')
        self.assertIsNotNone(row['id'])
        rows = purchase_repo.query(self.env.db)
        self.assertEqual(len(rows), 1)
        from ginger_erp.core import calc
        self.assertEqual(model.as_text(calc.sellable_qty(
            rows[0]['weight_jin'], rows[0]['loss_rate'])), '95')

    def test_b03_order(self):
        self.env.add_purchase('2025-11-01', 'A', '小黄姜', '1', '1')
        self.env.add_purchase('2025-11-03', 'B', '小黄姜', '1', '1')
        self.env.add_purchase('2025-11-03', 'C', '小黄姜', '1', '1')
        rows = purchase_repo.query(self.env.db)
        self.assertEqual([row['buy_date'] for row in rows],
                         ['2025-11-03', '2025-11-03', '2025-11-01'])
        self.assertEqual(rows[0]['supplier'], 'C')
        self.assertEqual(rows[1]['supplier'], 'B')

    def test_b04_b06_filters(self):
        self.env.add_purchase('2025-11-01', '张三', '小黄姜', '1', '1')
        self.env.add_purchase('2025-11-15', '张三', '大黄姜', '1', '1')
        self.env.add_purchase('2025-12-01', '张三', '小黄姜', '1', '1')
        self.env.add_purchase('2025-11-20', '李四', '小黄姜', '1', '1')

        rows = purchase_repo.query(self.env.db, date_from='2025-11-01',
                                   date_to='2025-11-30')
        self.assertEqual(len(rows), 3)

        rows = purchase_repo.query(self.env.db, date_from='2025-11-01',
                                   date_to='2025-11-30', supplier='张三',
                                   variety='小黄姜')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['buy_date'], '2025-11-01')

    def test_c01_c02_sales(self):
        self.env.add_sale('2025-12-02', '李四', '小黄姜', '10', '5')
        row = self.env.add_sale('2025-12-03', '李四', '小黄姜', '10', '10',
                                unit=model.UNIT_KG)
        self.assertEqual(row['unit_price'], '5')
        with self.env.db.read() as conn:
            stored = conn.execute(
                'SELECT unit_price FROM sales WHERE id = ?', (row['id'],)).fetchone()[0]
        self.assertEqual(stored, '5')
        rows = sale_repo.query(self.env.db)
        self.assertEqual(len(rows), 2)

    def test_c03_c04_customer_filters(self):
        self.env.add_sale('2025-12-01', '李四', '小黄姜', '1', '1')
        self.env.add_sale('2025-12-01', '王五', '小黄姜', '1', '1')
        self.env.add_sale('2025-12-02', '李四', '大黄姜', '1', '1')
        rows = sale_repo.query(self.env.db, customer='李四')
        self.assertEqual(len(rows), 2)
        rows = sale_repo.query(self.env.db, date_from='2025-12-01',
                               date_to='2025-12-01', customer='李四',
                               variety='小黄姜')
        self.assertEqual(len(rows), 1)

    def test_j06_kilogram_stored_as_text(self):
        row = self.env.add_sale('2025-12-02', '李四', '小黄姜', '10', '3.1235',
                                unit=model.UNIT_KG)
        self.assertEqual(row['unit_price'], '1.56175')
        with self.env.db.read() as conn:
            stored = conn.execute(
                'SELECT unit_price FROM sales WHERE id = ?', (row['id'],)).fetchone()[0]
        self.assertEqual(stored, '1.56175')
        self.assertNotEqual(stored, '1.5618')


class CsvImportTest(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()
        self.tmp = tempfile.mkdtemp(prefix='ginger_csv_')

    def tearDown(self):
        self.env.close()

    def _file(self, name, text, encoding='utf-8-sig'):
        path = os.path.join(self.tmp, name)
        write_text(path, text, encoding=encoding)
        return path

    def test_i01_import_three(self):
        path = self._file('ok.csv', PURCHASE_HEADER +
                          '2025-01-01,张三,小黄姜,10,3,0,0,备注\n'
                          '2025-01-02,李四,小黄姜,20,3,0,0,\n'
                          '2025-01-03,王五,大黄姜,30,4,0,0,\n')
        result = purchase_importer.import_file(self.env.db, path)
        self.assertEqual(result.message(), '导入 3 行')
        self.assertEqual(self.env.count_purchases(), 3)

    def test_i02_empty_file(self):
        path = os.path.join(self.tmp, 'empty.csv')
        write_bytes(path, b'')
        with self.assertRaises(CsvImportError) as ctx:
            purchase_importer.import_file(self.env.db, path)
        self.assertEqual(str(ctx.exception), '文件为空')

    def test_i03_header_only(self):
        path = self._file('header.csv', PURCHASE_HEADER)
        with self.assertRaises(CsvImportError) as ctx:
            purchase_importer.import_file(self.env.db, path)
        self.assertIn('文件里没有数据行', str(ctx.exception))

    def test_i04_bad_header(self):
        path = self._file('bad_header.csv', '日期,供应商,品种\n2025-01-01,张三,小黄姜\n')
        with self.assertRaises(CsvImportError) as ctx:
            purchase_importer.import_file(self.env.db, path)
        self.assertIn('表头应为', str(ctx.exception))
        self.assertIn('实际', str(ctx.exception))

    def test_i05_missing_columns_line_number(self):
        path = self._file('short.csv', PURCHASE_HEADER +
                          '2025-01-01,张三,小黄姜,10,3,0,0,\n'
                          '2025-01-02,李四,小黄姜,20,3,0,0,\n'
                          '2025-01-03,王五,小黄姜,30,3\n')
        result = purchase_importer.import_file(self.env.db, path)
        self.assertEqual(result.failed, 1)
        self.assertEqual(result.errors[0][0], 4)
        self.assertIn('列数不足', result.errors[0][1])
        self.assertEqual(self.env.count_purchases(), 0)

    def test_i06_blank_row_skipped(self):
        path = self._file('blank.csv', PURCHASE_HEADER +
                          '2025-01-01,张三,小黄姜,10,3,0,0,\n'
                          ',,,,,,,\n')
        result = purchase_importer.import_file(self.env.db, path)
        self.assertEqual(result.ok, 1)
        self.assertEqual(result.skipped, 1)
        self.assertEqual(result.failed, 0)
        self.assertEqual(self.env.count_purchases(), 1)

    def test_i07_gbk(self):
        path = self._file('gbk.csv', PURCHASE_HEADER +
                          '2025-01-01,张三,小黄姜,10,3,0,0,\n', encoding='gbk')
        result = purchase_importer.import_file(self.env.db, path)
        self.assertEqual(result.ok, 1)
        with self.env.db.read() as conn:
            supplier = conn.execute('SELECT supplier FROM purchases').fetchone()[0]
        self.assertEqual(supplier, '张三')

    def test_i08_sale_import(self):
        path = self._file('sales.csv', SALE_HEADER +
                          '2025-01-01,王五,小黄姜,10,5,\n'
                          '2025-01-02,王五,小黄姜,20,5,\n'
                          '2025-01-03,赵六,大黄姜,30,6,\n')
        result = sale_importer.import_file(self.env.db, path)
        self.assertEqual(result.message(), '导入 3 行')
        self.assertEqual(self.env.count_sales(), 3)

    def test_i09_sale_bad_row_rolls_back(self):
        path = self._file('sales_bad.csv', SALE_HEADER +
                          '2025-01-01,王五,小黄姜,10,5,\n'
                          '2025-01-02,王五,小黄姜,10,abc,\n')
        result = sale_importer.import_file(self.env.db, path)
        self.assertEqual(result.failed, 1)
        self.assertEqual(self.env.count_sales(), 0)
        self.assertIn('请输入有效数字', result.message())

    def test_i10_bom_and_no_bom(self):
        bom = self._file('bom.csv', SALE_HEADER + '2025-01-01,王五,小黄姜,10,5,\n',
                         encoding='utf-8-sig')
        plain = self._file('plain.csv', SALE_HEADER + '2025-01-01,王五,小黄姜,10,5,\n',
                           encoding='utf-8')
        self.assertEqual(sale_importer.import_file(self.env.db, bom).ok, 1)
        self.assertEqual(sale_importer.import_file(self.env.db, plain).ok, 1)

    def test_i11_too_many_columns(self):
        path = self._file('wide.csv', SALE_HEADER +
                          '2025-01-01,王五,小黄姜,10,5,,多出来的列\n')
        result = sale_importer.import_file(self.env.db, path)
        self.assertEqual(result.failed, 1)
        self.assertIn('列数过多', result.errors[0][1])
        self.assertEqual(self.env.count_sales(), 0)

    def test_i12_bad_encoding(self):
        path = os.path.join(self.tmp, 'garbage.csv')
        write_bytes(path, b'\xff\xfe\xff\xfe\x81\x30\xff\xff')
        with self.assertRaises(CsvImportError) as ctx:
            purchase_importer.import_file(self.env.db, path)
        self.assertIn('编码无法识别', str(ctx.exception))

    def test_i13_duplicate_import_no_dedup(self):
        path = self._file('dup.csv', SALE_HEADER + '2025-01-01,王五,小黄姜,10,5,\n')
        sale_importer.import_file(self.env.db, path)
        sale_importer.import_file(self.env.db, path)
        self.assertEqual(self.env.count_sales(), 2)

    def test_i14_15_errors_5_valid(self):
        rows = []
        for index in range(5):
            rows.append('2025-01-0%d,张三,小黄姜,10,3,0,0,\n' % (index + 1))
        for index in range(15):
            rows.append('2025-01-0%d,张三,小黄姜,0,3,0,0,\n' % (index + 1))
        path = self._file('mixed.csv', PURCHASE_HEADER + ''.join(rows))
        result = purchase_importer.import_file(self.env.db, path)
        self.assertEqual(result.total, 20)
        self.assertEqual(result.failed, 15)
        self.assertEqual(result.ok, 0)
        self.assertEqual(result.message().splitlines()[0],
                         '共 20 行，成功 0 行，失败 15 行')
        self.assertLessEqual(len(result.message().splitlines()), 12)
        self.assertEqual(self.env.count_purchases(), 0)

    def test_i14b_blank_rows_counted(self):
        rows = []
        for index in range(3):
            rows.append('2025-01-0%d,张三,小黄姜,10,3,0,0,\n' % (index + 1))
        for index in range(15):
            rows.append('2025-01-0%d,张三,小黄姜,0,3,0,0,\n' % (index + 1))
        rows.append(',,,,,,,\n')
        rows.append(' , , , , , , \n')
        path = self._file('mixed2.csv', PURCHASE_HEADER + ''.join(rows))
        result = purchase_importer.import_file(self.env.db, path)
        self.assertEqual(result.total, 20)
        self.assertEqual(result.failed, 15)
        self.assertEqual(result.skipped, 2)
        self.assertEqual(result.message().splitlines()[0],
                         '共 20 行，成功 0 行，失败 15 行，跳过 2 行')
        self.assertEqual(self.env.count_purchases(), 0)

    def test_f01_csv_import_rollback(self):
        rows = []
        for index in range(10):
            weight = '0' if index == 4 else '10'
            rows.append('2025-02-0%d,张三,小黄姜,%s,3,0,0,\n' % ((index % 9) + 1, weight))
        path = self._file('ten.csv', PURCHASE_HEADER + ''.join(rows))
        result = purchase_importer.import_file(self.env.db, path)
        self.assertEqual(result.failed, 1)
        self.assertEqual(self.env.count_purchases(), 0)
        self.assertIn('第 6 行', result.message())


class ValidationTest(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()

    def tearDown(self):
        self.env.close()

    def _purchase(self, **overrides):
        values = {
            'buy_date': '2025-01-01', 'supplier': '张三', 'variety': '小黄姜',
            'weight_jin': '100', 'unit_price': '3', 'freight': '0',
            'loss_rate': '0', 'note': ''}
        values.update(overrides)
        return model.validate_purchase(values)

    def assert_rejected(self, message, **overrides):
        before = self.env.count_purchases()
        with self.assertRaises(model.ValidationError) as ctx:
            self._purchase(**overrides)
        self.assertIn(message, str(ctx.exception))
        self.assertEqual(self.env.count_purchases(), before)
        return str(ctx.exception)

    def test_j01_weight_zero(self):
        self.assert_rejected('重量必须大于 0', weight_jin='0')

    def test_j02_price_not_number(self):
        self.assert_rejected('请输入有效数字', unit_price='abc')

    def test_j03_loss_rate_100(self):
        self.assert_rejected('损耗率必须在 0 到 100 之间（不含 100）', loss_rate='100')

    def test_j04_future_date(self):
        import datetime
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        self.assert_rejected('日期不能晚于今天', buy_date=tomorrow)

    def test_j05_weight_four_decimals(self):
        self.assert_rejected('重量最多 3 位小数', weight_jin='1.2345')

    def test_j07_nan_inf(self):
        self.assert_rejected('请输入有效数字', weight_jin='nan')
        self.assert_rejected('请输入有效数字', weight_jin='inf')

    def test_j08_weight_too_large(self):
        self.assert_rejected('重量过大', weight_jin='100001')

    def test_j09_price_too_large(self):
        self.assert_rejected('单价过大', unit_price='10001')

    def test_j10_freight_too_large(self):
        self.assert_rejected('运费过大', freight='100001')

    def test_j11_amount_too_large(self):
        self.assert_rejected('单笔金额过大', weight_jin='1000', unit_price='2000')

    def test_j12_negative_weight(self):
        self.assert_rejected('重量必须大于 0', weight_jin='-5')

    def test_j13_negative_loss(self):
        self.assert_rejected('损耗率必须在 0 到 100 之间', loss_rate='-1')

    def test_j14_supplier_too_long(self):
        self.assert_rejected('供应商最多 50 字', supplier='张' * 60)

    def test_j15_bad_date(self):
        self.assert_rejected('日期格式应为 YYYY-MM-DD', buy_date='2026-13-45')

    def test_j16_empty_supplier(self):
        self.assert_rejected('请填写供应商', supplier='   ')

    def test_j17_negative_price(self):
        self.assert_rejected('单价必须大于 0', unit_price='-3')

    def test_j18_negative_freight(self):
        self.assert_rejected('运费不能为负数', freight='-10')

    def test_j19_decimals(self):
        self.assert_rejected('单价最多 4 位小数', unit_price='3.12345')
        self.assert_rejected('运费最多 2 位小数', freight='1.234')
        self.assert_rejected('损耗率最多 2 位小数', loss_rate='5.123')

    def test_j20_note_too_long(self):
        self.assert_rejected('备注最多 200 字', note='备' * 250)

    def test_j21_negative_inf(self):
        self.assert_rejected('请输入有效数字', unit_price='-inf')


if __name__ == '__main__':
    unittest.main(verbosity=2)
