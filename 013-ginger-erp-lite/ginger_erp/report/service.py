# -*- coding: utf-8 -*-
"""报表服务：月度汇总 / 品种分析 / 供应商分析 / 客户分析（SPEC §8.9）。"""

import calendar
from decimal import Decimal

from ..core import calc, model
from ..purchase import repo as purchase_repo
from ..sale import repo as sale_repo

ZERO = Decimal(0)
HUNDRED = Decimal(100)


def _load(database):
    with database.read() as conn:
        purchases = purchase_repo.all_rows(conn)
        sales = sale_repo.all_rows(conn)
    replay = calc.replay(purchases, sales)
    return purchases, sales, replay


def month_bounds(month):
    """'YYYY-MM' -> ('YYYY-MM-01', 'YYYY-MM-最后一天')"""
    try:
        year, mon = month.split('-')
        year = int(year)
        mon = int(mon)
        last = calendar.monthrange(year, mon)[1]
    except (ValueError, TypeError):
        raise model.ValidationError('月份格式应为 YYYY-MM')
    return '%04d-%02d-01' % (year, mon), '%04d-%02d-%02d' % (year, mon, last)


def _sale_profit(sale, replay):
    sale_id = int(sale['id'])
    amount = calc.sale_amount(sale['weight_jin'], sale['unit_price'])
    cost = replay.sale_cost.get(sale_id, ZERO)
    flag = replay.sale_flag.get(sale_id, calc.FLAG_UNKNOWN)
    return amount, cost, amount - cost, flag


def monthly_summary(database, month):
    start, end = month_bounds(month)
    purchases, sales, replay = _load(database)

    purchase_amount = ZERO
    for row in purchases:
        day = str(row['buy_date'])
        if start <= day <= end:
            purchase_amount += calc.purchase_cost(
                row['weight_jin'], row['unit_price'], row['freight'])

    sales_amount = ZERO
    profit_exact = ZERO
    profit_all = ZERO
    est_count = 0
    for row in sales:
        day = str(row['sell_date'])
        if not (start <= day <= end):
            continue
        amount, _cost, profit, flag = _sale_profit(row, replay)
        sales_amount += amount
        profit_all += profit
        if flag == calc.FLAG_EXACT:
            profit_exact += profit
        else:
            est_count += 1

    rate = (profit_all / sales_amount * HUNDRED) if sales_amount != 0 else None
    return {
        'month': month,
        'purchase_amount': purchase_amount,
        'sales_amount': sales_amount,
        'profit_exact': profit_exact,
        'profit_all': profit_all,
        'estimated_count': est_count,
        'rate': rate,
    }


def variety_analysis(database):
    purchases, sales, replay = _load(database)
    table = {}

    def slot(variety):
        if variety not in table:
            table[variety] = {
                'variety': variety,
                'purchase_count': 0,
                'purchase_weight': ZERO,
                'purchase_sellable': ZERO,
                'purchase_amount': ZERO,
                'sale_count': 0,
                'sale_weight': ZERO,
                'sale_amount': ZERO,
                'profit': ZERO,
                'estimated_count': 0,
            }
        return table[variety]

    for row in purchases:
        item = slot(row['variety'])
        item['purchase_count'] += 1
        item['purchase_weight'] += calc.dec(row['weight_jin'])
        item['purchase_sellable'] += calc.sellable_qty(
            row['weight_jin'], row['loss_rate'])
        item['purchase_amount'] += calc.purchase_cost(
            row['weight_jin'], row['unit_price'], row['freight'])

    for row in sales:
        item = slot(row['variety'])
        amount, _cost, profit, flag = _sale_profit(row, replay)
        item['sale_count'] += 1
        item['sale_weight'] += calc.dec(row['weight_jin'])
        item['sale_amount'] += amount
        item['profit'] += profit
        if flag != calc.FLAG_EXACT:
            item['estimated_count'] += 1

    rows = []
    for variety in sorted(table):
        item = table[variety]
        state = replay.inventory.get(variety)
        qty = state['qty'] if state else ZERO
        cost = state['cost'] if state else ZERO
        avg = state['avg'] if state else None
        item['qty'] = qty
        item['cost'] = cost
        item['avg'] = avg
        item['rate'] = (item['profit'] / item['sale_amount'] * HUNDRED
                        if item['sale_amount'] != 0 else None)
        rows.append(item)
    return rows


def supplier_analysis(database):
    purchases, _sales, _replay = _load(database)
    table = {}
    for row in purchases:
        supplier = row['supplier']
        if supplier not in table:
            table[supplier] = {'supplier': supplier, 'count': 0,
                               'weight': ZERO, 'amount': ZERO}
        item = table[supplier]
        item['count'] += 1
        item['weight'] += calc.dec(row['weight_jin'])
        item['amount'] += calc.purchase_cost(
            row['weight_jin'], row['unit_price'], row['freight'])
    rows = []
    for supplier in sorted(table):
        item = table[supplier]
        item['avg'] = (item['amount'] / item['weight']
                       if item['weight'] != 0 else None)
        rows.append(item)
    return rows


def customer_analysis(database):
    _purchases, sales, replay = _load(database)
    table = {}
    for row in sales:
        customer = row['customer']
        if customer not in table:
            table[customer] = {'customer': customer, 'count': 0,
                               'weight': ZERO, 'amount': ZERO}
        item = table[customer]
        item['count'] += 1
        item['weight'] += calc.dec(row['weight_jin'])
        item['amount'] += calc.sale_amount(row['weight_jin'], row['unit_price'])
    rows = []
    for customer in sorted(table):
        item = table[customer]
        item['avg'] = (item['amount'] / item['weight']
                       if item['weight'] != 0 else None)
        rows.append(item)
    return rows


def export_csv(path, header, rows):
    from ..core import csvio
    return csvio.write_csv(path, header, rows)
