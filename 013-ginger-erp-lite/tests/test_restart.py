# -*- coding: utf-8 -*-
"""R06：A01 完整程序重启 / A02 实际启动证明程序目录没有默认库。

A01：两个独立子进程（write → 退出 → read），断言全部字段一致。
A02：真实 `python -m ginger_erp` 启动，证明数据落在 GINGER_ERP_DB，程序目录不生成默认库。
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

from ginger_erp.core import db as dbmod
from ginger_erp.purchase import repo as purchase_repo
from tests.helpers import TempEnv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOW_TITLE = '生姜进销存管理系统'


def _base_env(**extra):
    env = dict(os.environ)
    env['PYTHONPATH'] = ROOT
    env['GINGER_ERP_OFFSCREEN'] = '1'
    env.update(extra)
    return env


class RestartPersistenceTest(unittest.TestCase):
    """A01：关进程 → 重开，全部字段一致。"""

    def test_a01_full_restart_keeps_all_fields(self):
        work = tempfile.mkdtemp(prefix='ginger_a01_')
        db_path = os.path.join(work, 'ledger.db')
        backup_dir = os.path.join(work, 'backups')
        env = _base_env()
        try:
            write_out = os.path.join(work, 'write.json')
            read_out = os.path.join(work, 'read.json')
            first = subprocess.run(
                [sys.executable, os.path.join(ROOT, 'tests', 'restart_driver.py'),
                 'write', db_path, backup_dir, write_out],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertTrue(os.path.exists(write_out))

            second = subprocess.run(
                [sys.executable, os.path.join(ROOT, 'tests', 'restart_driver.py'),
                 'read', db_path, backup_dir, read_out],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(second.returncode, 0, second.stderr)

            with open(write_out, 'r', encoding='utf-8') as handle:
                written = json.load(handle)
            with open(read_out, 'r', encoding='utf-8') as handle:
                reread = json.load(handle)
            self.assertNotEqual(written['pid'], reread['pid'],
                                '必须是两个不同进程')
            self.assertEqual(written['data'], reread['data'],
                             '重启后全部字段必须逐字段一致')
            self.assertEqual(len(written['data']['purchases']), 1)
            self.assertEqual(len(written['data']['sales']), 1)

            purchase = written['data']['purchases'][0]
            sale = written['data']['sales'][0]
            # purchases: id,buy_date,supplier,variety,weight_jin,unit_price,
            #            freight,loss_rate,note,created_at
            self.assertEqual(purchase[1], '2026-01-05')
            self.assertEqual(purchase[2], '张三')
            self.assertEqual(purchase[3], '小黄姜')
            self.assertEqual(purchase[4], '100')
            self.assertEqual(purchase[5], '3')
            self.assertEqual(purchase[6], '240')
            self.assertEqual(purchase[7], '5')
            self.assertEqual(purchase[8], '重启测试')
            self.assertTrue(purchase[9])
            # sales: id,sell_date,customer,variety,weight_jin,unit_price,note,created_at
            self.assertEqual(sale[1], '2026-01-06')
            self.assertEqual(sale[2], '李四')
            self.assertEqual(sale[3], '小黄姜')
            self.assertEqual(sale[4], '10')
            self.assertEqual(sale[5], '5')   # 10 元/公斤 → 5 元/斤
            self.assertTrue(sale[7])

            print('\nA01 进程1 pid=%s 进程2 pid=%s（完整重启）'
                  % (written['pid'], reread['pid']))
            print('A01 purchases=%r' % (purchase,))
            print('A01 sales    =%r' % (sale,))
            print('A01 全部字段一致=%s' % (written['data'] == reread['data']))
        finally:
            shutil.rmtree(work, ignore_errors=True)


class StartupPathTest(unittest.TestCase):
    """A02：真实启动，证明程序目录不生成默认库。"""

    def test_a02_real_start_no_default_db(self):
        work = tempfile.mkdtemp(prefix='ginger_a02_')
        db_path = os.path.join(work, 'e.db')
        backup_dir = os.path.join(work, 'backups')
        marker = os.path.join(work, 'ready.txt')
        program_dir = ROOT
        default_db = os.path.join(program_dir, 'ginger_erp.db')
        existed_before = os.path.exists(default_db)
        hash_before = dbmod.file_sha256(default_db) if existed_before else None
        proc = None
        try:
            env = _base_env(GINGER_ERP_DB=db_path,
                            GINGER_ERP_BACKUP_DIR=backup_dir,
                            GINGER_ERP_READY_FILE=marker)
            proc = subprocess.Popen(
                [sys.executable, '-m', 'ginger_erp'], cwd=work, env=env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            deadline = time.time() + 40
            while time.time() < deadline and not os.path.exists(marker):
                time.sleep(0.1)
            self.assertTrue(os.path.exists(marker), '程序未在 40 秒内就绪')

            self.assertTrue(os.path.exists(db_path), '未在 GINGER_ERP_DB 指定的位置建库')
            if existed_before:
                # 程序目录本来就有默认库：不得被本次启动改写
                self.assertEqual(dbmod.file_sha256(default_db), hash_before,
                                 '程序目录默认库被本次启动改写')
            else:
                self.assertFalse(os.path.exists(default_db),
                                 '程序目录生成了默认库：%s' % default_db)

            # 程序确实绑定这个文件：通过同一文件写入一条，程序侧能看到
            database = dbmod.Database(db_path, backup_dir)
            database.open()
            try:
                purchase_repo.save_purchase(database, {
                    'buy_date': '2026-02-01', 'supplier': '张三',
                    'variety': '小黄姜', 'weight_jin': '10', 'unit_price': '3',
                    'freight': '0', 'loss_rate': '0', 'note': 'A02'})
                rows = purchase_repo.load_all(database)
            finally:
                database.close()
            self.assertEqual(len(rows), 1)

            time.sleep(1.0)
            backups = os.listdir(backup_dir) if os.path.isdir(backup_dir) else []
            self.assertTrue(any(name.startswith('ledger_') for name in backups),
                            '未在 GINGER_ERP_BACKUP_DIR 生成自动备份')
            self.assertTrue(os.path.exists(db_path))
            if existed_before:
                self.assertEqual(dbmod.file_sha256(default_db), hash_before)

            conn = sqlite3.connect(db_path)
            try:
                count = conn.execute('SELECT COUNT(*) FROM purchases').fetchone()[0]
            finally:
                conn.close()
            self.assertEqual(count, 1)

            print('\nA02 启动进程 pid=%d（真实 `python -m ginger_erp`）' % proc.pid)
            print('A02 GINGER_ERP_DB=%s 存在=True 行数=%d' % (db_path, count))
            print('A02 程序目录默认库 %s 存在=%s'
                  % (default_db, os.path.exists(default_db)))
            print('A02 GINGER_ERP_BACKUP_DIR 自动备份=%s' % backups)
        finally:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except Exception:
                    proc.kill()
            shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
