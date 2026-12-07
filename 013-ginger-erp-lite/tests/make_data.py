# -*- coding: utf-8 -*-
"""造数脚本：固定随机种子 + 固定日期区间（ACCEPTANCE §七）。

用法：
    python tests/make_data.py <db_path> <backup_dir> [rows]
    python tests/make_data.py --csv <csv_path> [rows]
"""

import datetime
import os
import random
import sys

from ginger_erp.core import db as dbmod
from ginger_erp.purchase import repo as purchase_repo
from ginger_erp.sale import repo as sale_repo

SEED = 20261206
START = datetime.date(2024, 7, 1)
END = datetime.date(2026, 6, 30)          # 共 24 个月
VARIETIES = ['小黄姜', '大黄姜', '老姜', '嫩姜', '姜片', '姜粉', '沙姜', '南姜']
SUPPLIERS = ['供应商%02d' % index for index in range(1, 21)]
CUSTOMERS = ['客户%02d' % index for index in range(1, 31)]

PURCHASE_HEADER = '日期,供应商,品种,重量(斤),单价(元/斤),运费(元),损耗率(%),备注\n'


def stratified_dates(count):
    """把 count 条记录均匀铺满固定区间，保证任意 3 个月约 12.5%。"""
    total_days = (END - START).days + 1
    dates = []
    for index in range(count):
        offset = (index * total_days) // count
        dates.append(START + datetime.timedelta(days=offset))
    return dates


def _price(rng):
    return '%d.%02d' % (rng.randint(1, 19), rng.randint(0, 99))


def _loss(rng):
    return '%d.%02d' % (rng.randint(0, 19), rng.randint(0, 99))


def _freight(rng):
    return '%d.%02d' % (rng.randint(0, 499), rng.randint(0, 99))


def generate(db_path, backup_dir, purchases=10000, sales=10000, seed=SEED):
    rng = random.Random(seed)
    if os.path.exists(db_path):
        os.remove(db_path)
    database = dbmod.Database(db_path, backup_dir)
    database.open()
    purchase_dates = stratified_dates(purchases)
    sale_dates = stratified_dates(sales)
    with database.transaction() as conn:
        for index, day in enumerate(purchase_dates):
            purchase_repo.insert(conn, {
                'buy_date': day.isoformat(),
                'supplier': SUPPLIERS[rng.randrange(len(SUPPLIERS))],
                'variety': VARIETIES[rng.randrange(len(VARIETIES))],
                'weight_jin': str(rng.randint(1, 1000)),
                'unit_price': _price(rng),
                'freight': _freight(rng),
                'loss_rate': _loss(rng),
                'note': '造数%05d' % index,
            }, audit=False)
        for index, day in enumerate(sale_dates):
            sale_repo.insert(conn, {
                'sell_date': day.isoformat(),
                'customer': CUSTOMERS[rng.randrange(len(CUSTOMERS))],
                'variety': VARIETIES[rng.randrange(len(VARIETIES))],
                'weight_jin': str(rng.randint(1, 1000)),
                'unit_price': _price(rng),
                'note': '造数%05d' % index,
            }, audit=False)
    database.close()
    return purchases, sales


def generate_csv(path, rows=5000, seed=SEED + 1):
    rng = random.Random(seed)
    dates = stratified_dates(rows)
    lines = [PURCHASE_HEADER]
    for index, day in enumerate(dates):
        lines.append('%s,%s,%s,%d,%s,%s,%s,导入%05d\n' % (
            day.isoformat(),
            SUPPLIERS[rng.randrange(len(SUPPLIERS))],
            VARIETIES[rng.randrange(len(VARIETIES))],
            rng.randint(1, 1000),
            _price(rng), _freight(rng), _loss(rng), index))
    with open(path, 'w', encoding='utf-8-sig', newline='') as handle:
        handle.write(''.join(lines))
    return rows


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('usage: make_data.py <db_path> <backup_dir> [rows]')
        print('       make_data.py --csv <csv_path> [rows]')
        raise SystemExit(2)
    if sys.argv[1] == '--csv':
        count = int(sys.argv[3]) if len(sys.argv) > 3 else 5000
        print('CSV %s rows=%d' % (sys.argv[2], generate_csv(sys.argv[2], count)))
    else:
        rows = int(sys.argv[3]) if len(sys.argv) > 3 else 10000
        backup_dir = sys.argv[2]
        print('DB %s purchases=%d sales=%d' % (
            sys.argv[1], *generate(sys.argv[1], backup_dir, rows, rows)))
