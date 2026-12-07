# -*- coding: utf-8 -*-
"""进货数据访问层（唯一出现 purchases SQL 的地方之一）。"""

import json

from ..core import db as dbmod
from ..core import model

COLUMNS = ['id', 'buy_date', 'supplier', 'variety', 'weight_jin',
           'unit_price', 'freight', 'loss_rate', 'note', 'created_at']

SELECT_ALL = ('SELECT id, buy_date, supplier, variety, weight_jin, unit_price, '
              'freight, loss_rate, note, created_at FROM purchases')


def insert(conn, row, audit=True):
    cursor = conn.execute(
        'INSERT INTO purchases (buy_date, supplier, variety, weight_jin, '
        'unit_price, freight, loss_rate, note, created_at) '
        'VALUES (?,?,?,?,?,?,?,?,?)',
        (row['buy_date'], row['supplier'], row['variety'], row['weight_jin'],
         row['unit_price'], row['freight'], row['loss_rate'],
         row.get('note', ''), dbmod.now_str()))
    new_id = cursor.lastrowid
    if audit:
        detail = json.dumps(dict(row, id=new_id), ensure_ascii=False, sort_keys=True)
        dbmod.write_audit(conn, 'insert', 'purchases', detail, 1)
    return new_id


def fetch(conn, record_id):
    return conn.execute(SELECT_ALL + ' WHERE id = ?', (record_id,)).fetchone()


def count(conn):
    row = conn.execute('SELECT COUNT(*) FROM purchases').fetchone()
    return row[0] if row else 0


def list_rows(conn, date_from=None, date_to=None, supplier=None,
              variety=None, limit=None):
    sql = SELECT_ALL
    clauses = []
    params = []
    if date_from:
        clauses.append('buy_date >= ?')
        params.append(date_from)
    if date_to:
        clauses.append('buy_date <= ?')
        params.append(date_to)
    if supplier:
        clauses.append('supplier = ?')
        params.append(supplier)
    if variety:
        clauses.append('variety = ?')
        params.append(variety)
    if clauses:
        sql += ' WHERE ' + ' AND '.join(clauses)
    sql += ' ORDER BY buy_date DESC, id DESC'
    if limit:
        sql += ' LIMIT ?'
        params.append(int(limit))
    return conn.execute(sql, params).fetchall()


def all_rows(conn):
    return conn.execute(SELECT_ALL + ' ORDER BY buy_date ASC, id ASC').fetchall()


def delete(conn, record_id):
    row = fetch(conn, record_id)
    if row is None:
        return False
    detail = json.dumps(dict(row), ensure_ascii=False, sort_keys=True)
    conn.execute('DELETE FROM purchases WHERE id = ?', (record_id,))
    dbmod.write_audit(conn, 'delete', 'purchases', detail, 1)
    return True


# --------------------------------------------------------------------------
# 供界面调用的编排函数（校验 + 事务 + 审计）
# --------------------------------------------------------------------------
def save_purchase(database, values, today=None):
    row = model.validate_purchase(values, today=today)
    with database.transaction() as conn:
        new_id = insert(conn, row)
    result = dict(row)
    result['id'] = new_id
    return result


def delete_purchase(database, record_id):
    with database.transaction() as conn:
        return delete(conn, record_id)


def query(database, date_from=None, date_to=None, supplier=None,
          variety=None, limit=None):
    with database.read() as conn:
        return list_rows(conn, date_from, date_to, supplier, variety, limit)


def load_all(database):
    with database.read() as conn:
        return all_rows(conn)


def export_csv(path, rows):
    """导出逻辑（logic 层唯一允许 open() 写 CSV 的层）。"""
    header = ['ID', '日期', '供应商', '品种', '重量(斤)', '单价(元/斤)',
              '运费(元)', '损耗率(%)', '可卖量(斤)', '备注']
    return write_rows(path, header, rows)


def write_rows(path, header, rows):
    """UTF-8 with BOM，Excel 直接打开不乱码。"""
    from ..core import csvio
    return csvio.write_csv(path, header, rows)
