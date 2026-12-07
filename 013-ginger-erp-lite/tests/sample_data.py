# -*- coding: utf-8 -*-
"""生成演示用少量数据（截图/手工体验用）。"""

import os
import sys

from ginger_erp.core import db as dbmod
from ginger_erp.purchase import repo as purchase_repo
from ginger_erp.sale import repo as sale_repo

PURCHASES = [
    ('2025-11-01', '张三', '小黄姜', '100', '3', '240', '5'),
    ('2025-11-05', '李四', '大黄姜', '200', '4', '0', '0'),
    ('2025-11-12', '张三', '老姜', '150', '4.5', '80', '2'),
]
SALES = [
    ('2025-11-08', '王五', '小黄姜', '60', '5'),
    ('2025-11-15', '赵六', '大黄姜', '100', '6'),
    ('2025-11-20', '王五', '老姜', '80', '6.5'),
]


def seed(db_path, backup_dir):
    if os.path.exists(db_path):
        return 0
    database = dbmod.Database(db_path, backup_dir)
    database.open()
    with database.transaction() as conn:
        for date, supplier, variety, weight, price, freight, loss in PURCHASES:
            purchase_repo.insert(conn, {
                'buy_date': date, 'supplier': supplier, 'variety': variety,
                'weight_jin': weight, 'unit_price': price, 'freight': freight,
                'loss_rate': loss, 'note': ''})
        for date, customer, variety, weight, price in SALES:
            sale_repo.insert(conn, {
                'sell_date': date, 'customer': customer, 'variety': variety,
                'weight_jin': weight, 'unit_price': price, 'note': ''})
    database.close()
    return 1


if __name__ == '__main__':
    created = seed(sys.argv[1], sys.argv[2])
    print('sample data created=%s' % created)
