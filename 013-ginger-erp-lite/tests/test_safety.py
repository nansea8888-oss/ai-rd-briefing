# -*- coding: utf-8 -*-
"""F 组：事务、备份、恢复、只读保护（含故障注入）。"""

import glob
import os
import shutil
import sqlite3
import unittest

from ginger_erp.core import db as dbmod
from ginger_erp.purchase import importer as purchase_importer
from tests.helpers import (TempEnv, snapshot, snapshot_from_file, write_text)

PURCHASE_HEADER = '日期,供应商,品种,重量(斤),单价(元/斤),运费(元),损耗率(%),备注\n'


class AuditFailProxy(object):
    """F07：让 audit_log 的 INSERT 抛异常，验证业务也回滚。"""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=()):
        text = sql.strip().upper()
        if text.startswith('INSERT INTO AUDIT_LOG'):
            raise RuntimeError('fault injection: audit_log insert failed')
        return self._conn.execute(sql, params)

    def __getattr__(self, name):
        return getattr(self._conn, name)


class TransactionTest(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()

    def tearDown(self):
        self.env.close()

    def test_f07_audit_failure_rolls_back_business(self):
        real_connect = self.env.db.connect
        self.env.db.connect = lambda: AuditFailProxy(real_connect())
        before_purchase = self.env.count_purchases()
        before_audit = len(self.env.audit_rows())
        with self.assertRaises(RuntimeError):
            self.env.add_purchase('2025-03-01', '张三', '小黄姜', '100', '2')
        self.assertEqual(self.env.count_purchases(), before_purchase)
        self.assertEqual(len(self.env.audit_rows()), before_audit)
        print('\nF07 purchases=%d audit=%d（异常注入后均未变）'
              % (self.env.count_purchases(), len(self.env.audit_rows())))

    def test_f01_import_rolls_back(self):
        rows = []
        for index in range(10):
            weight = '0' if index == 4 else '10'
            rows.append('2025-02-0%d,张三,小黄姜,%s,3,0,0,\n'
                        % ((index % 9) + 1, weight))
        path = os.path.join(self.env.root, 'ten.csv')
        write_text(path, PURCHASE_HEADER + ''.join(rows), 'utf-8-sig')
        result = purchase_importer.import_file(self.env.db, path)
        self.assertEqual(result.failed, 1)
        self.assertEqual(self.env.count_purchases(), 0)
        self.assertEqual(len(self.env.audit_rows()), 0)


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()

    def tearDown(self):
        self.env.close()

    def _ledger_files(self):
        return sorted(glob.glob(os.path.join(self.env.backup_dir, 'ledger_*.db')))

    def _normal_files(self):
        return sorted(glob.glob(os.path.join(self.env.backup_dir,
                                             'ledger_[0-9]*.db')))

    def test_f02_first_start_backup(self):
        path, error = self.env.db.maybe_auto_backup()
        self.assertIsNone(error)
        self.assertIsNotNone(path)
        names = [os.path.basename(item) for item in self._normal_files()]
        self.assertEqual(len(names), 1)
        self.assertRegex(names[0], r'^ledger_\d{8}_\d{6}\.db$')
        ok, reason = dbmod.validate_db_file(path)
        self.assertTrue(ok, reason)

    def test_f18_same_day_only_once(self):
        self.env.db.maybe_auto_backup()
        self.env.db.maybe_auto_backup()
        self.assertEqual(len(self._normal_files()), 1)

    def test_f17_manual_backup(self):
        before_meta = self.env.db.maybe_auto_backup()
        self.assertIsNotNone(before_meta[0])
        path, error = self.env.db.make_backup()
        self.assertIsNone(error)
        self.assertIsNotNone(path)
        self.assertEqual(len(self._normal_files()), 2)

    def test_f03_cleanup_keeps_seven_and_pre_restore(self):
        source = self.env.db_path
        os.makedirs(self.env.backup_dir, exist_ok=True)
        dates = ['20260101_010101', '20260102_010101', '20260103_010101',
                 '20260104_010101', '20260105_010101', '20260106_010101',
                 '20260107_010101', '20260108_010101', '20260109_010101']
        for stamp in dates:
            shutil.copyfile(source, os.path.join(
                self.env.backup_dir, 'ledger_%s.db' % stamp))
        for stamp in ('20260101_020202', '20260102_020202'):
            shutil.copyfile(source, os.path.join(
                self.env.backup_dir, 'ledger_preRestore_%s.db' % stamp))
        removed = self.env.db.cleanup_backups()
        self.assertEqual(len(removed), 2)
        normal = [os.path.basename(item) for item in self._normal_files()]
        self.assertEqual(len(normal), 7)
        self.assertNotIn('ledger_20260101_010101.db', normal)
        self.assertNotIn('ledger_20260102_010101.db', normal)
        pre = glob.glob(os.path.join(self.env.backup_dir, 'ledger_preRestore_*.db'))
        self.assertEqual(len(pre), 2)  # F06
        print('\nF03 删除=%s 普通备份剩余=%d preRestore=%d'
              % (removed, len(normal), len(pre)))


class RestoreTest(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()
        self.env.add_purchase('2025-01-01', '张三', '小黄姜', '100', '2')
        self.backup, _ = self.env.db.make_backup()
        self.assertIsNotNone(self.backup)
        self.env.add_purchase('2025-01-02', '李四', '小黄姜', '50', '3')

    def tearDown(self):
        self.env.close()

    def _pre_restore_files(self):
        return glob.glob(os.path.join(self.env.backup_dir, 'ledger_preRestore_*.db'))

    def test_f05_restore_success(self):
        before = self.env.count_purchases()
        result = self.env.db.restore(self.backup)
        self.assertTrue(result['ok'], result)
        self.assertEqual(self.env.count_purchases(), 1)
        self.assertEqual(before, 2)
        self.assertTrue(os.path.exists(result['pre_restore']))
        actions = [row['action'] for row in self.env.audit_rows()]
        self.assertIn('restore', actions)
        with self.env.db.read() as conn:
            detail = conn.execute(
                "SELECT detail FROM audit_log WHERE action='restore'").fetchone()[0]
        self.assertIn('pre_restore', detail)

    def test_f04_reject_foreign_file_keeps_it(self):
        foreign = os.path.join(self.env.root, 'foreign.db')
        conn = sqlite3.connect(foreign)
        conn.execute('CREATE TABLE something (id INTEGER PRIMARY KEY)')
        conn.commit()
        conn.close()
        before = dbmod.file_sha256(self.env.db_path)
        result = self.env.db.restore(foreign)
        self.assertFalse(result['ok'])
        self.assertIn('不是本系统的账本', result['message'])
        self.assertTrue(os.path.exists(foreign))
        self.assertEqual(dbmod.file_sha256(self.env.db_path), before)

    def test_f09_corrupt_source(self):
        bad = os.path.join(self.env.root, 'bad.db')
        shutil.copyfile(self.backup, bad)
        with open(bad, 'r+b') as handle:
            handle.seek(0)
            handle.write(b'NOT A SQLITE FILE' * 10)
        before = dbmod.file_sha256(self.env.db_path)
        result = self.env.db.restore(bad)
        self.assertFalse(result['ok'])
        self.assertEqual(dbmod.file_sha256(self.env.db_path), before)

    def test_f10_step6_failure_rollback(self):
        before = snapshot(self.env)
        result = self.env.db.restore(self.backup, fault='copy_back')
        self.assertFalse(result['ok'])
        self.assertFalse(result['read_only'])
        self.assertIn('已回滚', result['message'])
        self.assertEqual(snapshot(self.env), before)
        self.assertEqual(self.env.count_purchases(), 2)
        self.assertFalse(self.env.db.read_only)

    def test_f11_step7_failure_rollback(self):
        before = snapshot(self.env)
        result = self.env.db.restore(self.backup, fault='reopen')
        self.assertFalse(result['ok'])
        self.assertFalse(result['read_only'])
        self.assertEqual(snapshot(self.env), before)
        self.assertEqual(self.env.count_purchases(), 2)

    def test_f12_rollback_then_validation_fails_readonly(self):
        original = self.env.db._copy_db
        calls = {'n': 0}

        def faulty(src, dst):
            calls['n'] += 1
            if calls['n'] == 2:  # 回滚写入坏文件
                with open(dst, 'wb') as handle:
                    handle.write(b'garbage' * 200)
                return
            return original(src, dst)

        self.env.db._copy_db = faulty
        result = self.env.db.restore(self.backup, fault='copy_back')
        self.env.db._copy_db = original
        self.assertTrue(result['read_only'], result)
        self.assertTrue(self.env.db.read_only)
        self.assertFalse(result['ok'])

    def test_f13_readonly_blocks_all_writes(self):
        self.env.db.enter_read_only('测试：只读保护')
        with self.assertRaises(dbmod.ReadOnlyError):
            self.env.add_purchase('2025-01-03', '王五', '小黄姜', '1', '1')
        with self.assertRaises(dbmod.ReadOnlyError):
            self.env.add_sale('2025-01-03', '王五', '小黄姜', '1', '1')
        from ginger_erp.purchase import repo as purchase_repo
        with self.assertRaises(dbmod.ReadOnlyError):
            purchase_repo.delete_purchase(self.env.db, 1)
        path = os.path.join(self.env.root, 'x.csv')
        write_text(path, PURCHASE_HEADER + '2025-01-03,王五,小黄姜,1,1,0,0,\n')
        with self.assertRaises(dbmod.ReadOnlyError):
            purchase_importer.import_file(self.env.db, path)
        backup, error = self.env.db.make_backup()
        self.assertIsNone(backup)
        self.assertIn('数据库处于异常状态', error)
        with self.assertRaises(dbmod.ReadOnlyError):
            self.env.db.restore(self.backup)
        self.assertEqual(self.env.count_purchases(), 2)

    def test_f14a_audit_fail_degrades_to_file(self):
        result = self.env.db.restore(self.backup, fault='audit')
        self.assertTrue(result['ok'])
        self.assertFalse(result['read_only'])
        self.assertIn('degraded_log', result)
        path = result['degraded_log']
        self.assertTrue(os.path.exists(path))
        with open(path, 'r', encoding='utf-8') as handle:
            text = handle.read()
        self.assertIn('来源=', text)
        self.assertIn('已记录到文件', result['message'])
        print('\nF14a 降级日志=%s' % os.path.basename(path))

    def test_f14b_both_logs_fail_readonly(self):
        source = snapshot_from_file(self.backup)
        result = self.env.db.restore(self.backup, fault='restore_log')
        self.assertTrue(result['ok'])
        self.assertTrue(result['read_only'])
        self.assertTrue(self.env.db.read_only)
        # 数据已恢复，不得再次回滚
        self.assertEqual(snapshot(self.env), source)

    def test_f15a_pre_restore_failure_main_untouched(self):
        original = self.env.db._copy_db

        def failing(src, dst):
            raise OSError('fault injection: preRestore failed')

        self.env.db._copy_db = failing
        before = dbmod.file_sha256(self.env.db_path)
        result = self.env.db.restore(self.backup)
        self.env.db._copy_db = original
        self.assertFalse(result['ok'])
        self.assertFalse(result['read_only'])
        self.assertEqual(dbmod.file_sha256(self.env.db_path), before)
        self.assertTrue(os.path.exists(self.backup))
        self.assertEqual(self.env.count_purchases(), 2)

    def test_f15b_pre_restore_invalid_deleted(self):
        original = self.env.db._copy_db

        def faulty(src, dst):
            result = original(src, dst)
            if 'preRestore' in dst:
                with open(dst, 'wb') as handle:
                    handle.write(b'broken backup')
            return result

        self.env.db._copy_db = faulty
        before = dbmod.file_sha256(self.env.db_path)
        result = self.env.db.restore(self.backup)
        self.env.db._copy_db = original
        self.assertFalse(result['ok'])
        self.assertFalse(result['read_only'])
        self.assertIn('已删除本次无效备份', result['message'])
        self.assertEqual(dbmod.file_sha256(self.env.db_path), before)
        self.assertEqual(self._pre_restore_files(), [])
        self.assertTrue(os.path.exists(self.backup))
        print('\nF15b 主库哈希不变=%s 无效preRestore已删=是'
              % before[:16])

    def test_f15c_three_delete_rules(self):
        # ① 已存在的有效 preRestore：清理不删
        old_pre = os.path.join(self.env.backup_dir,
                               'ledger_preRestore_20250101_010101.db')
        shutil.copyfile(self.backup, old_pre)
        self.env.db.cleanup_backups()
        self.assertTrue(os.path.exists(old_pre))
        # ② 本次生成但校验失败的 preRestore：删除（见 F15b）
        # ③ 用户历史文件校验失败：保留（见 F04）
        foreign = os.path.join(self.env.root, 'user_old.db')
        conn = sqlite3.connect(foreign)
        conn.execute('CREATE TABLE only_one (id INTEGER)')
        conn.commit()
        conn.close()
        result = self.env.db.restore(foreign)
        self.assertFalse(result['ok'])
        self.assertTrue(os.path.exists(foreign))


class CorruptDbTest(unittest.TestCase):
    def test_f08_corrupt_db_exit_4(self):
        folder = TempEnv()
        path = folder.db_path
        folder.db.close()
        with open(path, 'r+b') as handle:
            handle.seek(0)
            handle.write(b'CORRUPTED' * 500)
        before = dbmod.file_sha256(path)
        database = dbmod.Database(path, os.path.join(folder.root, 'bk'))
        with self.assertRaises(dbmod.DbError) as ctx:
            database.open()
        self.assertEqual(ctx.exception.exit_code, 4)
        self.assertTrue(os.path.exists(path))
        self.assertEqual(dbmod.file_sha256(path), before)
        folder.close()


class ReadOnlyExitTest(unittest.TestCase):
    """SPEC §9.2.6：只读保护退出码非 0，下次启动提示上次异常退出。"""

    def test_readonly_exit_code_5_and_marker(self):
        from unittest import mock
        from ginger_erp import main as app_main

        folder = TempEnv()
        db_path = folder.db_path
        backup_dir = folder.backup_dir
        folder.db.close()

        class FakeApp(object):
            def __init__(self, database):
                self.db = database

            def set_status(self, text, level='info'):
                self.status = (text, level)

            def run(self, on_ready=None):
                self.db.enter_read_only('测试：只读保护')

        environ = {'GINGER_ERP_DB': db_path,
                   'GINGER_ERP_BACKUP_DIR': backup_dir}
        try:
            with mock.patch.dict(os.environ, environ), \
                    mock.patch('ginger_erp.ui.app.App', FakeApp):
                code = app_main.main()
            self.assertEqual(code, 5)
            database = dbmod.Database(db_path, backup_dir)
            database.open()
            try:
                reason = database.consume_abnormal_exit()
            finally:
                database.close()
            self.assertIn('只读保护', reason)
        finally:
            folder.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
