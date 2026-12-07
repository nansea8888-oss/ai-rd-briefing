# -*- coding: utf-8 -*-
"""纯计算层：可卖量、移动加权平均、销售成本、全量重放。

硬约束（SPEC §4 / ACCEPTANCE K01）：
- 不 import sqlite3
- 不 import tkinter
- 不做任何 IO
"""

from decimal import Decimal, getcontext

getcontext().prec = 28

ZERO = Decimal(0)
HUNDRED = Decimal(100)

FLAG_EXACT = 'EXACT'
FLAG_ESTIMATED = 'ESTIMATED'
FLAG_UNKNOWN = 'UNKNOWN'


def dec(value):
    """宽松转换：Decimal 原样返回，其余走 str，绝不经过 float。"""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def sellable_qty(weight, loss_rate):
    """可卖量 = 进货重量 × (1 − 损耗率/100)。"""
    return dec(weight) * (HUNDRED - dec(loss_rate)) / HUNDRED


def purchase_cost(weight, unit_price, freight):
    """进货总成本 = 重量 × 单价 + 运费（含运费）。"""
    return dec(weight) * dec(unit_price) + dec(freight)


def sale_amount(weight, unit_price):
    """销售金额 = 销售重量 × 售价（元/斤）。"""
    return dec(weight) * dec(unit_price)


# --------------------------------------------------------------------------
# SPEC §8.7.3 补货（含负库存填补）
# --------------------------------------------------------------------------
def apply_purchase(qty, cost, in_sellable, in_cost):
    """返回 (new_qty, new_cost, new_avg)。in_sellable 为可卖量。"""
    qty = dec(qty)
    cost = dec(cost)
    in_sellable = dec(in_sellable)
    in_cost = dec(in_cost)

    if qty < 0:
        shortage = -qty
        if in_sellable <= shortage:
            # ① 全部用于填坑（或刚好归零）：填坑成本不留在库存里
            new_qty = qty + in_sellable
            return new_qty, ZERO, None
        # ② 先填坑，超出部分成为新库存，成本按比例分摊
        fill_cost = in_cost * (shortage / in_sellable)
        new_qty = in_sellable - shortage
        new_cost = in_cost - fill_cost
        return new_qty, new_cost, new_cost / new_qty
    if qty == 0:
        new_qty = in_sellable
        new_cost = in_cost
        return new_qty, new_cost, (new_cost / new_qty if new_qty > 0 else None)
    # 正常加仓
    new_qty = qty + in_sellable
    new_cost = cost + in_cost
    return new_qty, new_cost, new_cost / new_qty


# --------------------------------------------------------------------------
# SPEC §8.2.3 销售（A-1 / A-2 / B / C）
# --------------------------------------------------------------------------
def apply_sale(qty, cost, avg, weight):
    """返回 (sales_cost, new_qty, new_cost, new_avg, flag)。"""
    qty = dec(qty)
    cost = dec(cost)
    weight = dec(weight)

    if qty > 0 and qty >= weight:
        if weight == qty:
            # A-1 恰好售罄：直接用剩余总成本，避免 w × avg 的尾差
            return cost, ZERO, ZERO, None, FLAG_EXACT
        # A-2 还有剩余
        sales_cost = weight * avg
        new_qty = qty - weight
        new_cost = cost - sales_cost
        if new_cost < 0:  # 兜底：28 位精度下理论上不会发生
            new_cost = ZERO
        new_avg = (new_cost / new_qty) if new_qty > 0 else None
        return sales_cost, new_qty, new_cost, new_avg, FLAG_EXACT

    if qty > 0:
        # B 部分超卖：全部按销售前均价估算，成本强制归零
        sales_cost = weight * avg
        return sales_cost, qty - weight, ZERO, None, FLAG_ESTIMATED

    # C 完全无库存（qty <= 0）
    return ZERO, qty - weight, ZERO, None, FLAG_UNKNOWN


# --------------------------------------------------------------------------
# 全量重放（SPEC §8.6 排序 / §8.8 删除后重算）
# --------------------------------------------------------------------------
class ReplayResult(object):
    __slots__ = ('sale_cost', 'sale_flag', 'sale_unit', 'inventory')

    def __init__(self):
        self.sale_cost = {}    # sale_id -> Decimal
        self.sale_flag = {}    # sale_id -> EXACT/ESTIMATED/UNKNOWN
        self.sale_unit = {}    # sale_id -> Decimal（该笔使用的单位成本）
        self.inventory = {}    # variety -> {'qty','cost','avg'}

    def get(self, sale_id):
        return {
            'cost': self.sale_cost.get(sale_id),
            'flag': self.sale_flag.get(sale_id),
            'unit': self.sale_unit.get(sale_id),
        }


def sort_events(purchases, sales):
    """排序键：日期升序 → 进货(0) 先于销售(1) → id 升序。"""
    events = []
    for row in purchases:
        events.append((str(row['buy_date']), 0, int(row['id']), True, row))
    for row in sales:
        events.append((str(row['sell_date']), 1, int(row['id']), False, row))
    events.sort(key=lambda item: (item[0], item[1], item[2]))
    return events


def replay(purchases, sales):
    """按 SPEC §8.6 时序重放全部事件，返回 :class:`ReplayResult`。

    ``purchases``/``sales`` 为 sqlite3.Row 或 dict，字段值可以是 TEXT 原文。
    """
    result = ReplayResult()
    state = {}
    for _date, _kind, _eid, is_purchase, row in sort_events(purchases, sales):
        variety = row['variety']
        current = state.get(variety)
        if current is None:
            current = {'qty': ZERO, 'cost': ZERO, 'avg': None}
            state[variety] = current
        qty = current['qty']
        cost = current['cost']
        avg = current['avg']

        if is_purchase:
            in_sellable = sellable_qty(row['weight_jin'], row['loss_rate'])
            in_cost = purchase_cost(row['weight_jin'], row['unit_price'], row['freight'])
            new_qty, new_cost, new_avg = apply_purchase(qty, cost, in_sellable, in_cost)
        else:
            sales_cost, new_qty, new_cost, new_avg, flag = apply_sale(
                qty, cost, avg, row['weight_jin'])
            sale_id = int(row['id'])
            result.sale_cost[sale_id] = sales_cost
            result.sale_flag[sale_id] = flag
            result.sale_unit[sale_id] = avg if avg is not None else ZERO

        current['qty'] = new_qty
        current['cost'] = new_cost
        current['avg'] = new_avg

    result.inventory = state
    return result


def inventory_of(replay_result, variety):
    """取某品种库存三元组；没有记录时返回 (0, 0, None)。"""
    state = replay_result.inventory.get(variety)
    if state is None:
        return ZERO, ZERO, None
    return state['qty'], state['cost'], state['avg']
