# -*- coding: utf-8 -*-
"""测试公共设施。"""

import os
import shutil
import sqlite3
import tempfile

from ginger_erp.core import db as dbmod
from ginger_erp.purchase import repo as purchase_repo
from ginger_erp.sale import repo as sale_repo


class TempEnv(object):
    """临时数据库 + 临时备份目录。"""

    def __init__(self, name='ledger'):
        self.root = tempfile.mkdtemp(prefix='ginger_erp_test_')
        self.db_path = os.path.join(self.root, name + '.db')
        self.backup_dir = os.path.join(self.root, 'backups')
        self.db = dbmod.Database(self.db_path, self.backup_dir)
        self.db.open()

    def add_purchase(self, buy_date, supplier, variety, weight, price,
                     freight='0', loss_rate='0', note=''):
        return purchase_repo.save_purchase(self.db, {
            'buy_date': buy_date,
            'supplier': supplier,
            'variety': variety,
            'weight_jin': weight,
            'unit_price': price,
            'freight': freight,
            'loss_rate': loss_rate,
            'note': note,
        })

    def add_sale(self, sell_date, customer, variety, weight, price,
                 unit='元/斤', note=''):
        return sale_repo.save_sale(self.db, {
            'sell_date': sell_date,
            'customer': customer,
            'variety': variety,
            'weight_jin': weight,
            'unit_price': price,
            'price_unit': unit,
            'note': note,
        })

    def purchases(self):
        return purchase_repo.load_all(self.db)

    def sales(self):
        return sale_repo.load_all(self.db)

    def replay(self):
        from ginger_erp.core import calc
        return calc.replay(self.purchases(), self.sales())

    def count_purchases(self):
        with self.db.read() as conn:
            return purchase_repo.count(conn)

    def count_sales(self):
        with self.db.read() as conn:
            return sale_repo.count(conn)

    def audit_rows(self):
        with self.db.read() as conn:
            return conn.execute('SELECT * FROM audit_log ORDER BY id').fetchall()

    def close(self):
        try:
            self.db.close()
        except Exception:
            pass
        shutil.rmtree(self.root, ignore_errors=True)


def write_bytes(path, data):
    with open(path, 'wb') as handle:
        handle.write(data)
    return path


def snapshot(env):
    """逻辑快照：purchases / sales 全部行（用于回滚前后一致性对比）。"""
    with env.db.read() as conn:
        purchases = [tuple(row) for row in
                     conn.execute('SELECT * FROM purchases ORDER BY id')]
        sales = [tuple(row) for row in
                 conn.execute('SELECT * FROM sales ORDER BY id')]
    return purchases, sales


def snapshot_from_file(path):
    """直接读一个 .db 文件的行快照（用于对比备份内容）。"""
    conn = sqlite3.connect(path)
    try:
        purchases = [tuple(row) for row in
                     conn.execute('SELECT * FROM purchases ORDER BY id')]
        sales = [tuple(row) for row in
                 conn.execute('SELECT * FROM sales ORDER BY id')]
    finally:
        conn.close()
    return purchases, sales


def write_text(path, text, encoding='utf-8'):
    with open(path, 'w', encoding=encoding, newline='') as handle:
        handle.write(text)
    return path
