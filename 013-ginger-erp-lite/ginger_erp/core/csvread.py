# -*- coding: utf-8 -*-
"""CSV 读取助手：编码探测 + 错误汇总（无 tkinter / 无 sqlite3）。"""

import csv
import io


class CsvImportError(Exception):
    """致命错误（文件为空 / 表头不符 / 编码无法识别 / 没有数据行）。"""


class ImportResult(object):
    def __init__(self, total=0):
        self.total = total      # 数据行总数（不含表头）
        self.ok = 0
        self.failed = 0
        self.skipped = 0
        self.errors = []        # [(excel_row_no, message)]

    def add_error(self, row_no, message):
        self.failed += 1
        self.errors.append((row_no, message))

    def first_errors(self, limit=10):
        return self.errors[:limit]

    def message(self):
        if self.failed == 0:
            return '导入 %d 行' % self.ok
        text = '共 %d 行，成功 0 行，失败 %d 行' % (self.total, self.failed)
        if self.skipped:
            text += '，跳过 %d 行' % self.skipped
        for row_no, message in self.first_errors(10):
            text += '\n第 %d 行：%s' % (row_no, message)
        if len(self.errors) > 10:
            text += '\n……（共 %d 条错误，只显示前 10 条）' % len(self.errors)
        return text


def read_text(path, filename=None):
    """utf-8-sig → utf-8 → gbk；0 字节或纯空白视为空文件。"""
    with open(path, 'rb') as handle:
        raw = handle.read()
    if not raw:
        raise CsvImportError('文件为空')
    text = None
    last_error = None
    for encoding in ('utf-8-sig', 'utf-8', 'gbk'):
        try:
            text = raw.decode(encoding)
            break
        except (UnicodeDecodeError, LookupError) as exc:
            last_error = exc
    if text is None:
        raise CsvImportError('文件编码无法识别（%s）' % last_error)
    if not text.strip():
        raise CsvImportError('文件为空')
    return text


def split_rows(text):
    """返回 csv 行列表（含表头）。"""
    return list(csv.reader(io.StringIO(text, newline='')))


def is_blank_row(cells):
    return all((cell or '').strip() == '' for cell in cells)


def check_header(rows, expected):
    if not rows:
        raise CsvImportError('文件为空')
    header = [(cell or '').strip() for cell in rows[0]]
    if header != list(expected):
        raise CsvImportError(
            '表头应为：%s；实际：%s' % (','.join(expected), ','.join(header)))
    if len(rows) < 2 or all(is_blank_row(cells) for cells in rows[1:]):
        raise CsvImportError('文件里没有数据行')
