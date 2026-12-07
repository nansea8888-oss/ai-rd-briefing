# -*- coding: utf-8 -*-
"""CSV 导出助手（logic 层唯一允许 open() 写 CSV 的模块）。"""

import csv


def write_csv(path, header, rows):
    """UTF-8 with BOM；返回写入的数据行数。"""
    with open(path, 'w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)
    return len(rows)
