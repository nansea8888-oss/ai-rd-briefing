# -*- coding: utf-8 -*-
"""进货 CSV 导入（SPEC §10）。"""

from ..core import csvread
from ..core import db as dbmod
from ..core import model
from . import repo

HEADER = ['日期', '供应商', '品种', '重量(斤)', '单价(元/斤)',
          '运费(元)', '损耗率(%)', '备注']

FIELDS = ['buy_date', 'supplier', 'variety', 'weight_jin', 'unit_price',
          'freight', 'loss_rate', 'note']


class _Rollback(Exception):
    pass


def import_file(database, path):
    """整批一个事务：任一行失败全回滚。返回 ImportResult。"""
    text = csvread.read_text(path)
    rows = csvread.split_rows(text)
    csvread.check_header(rows, HEADER)

    data_rows = rows[1:]
    result = csvread.ImportResult(total=len(data_rows))
    filename = getattr(path, 'name', None) or str(path)

    try:
        with database.transaction() as conn:
            for index, cells in enumerate(data_rows):
                line_no = index + 2  # 表头第 1 行
                if csvread.is_blank_row(cells):
                    result.skipped += 1
                    continue
                if len(cells) < len(HEADER):
                    result.add_error(line_no, '列数不足（应为 %d 列，实际 %d 列）'
                                     % (len(HEADER), len(cells)))
                    continue
                if len(cells) > len(HEADER):
                    result.add_error(line_no, '列数过多（应为 %d 列，实际 %d 列）'
                                     % (len(HEADER), len(cells)))
                    continue
                values = dict(zip(FIELDS, [cell.strip() for cell in cells]))
                try:
                    row = model.validate_purchase(values)
                except model.ValidationError as exc:
                    result.add_error(line_no, str(exc))
                    continue
                repo.insert(conn, row, audit=False)
                result.ok += 1
            if result.failed:
                raise _Rollback()
            dbmod.write_audit(conn, 'import', 'purchases',
                              '%s：成功 %d 行' % (filename, result.ok), result.ok)
    except _Rollback:
        result.ok = 0
        return result

    return result
