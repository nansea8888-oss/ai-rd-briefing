# -*- coding: utf-8 -*-
"""A01 驱动：真实控件录入 / 重启后读取快照。

用法：
  python tests/restart_driver.py write <db> <backups> <snapshot.json>
  python tests/restart_driver.py read  <db> <backups> <snapshot.json>

两段是**两个独立进程**（A01 要求完整程序重启，而不是只重开数据库连接）。
"""

import json
import os
import sys

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJ not in sys.path:
    sys.path.insert(0, PROJ)

from ginger_erp.core import db as dbmod          # noqa: E402
from ginger_erp.ui.app import App               # noqa: E402


def set_entry(entry, value):
    entry.delete(0, 'end')
    entry.insert(0, str(value))


def snapshot(database):
    with database.read() as conn:
        purchases = [tuple(row) for row in
                     conn.execute('SELECT * FROM purchases ORDER BY id')]
        sales = [tuple(row) for row in
                 conn.execute('SELECT * FROM sales ORDER BY id')]
        meta = [tuple(row) for row in
                conn.execute('SELECT key, value FROM app_meta ORDER BY key')]
    return {'purchases': purchases, 'sales': sales, 'meta': meta}


def write_records(app):
    purchase = app.purchase_tab
    set_entry(purchase.entries['buy_date'], '2026-01-05')
    set_entry(purchase.entries['supplier'], '张三')
    set_entry(purchase.entries['variety'], '小黄姜')
    set_entry(purchase.entries['weight_jin'], '100')
    set_entry(purchase.entries['unit_price'], '3')
    set_entry(purchase.entries['freight'], '240')
    set_entry(purchase.entries['loss_rate'], '5')
    set_entry(purchase.entries['note'], '重启测试')
    purchase.btn_save.invoke()

    sale = app.sale_tab
    set_entry(sale.entries['sell_date'], '2026-01-06')
    set_entry(sale.entries['customer'], '李四')
    set_entry(sale.entries['variety'], '小黄姜')
    set_entry(sale.entries['weight_jin'], '10')
    set_entry(sale.entries['unit_price'], '10')
    sale.vars['price_unit'].set('元/公斤')
    sale.btn_save.invoke()
    app.update()


def main(argv):
    mode, db_path, backup_dir, out_path = argv[1:5]
    database = dbmod.Database(db_path, backup_dir)
    database.open()
    app = App(database)
    app.withdraw()
    app.update_idletasks()
    try:
        if mode == 'write':
            write_records(app)
        elif mode != 'read':
            raise SystemExit('unknown mode: %s' % mode)
        if app.purchase_tab.preview_var.get() == '' and mode == 'read':
            pass
        data = snapshot(database)
        with open(out_path, 'w', encoding='utf-8') as handle:
            json.dump({'pid': os.getpid(), 'mode': mode, 'data': data},
                      handle, ensure_ascii=False, indent=1)
    finally:
        app.on_close()
    print('driver pid=%d mode=%s rows=%d/%d'
          % (os.getpid(), mode, len(data['purchases']), len(data['sales'])))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
