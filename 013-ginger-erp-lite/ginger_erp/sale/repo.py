# -*- coding: utf-8 -*-
"""销售数据访问层（唯一出现 sales SQL 的地方之一）。"""

import json

from ..core import db as dbmod
from ..core import model

COLUMNS = ['id', 'sell_date', 'customer', 'variety', 'weight_jin',
           'unit_price', 'note', 'created_at']

SELECT_ALL = ('SELECT id, sell_date, customer, variety, weight_jin, unit_price, '
              'note, created_at FROM sales')


def insert(conn, row, audit=True):
    cursor = conn.execute(
        'INSERT INTO sales (sell_date, customer, variety, weight_jin, '
        'unit_price, note, created_at) VALUES (?,?,?,?,?,?,?)',
        (row['sell_date'], row['customer'], row['variety'], row['weight_jin'],
         row['unit_price'], row.get('note', ''), dbmod.now_str()))
    new_id = cursor.lastrowid
    if audit:
        detail = json.dumps(dict(row, id=new_id), ensure_ascii=False, sort_keys=True)
        dbmod.write_audit(conn, 'insert', 'sales', detail, 1)
    return new_id


def fetch(conn, record_id):
    return conn.execute(SELECT_ALL + ' WHERE id = ?', (record_id,)).fetchone()


def count(conn):
    row = conn.execute('SELECT COUNT(*) FROM sales').fetchone()
    return row[0] if row else 0


def list_rows(conn, date_from=None, date_to=None, customer=None,
              variety=None, limit=None):
    sql = SELECT_ALL
    clauses = []
    params = []
    if date_from:
        clauses.append('sell_date >= ?')
        params.append(date_from)
    if date_to:
        clauses.append('sell_date <= ?')
        params.append(date_to)
    if customer:
        clauses.append('customer = ?')
        params.append(customer)
    if variety:
        clauses.append('variety = ?')
        params.append(variety)
    if clauses:
        sql += ' WHERE ' + ' AND '.join(clauses)
    sql += ' ORDER BY sell_date DESC, id DESC'
    if limit:
        sql += ' LIMIT ?'
        params.append(int(limit))
    return conn.execute(sql, params).fetchall()


def all_rows(conn):
    return conn.execute(SELECT_ALL + ' ORDER BY sell_date ASC, id ASC').fetchall()


def delete(conn, record_id):
    row = fetch(conn, record_id)
    if row is None:
        return False
    detail = json.dumps(dict(row), ensure_ascii=False, sort_keys=True)
    conn.execute('DELETE FROM sales WHERE id = ?', (record_id,))
    dbmod.write_audit(conn, 'delete', 'sales', detail, 1)
    return True


# --------------------------------------------------------------------------
# 供界面调用的编排函数
# --------------------------------------------------------------------------
def save_sale(database, values, today=None):
    row = model.validate_sale(values, today=today)
    with database.transaction() as conn:
        new_id = insert(conn, row)
    result = dict(row)
    result['id'] = new_id
    return result


def delete_sale(database, record_id):
    with database.transaction() as conn:
        return delete(conn, record_id)


def query(database, date_from=None, date_to=None, customer=None,
          variety=None, limit=None):
    with database.read() as conn:
        return list_rows(conn, date_from, date_to, customer, variety, limit)


def load_all(database):
    with database.read() as conn:
        return all_rows(conn)


def export_csv(path, rows):
    header = ['ID', '日期', '客户', '品种', '重量(斤)', '单价(元/斤)', '备注']
    from ..core import csvio
    return csvio.write_csv(path, header, rows)
