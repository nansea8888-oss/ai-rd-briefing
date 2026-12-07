# -*- coding: utf-8 -*-
"""F 组：事务、备份、恢复、只读保护（含故障注入）。"""

import glob
import os
import shutil
import sqlite3
import subprocess
import sys
import unittest

from ginger_erp.core import db as dbmod
from ginger_erp.purchase import importer as purchase_importer
from tests.helpers import (TempEnv, snapshot, snapshot_from_file, write_text)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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
        before_hash = dbmod.file_sha256(self.env.db_path)
        seen = {}
        state = {'reopen': 0}
        original_rollback = self.env.db._rollback
        original_reopen = self.env.db._reopen

        def spy_rollback(pre_path, cause):
            # 回滚入口先取证：此时主库应当已经被“写了一半”
            seen['hash_at_rollback'] = dbmod.file_sha256(self.env.db_path)
            seen['cause'] = cause
            return original_rollback(pre_path, cause)

        def spy_reopen():
            state['reopen'] += 1
            return original_reopen()

        self.env.db._rollback = spy_rollback
        self.env.db._reopen = spy_reopen
        try:
            result = self.env.db.restore(self.backup, fault='copy_back')
        finally:
            self.env.db._rollback = original_rollback
            self.env.db._reopen = original_reopen

        self.assertFalse(result['ok'], result)
        self.assertFalse(result['read_only'])
        self.assertIn('已回滚', result['message'])
        after_hash = dbmod.file_sha256(self.env.db_path)
        # ① 故障发生时主库确实已被覆盖（不是“写回之前”抛异常）
        self.assertNotEqual(seen['hash_at_rollback'], before_hash)
        # ② 回滚把主库从“写了一半”的坏状态里救回来了
        self.assertNotEqual(after_hash, seen['hash_at_rollback'])
        self.assertEqual(snapshot(self.env), before)
        self.assertEqual(snapshot_from_file(result['pre_restore']), before)
        self.assertEqual(self.env.count_purchases(), 2)
        self.assertFalse(self.env.db.read_only)
        # ③ 回滚后重新连接 + 双重校验
        self.assertGreaterEqual(state['reopen'], 1)
        conn = self.env.db.connect()
        self.assertEqual(
            conn.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        ok, reason = dbmod.validate_db_file(self.env.db_path)
        self.assertTrue(ok, reason)
        print('\nF10 主库 SHA256 恢复前      = %s' % before_hash)
        print('F10 第6步失败瞬间（部分覆盖）= %s' % seen['hash_at_rollback'])
        print('F10 回滚后                  = %s' % after_hash)
        print('F10 回滚后数据与恢复前一致=%s（逐字节由 SQLite backup 重建）'
              % (snapshot(self.env) == before))
        print('F10 回滚后重连次数=%d integrity_check=ok 结构校验=%s'
              % (state['reopen'], reason))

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

    def test_f14b_restore_log_write_fails_readonly(self):
        # 真实制造降级日志写入失败：同名目录占位，open(path, 'a') 必失败
        import datetime
        import io
        from contextlib import redirect_stderr
        log_name = 'restore-log-%s.txt' % datetime.date.today().strftime('%Y%m%d')
        blocker = os.path.join(self.env.backup_dir, log_name)
        os.makedirs(blocker)
        source = snapshot_from_file(self.backup)
        buffer = io.StringIO()
        with redirect_stderr(buffer):
            result = self.env.db.restore(self.backup, fault='audit')
        stderr = buffer.getvalue()
        self.assertTrue(result['ok'], result)
        self.assertTrue(result['read_only'])
        self.assertTrue(self.env.db.read_only)
        self.assertIn('只读保护', result['message'])
        self.assertIn('[只读保护]', stderr)
        # 数据已恢复，不得再次回滚
        self.assertEqual(snapshot(self.env), source)
        self.assertTrue(os.path.isdir(blocker))
        # 只读后任何写入都被拒（证明没有二次回滚，也没有继续写）
        with self.assertRaises(dbmod.ReadOnlyError):
            self.env.add_purchase('2025-01-09', '王五', '小黄姜', '1', '1')
        with self.assertRaises(dbmod.ReadOnlyError):
            self.env.db.restore(self.backup)
        print('\nF14b 降级日志路径=%s 是目录=%s 写入失败=真实'
              % (os.path.basename(blocker), os.path.isdir(blocker)))
        print('F14b stderr=%r' % stderr.strip())
        print('F14b 数据已恢复=%s 只读保护=%s 回复后二次回滚=无'
              % (snapshot(self.env) == source, self.env.db.read_only))

    def test_f15a_pre_restore_failure_main_untouched(self):
        original = self.env.db._copy_db

        def failing(src, dst):
            raise OSError('fault injection: preRestore failed')

        self.env.db._copy_db = failing
        before = dbmod.file_sha256(self.env.db_path)
        result = self.env.db.restore(self.backup)
        self.env.db._copy_db = original
        after = dbmod.file_sha256(self.env.db_path)
        self.assertFalse(result['ok'])
        self.assertFalse(result['read_only'])
        self.assertEqual(before, after)
        self.assertTrue(os.path.exists(self.backup))
        self.assertEqual(self.env.count_purchases(), 2)
        print('\nF15a 主库 SHA256（恢复前）=%s' % before)
        print('F15a 主库 SHA256（失败后）=%s' % after)
        print('F15a 两值相等=%s' % (before == after))
        print('F15a 用户历史文件=%s' % self.backup)
        print('F15a 用户历史文件存在=%s' % os.path.exists(self.backup))
        print('F15a 拒绝原因=%s' % result.get('message'))

    def test_f15b_pre_restore_invalid_deleted(self):
        original = self.env.db._copy_db
        created = {}

        def faulty(src, dst):
            result = original(src, dst)
            if 'preRestore' in dst:
                created['path'] = dst
                with open(dst, 'wb') as handle:
                    handle.write(b'broken backup')
            return result

        self.env.db._copy_db = faulty
        before = dbmod.file_sha256(self.env.db_path)
        result = self.env.db.restore(self.backup)
        self.env.db._copy_db = original
        after = dbmod.file_sha256(self.env.db_path)
        self.assertFalse(result['ok'])
        self.assertFalse(result['read_only'])
        self.assertIn('已删除本次无效备份', result['message'])
        self.assertEqual(before, after)
        # 断言：本次生成的无效 preRestore 文件确实不存在
        self.assertIn('path', created)
        self.assertFalse(os.path.exists(created['path']))
        self.assertEqual(self._pre_restore_files(), [])
        self.assertTrue(os.path.exists(self.backup))
        print('\nF15b 主库 SHA256（恢复前）=%s' % before)
        print('F15b 主库 SHA256（失败后）=%s' % after)
        print('F15b 两值相等=%s' % (before == after))
        print('F15b 本次无效preRestore=%s' % created['path'])
        print('F15b 本次无效preRestore存在=%s（断言：已删除）'
              % os.path.exists(created['path']))
        print('F15b 无效preRestore残留=%d' % len(self._pre_restore_files()))
        print('F15b 用户历史文件=%s' % self.backup)
        print('F15b 用户历史文件存在=%s' % os.path.exists(self.backup))
        print('F15b 拒绝原因=%s' % result.get('message'))

    def test_f15c_same_timestamp_restores_never_overwrite(self):
        """R02：同一时间戳连续两次恢复，必须继续找空位，绝不覆盖已有 preRestore。"""
        from unittest import mock
        fixed = '20260101_010101'
        base = os.path.join(self.env.backup_dir,
                            'ledger_preRestore_%s.db' % fixed)
        first = os.path.join(self.env.backup_dir,
                             'ledger_preRestore_%s_1.db' % fixed)
        shutil.copyfile(self.backup, base)
        shutil.copyfile(self.backup, first)
        base_hash = dbmod.file_sha256(base)
        first_hash = dbmod.file_sha256(first)

        with mock.patch.object(dbmod, 'stamp', return_value=fixed):
            r1 = self.env.db.restore(self.backup)
            r2 = self.env.db.restore(self.backup)

        self.assertTrue(r1['ok'], r1)
        self.assertTrue(r2['ok'], r2)
        self.assertEqual(os.path.basename(r1['pre_restore']),
                         'ledger_preRestore_%s_2.db' % fixed)
        self.assertEqual(os.path.basename(r2['pre_restore']),
                         'ledger_preRestore_%s_3.db' % fixed)
        self.assertEqual(dbmod.file_sha256(base), base_hash)
        self.assertEqual(dbmod.file_sha256(first), first_hash)
        self.assertTrue(os.path.exists(r1['pre_restore']))
        self.assertTrue(os.path.exists(r2['pre_restore']))
        self.env.db.cleanup_backups()
        pre = sorted(os.path.basename(p) for p in self._pre_restore_files())
        self.assertEqual(len(pre), 4)
        print('\nF15c 同一时间戳=%s 生成=%s / %s'
              % (fixed, os.path.basename(r1['pre_restore']),
                 os.path.basename(r2['pre_restore'])))
        print('F15c 已有历史备份未被覆盖：base=%s _1=%s'
              % (dbmod.file_sha256(base) == base_hash,
                 dbmod.file_sha256(first) == first_hash))
        print('F15c 清理后 preRestore 文件=%s' % pre)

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


class CorruptStartupTest(unittest.TestCase):
    """F08：真实启动子进程，证据是进程退出码本身。"""

    def test_f08_corrupt_db_real_exit_code_4(self):
        folder = TempEnv()
        path = folder.db_path
        backup_dir = folder.backup_dir
        folder.db.close()
        try:
            with open(path, 'r+b') as handle:
                handle.seek(0)
                handle.write(b'CORRUPTED' * 500)
            before = dbmod.file_sha256(path)
            env = dict(os.environ)
            env['GINGER_ERP_DB'] = path
            env['GINGER_ERP_BACKUP_DIR'] = backup_dir
            env['PYTHONPATH'] = ROOT
            proc = subprocess.run(
                [sys.executable, '-c',
                 'import sys; from ginger_erp.main import main; sys.exit(main())'],
                cwd=ROOT, env=env, capture_output=True, text=True)
            after = dbmod.file_sha256(path)
            self.assertEqual(proc.returncode, 4, proc.stderr)
            self.assertIn('数据库损坏或不是本系统账本', proc.stderr)
            self.assertTrue(os.path.exists(path))
            self.assertEqual(before, after)
            print('\nF08 子进程退出码=%d' % proc.returncode)
            print('F08 stderr=%r' % proc.stderr.strip())
            print('F08 主库 SHA256 前=%s' % before)
            print('F08 主库 SHA256 后=%s' % after)
            print('F08 文件仍在=%s 未被自动重建/删除=%s'
                  % (os.path.exists(path), before == after))
        finally:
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
