# -*- coding: utf-8 -*-
"""库存与成本服务：按品种算库存量 / 库存成本 / 移动均价。"""

from ..core import calc
from ..purchase import repo as purchase_repo
from ..sale import repo as sale_repo


def build_rows(database):
    """返回 [{variety, qty, cost, avg, status}]（Decimal 原值）。"""
    with database.read() as conn:
        purchases = purchase_repo.all_rows(conn)
        sales = sale_repo.all_rows(conn)
    result = calc.replay(purchases, sales)
    rows = []
    for variety in sorted(result.inventory.keys()):
        state = result.inventory[variety]
        qty = state['qty']
        if qty > 0:
            status = '正常'
        elif qty == 0:
            status = '归零'
        else:
            status = '负库存'
        rows.append({
            'variety': variety,
            'qty': qty,
            'cost': state['cost'],
            'avg': state['avg'],
            'status': status,
        })
    return rows


def export_csv(path, rows):
    from ..core import csvio
    return csvio.write_csv(path, ['品种', '库存量(斤)', '库存成本(元)', '均价(元/斤)', '状态'],
                           rows)
