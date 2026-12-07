# -*- coding: utf-8 -*-
"""界面探针：真实操作控件（Entry.insert / Button.invoke / Treeview / 读 Label）。"""

import os
import unittest
from unittest import mock
from tkinter import filedialog, messagebox

from ginger_erp.ui.app import App
from tests.helpers import TempEnv, write_text

PURCHASE_HEADER = '日期,供应商,品种,重量(斤),单价(元/斤),运费(元),损耗率(%),备注\n'
SALE_HEADER = '日期,客户,品种,重量(斤),售价(元/斤),备注\n'


def set_entry(entry, value):
    entry.delete(0, 'end')
    entry.insert(0, str(value))


class UiBase(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()
        self.app = App(self.env.db)
        self.app.withdraw()
        self.errors = []
        self.infos = []
        self._patchers = [
            mock.patch.object(messagebox, 'showerror',
                              side_effect=lambda *a, **k: self.errors.append(a)),
            mock.patch.object(messagebox, 'showinfo',
                              side_effect=lambda *a, **k: self.infos.append(a)),
        ]
        for patcher in self._patchers:
            patcher.start()
        self.app.update_idletasks()

    def tearDown(self):
        for patcher in self._patchers:
            patcher.stop()
        try:
            self.app.destroy()
        except Exception:
            pass
        self.env.close()

    def fill_purchase(self, date, supplier, variety, weight, price,
                      freight='0', loss='0', note=''):
        tab = self.app.purchase_tab
        set_entry(tab.entries['buy_date'], date)
        set_entry(tab.entries['supplier'], supplier)
        set_entry(tab.entries['variety'], variety)
        set_entry(tab.entries['weight_jin'], weight)
        set_entry(tab.entries['unit_price'], price)
        set_entry(tab.entries['freight'], freight)
        set_entry(tab.entries['loss_rate'], loss)
        set_entry(tab.entries['note'], note)

    def fill_sale(self, date, customer, variety, weight, price,
                  unit='元/斤', note=''):
        tab = self.app.sale_tab
        set_entry(tab.entries['sell_date'], date)
        set_entry(tab.entries['customer'], customer)
        set_entry(tab.entries['variety'], variety)
        set_entry(tab.entries['weight_jin'], weight)
        set_entry(tab.entries['unit_price'], price)
        tab.vars['price_unit'].set(unit)
        set_entry(tab.entries['note'], note)

    def last_error(self):
        self.assertTrue(self.errors, '期望弹出错误提示，但没有')
        return str(self.errors[-1][1])


class PurchaseUiTest(UiBase):
    def test_b01_b02_save_and_sellable(self):
        self.fill_purchase('2025-11-01', '张三', '小黄姜', '100', '3',
                           freight='240', loss='5')
        self.app.purchase_tab.btn_save.invoke()
        self.assertEqual(self.errors, [])
        self.assertEqual(self.app.purchase_tab.table.count(), 1)
        preview = self.app.purchase_tab.preview_label.cget('text')
        self.assertIn('95.000', preview)
        self.assertIn('540.00', preview)
        print('\nB02 preview=%s' % preview)

    def test_b03_list_order(self):
        for date in ('2025-11-01', '2025-11-03', '2025-11-02'):
            self.fill_purchase(date, '张三', '小黄姜', '10', '3')
            self.app.purchase_tab.btn_save.invoke()
        tab = self.app.purchase_tab
        tab.refresh()
        values = [tab.table.tree.item(item, 'values')
                  for item in tab.table.tree.get_children()]
        self.assertEqual([row[1] for row in values],
                         ['2025-11-03', '2025-11-02', '2025-11-01'])

    def test_b04_b06_filter_three_conditions(self):
        data = [
            ('2025-11-01', '张三', '小黄姜'),
            ('2025-11-15', '张三', '大黄姜'),
            ('2025-12-01', '张三', '小黄姜'),
            ('2025-11-20', '李四', '小黄姜'),
        ]
        for date, supplier, variety in data:
            self.fill_purchase(date, supplier, variety, '10', '3')
            self.app.purchase_tab.btn_save.invoke()
        tab = self.app.purchase_tab
        set_entry(tab.entries['f_from'], '2025-11-01')
        set_entry(tab.entries['f_to'], '2025-11-30')
        tab.btn_query.invoke()
        self.assertEqual(tab.table.count(), 3)
        set_entry(tab.entries['f_supplier'], '张三')
        set_entry(tab.entries['f_variety'], '小黄姜')
        tab.btn_query.invoke()
        self.assertEqual(tab.table.count(), 1)
        row = tab.table.tree.item(tab.table.tree.get_children()[0], 'values')
        self.assertEqual(row[1], '2025-11-01')

    # B05 / C07 的确认框取证见 tests/test_native_dialogs.py（真实 #32770，不替换）


class SaleUiTest(UiBase):
    def test_c01_c02_kilogram(self):
        self.fill_sale('2025-12-02', '李四', '小黄姜', '10', '10', unit='元/公斤')
        self.app.sale_tab.btn_save.invoke()
        self.assertEqual(self.errors, [])
        preview = self.app.sale_tab.preview_label.cget('text')
        self.assertIn('5.00', preview)
        with self.env.db.read() as conn:
            stored = conn.execute('SELECT unit_price FROM sales').fetchone()[0]
        self.assertEqual(stored, '5')
        print('\nC02 preview=%s stored_unit_price=%s' % (preview, stored))

    def test_c03_c04_sale_filter(self):
        for customer, variety, date in (('李四', '小黄姜', '2025-12-01'),
                                        ('王五', '小黄姜', '2025-12-01'),
                                        ('李四', '大黄姜', '2025-12-02')):
            self.fill_sale(date, customer, variety, '10', '5')
            self.app.sale_tab.btn_save.invoke()
        tab = self.app.sale_tab
        set_entry(tab.entries['f_customer'], '李四')
        tab.btn_query.invoke()
        self.assertEqual(tab.table.count(), 2)
        set_entry(tab.entries['f_from'], '2025-12-01')
        set_entry(tab.entries['f_to'], '2025-12-01')
        set_entry(tab.entries['f_variety'], '小黄姜')
        tab.btn_query.invoke()
        self.assertEqual(tab.table.count(), 1)

    # C05 / C06 的确认框取证见 tests/test_native_dialogs.py（真实 #32770，不替换）

    def test_d03_profit_shown_estimated_marks(self):
        self.env.add_purchase('2025-12-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2025-12-02', '李四', '小黄姜', '100', '3')
        tab = self.app.sale_tab
        tab.refresh()
        row = tab.table.tree.item(tab.table.tree.get_children()[0], 'values')
        self.assertIn('100.00', row[8])
        tab.table.tree.selection_set(tab.table.tree.get_children()[0])
        # 负库存销售标记为红色「（成本未知）」
        self.env.add_sale('2025-12-03', '王五', '小黄姜', '10', '5')
        tab.refresh()
        values = [tab.table.tree.item(item, 'values')
                  for item in tab.table.tree.get_children()]
        self.assertTrue(any('成本未知' in str(row[8]) for row in values))

    def _sale_row(self, item):
        return self.app.sale_tab.table.tree.item(item, 'values')

    def test_d06_estimated_row_orange(self):
        self.env.add_purchase('2026-05-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2026-05-02', '李四', '小黄姜', '150', '5')  # 部分超卖
        tab = self.app.sale_tab
        tab.refresh()
        item = tab.table.tree.get_children()[0]
        values = self._sale_row(item)
        tags = tab.table.tree.item(item, 'tags')
        self.assertIn('estimated', tags)
        self.assertEqual(values[8], '450.00（估算）')
        self.assertEqual(values[9], '估算')
        # 实际颜色值：ESTIMATED 橙色
        color = tab.table.tree.tag_configure('estimated')['foreground']
        self.assertEqual(color, '#C87000')
        print('\nD06 标记=t%s 颜色=%s 毛利=%s 标记列=%s'
              % (tags, color, values[8], values[9]))

    def test_d07_unknown_row_red(self):
        self.env.add_sale('2026-05-03', '王五', '小黄姜', '100', '3')  # 无进货
        tab = self.app.sale_tab
        tab.refresh()
        item = tab.table.tree.get_children()[0]
        values = self._sale_row(item)
        tags = tab.table.tree.item(item, 'tags')
        self.assertIn('unknown', tags)
        self.assertEqual(values[8], '300.00（成本未知）')
        self.assertEqual(values[9], '成本未知')
        color = tab.table.tree.tag_configure('unknown')['foreground']
        self.assertEqual(color, '#B00020')
        print('D07 标记=t%s 颜色=%s 毛利=%s 标记列=%s'
              % (tags, color, values[8], values[9]))


class InventoryUiTest(UiBase):
    def test_inventory_rows(self):
        self.env.add_purchase('2025-01-01', '张三', '小黄姜', '100', '2',
                              freight='240', loss_rate='5')
        tab = self.app.inventory_tab
        rows = tab.refresh()
        self.assertEqual(len(rows), 1)
        values = tab.table.tree.item(tab.table.tree.get_children()[0], 'values')
        self.assertEqual(values[0], '小黄姜')
        self.assertEqual(values[1], '95.000')
        self.assertEqual(values[2], '440.00')
        self.assertEqual(values[3], '4.6316')


class ReportUiTest(UiBase):
    def test_e01_monthly_ui(self):
        self.env.add_purchase('2026-03-05', '张三', '小黄姜', '100', '3', freight='30')
        self.env.add_purchase('2026-03-10', '李四', '大黄姜', '200', '4')
        self.env.add_sale('2026-03-20', '王五', '小黄姜', '60', '5')
        self.env.add_sale('2026-03-25', '赵六', '大黄姜', '100', '6')
        tab = self.app.report_tab
        set_entry(tab.entry_month, '2026-03')
        tab.btn_month.invoke()
        rows = {}
        for item in tab.table.tree.get_children():
            values = tab.table.tree.item(item, 'values')
            rows[values[0]] = values[1]
        self.assertEqual(rows['月进货额'], '1130.00')
        self.assertEqual(rows['月销售额'], '900.00')
        self.assertEqual(rows['月毛利'], '302.00')
        self.assertEqual(rows['月毛利率'], '33.6%')
        print('\nE01 UI rows=%s' % rows)

    def test_e02_zero_sales_dash(self):
        self.env.add_purchase('2026-04-05', '张三', '小黄姜', '100', '3')
        tab = self.app.report_tab
        set_entry(tab.entry_month, '2026-04')
        tab.btn_month.invoke()
        rows = {}
        for item in tab.table.tree.get_children():
            values = tab.table.tree.item(item, 'values')
            rows[values[0]] = values[1]
        self.assertEqual(rows['月销售额'], '0.00')
        self.assertEqual(rows['月毛利率'], '—')

    def test_e03_variety_columns(self):
        self.env.add_purchase('2026-03-05', '张三', '小黄姜', '100', '3', freight='30')
        self.env.add_sale('2026-03-20', '王五', '小黄姜', '60', '5')
        tab = self.app.report_tab
        tab.btn_variety.invoke()
        columns = list(tab.table.tree['columns'])
        self.assertEqual(len(columns), 13)
        self.assertIn('purchase_sellable', columns)
        self.assertIn('sale_count', columns)
        values = tab.table.tree.item(tab.table.tree.get_children()[0], 'values')
        self.assertEqual(values[0], '小黄姜')
        self.assertEqual(values[3], '100.000')  # 进货可卖量
        self.assertEqual(values[12], '34.0%')

    def test_e05_estimated_rows_ui(self):
        self.env.add_purchase('2026-06-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2026-06-02', '李四', '小黄姜', '50', '5')
        self.env.add_sale('2026-06-03', '李四', '小黄姜', '80', '5')
        self.env.add_purchase('2026-06-04', '张三', '小黄姜', '30', '10')
        self.env.add_sale('2026-06-05', '李四', '小黄姜', '20', '5')
        tab = self.app.report_tab
        set_entry(tab.entry_month, '2026-06')
        tab.btn_month.invoke()
        rows = {}
        tags = {}
        for item in tab.table.tree.get_children():
            values = tab.table.tree.item(item, 'values')
            rows[values[0]] = values[1]
            tags[values[0]] = tab.table.tree.item(item, 'tags')
        self.assertEqual(rows['已知成本毛利'], '150.00')
        self.assertEqual(rows['含估算毛利'], '490.00（估算，含 2 笔）')
        self.assertIn('estimated', tags['含估算毛利'])
        self.assertIn('含 2 笔', tab.hint_var.get())

    def test_e06_customer_ui(self):
        self.env.add_sale('2026-07-01', '王五', '小黄姜', '60', '5')
        self.env.add_sale('2026-07-02', '王五', '大黄姜', '100', '6')
        tab = self.app.report_tab
        tab.btn_customer.invoke()
        values = tab.table.tree.item(tab.table.tree.get_children()[0], 'values')
        self.assertEqual(values[0], '王五')
        self.assertEqual(values[1], '2')
        self.assertEqual(values[2], '160.000')
        self.assertEqual(values[3], '900.00')
        self.assertEqual(values[4], '5.6250')


class CsvUiTest(UiBase):
    def test_i01_import_via_button(self):
        path = os.path.join(self.env.root, 'ui_import.csv')
        write_text(path, PURCHASE_HEADER +
                   '2025-01-01,张三,小黄姜,10,3,0,0,\n'
                   '2025-01-02,李四,小黄姜,20,3,0,0,\n', 'utf-8-sig')
        tab = self.app.purchase_tab
        with mock.patch.object(filedialog, 'askopenfilename', return_value=path):
            tab.btn_import.invoke()
        self.assertEqual(self.errors, [])
        self.assertEqual(self.env.count_purchases(), 2)
        self.assertIn('导入 2 行', self.app.status_var.get())

    def test_i08_sale_import_via_button(self):
        path = os.path.join(self.env.root, 'ui_sale.csv')
        write_text(path, SALE_HEADER + '2025-01-01,王五,小黄姜,10,5,\n', 'utf-8-sig')
        tab = self.app.sale_tab
        with mock.patch.object(filedialog, 'askopenfilename', return_value=path):
            tab.btn_import.invoke()
        self.assertEqual(self.env.count_sales(), 1)


class ReadOnlyUiTest(UiBase):
    def test_f13_six_writes_rejected(self):
        self.fill_purchase('2025-11-01', '张三', '小黄姜', '10', '3')
        self.app.purchase_tab.btn_save.invoke()
        backup, _ = self.env.db.make_backup()
        path = os.path.join(self.env.root, 'ro.csv')
        write_text(path, PURCHASE_HEADER + '2025-01-02,李四,小黄姜,10,3,0,0,\n')

        self.env.db.enter_read_only('测试：只读保护')
        self.app.update_protection()
        self.assertEqual(self.app.protection_var.get(), '⚠ 只读保护模式')
        self.assertEqual(self.app.protection_label.cget('fg'), '#B00020')

        tab = self.app.purchase_tab
        tab.table.tree.selection_set(tab.table.tree.get_children()[0])

        def op_purchase():
            self.fill_purchase('2025-11-02', '李四', '小黄姜', '10', '3')
            tab.btn_save.invoke()

        def op_sale():
            self.fill_sale('2025-11-03', '王五', '小黄姜', '10', '5')
            self.app.sale_tab.btn_save.invoke()

        def op_delete():
            tab.btn_delete.invoke()

        def op_import():
            with mock.patch.object(filedialog, 'askopenfilename', return_value=path):
                tab.btn_import.invoke()

        def op_backup():
            self.app.tools_tab.btn_backup.invoke()

        def op_restore():
            with mock.patch.object(filedialog, 'askopenfilename', return_value=backup):
                self.app.tools_tab.btn_restore.invoke()

        operations = [
            ('录入进货', op_purchase),
            ('录入销售', op_sale),
            ('删除', op_delete),
            ('CSV 导入', op_import),
            ('手动备份', op_backup),
            ('恢复', op_restore),
        ]
        for name, operation in operations:
            # 每次操作前清空错误记录 → 每种操作独立产生且只产生一条拒绝提示
            self.errors[:] = []
            operation()
            self.assertEqual(len(self.errors), 1,
                             '%s 应恰好弹一次拒绝提示，实际 %d 次'
                             % (name, len(self.errors)))
            self.assertIn('数据库处于异常状态，请人工处理',
                          str(self.errors[0][1]), name)
            print('\nF13 %s → 拒绝提示=%r' % (name, str(self.errors[0][1])))

        # 查看功能仍可用：清空列表后执行一次真实查询（不是只看旧行数）
        tab.table.clear()
        tab.table.refresh()
        self.assertEqual(tab.table.count(), 0)
        set_entry(tab.entries['f_supplier'], '张三')
        tab.btn_query.invoke()
        self.assertEqual(tab.table.count(), 1)
        row = tab.table.tree.item(tab.table.tree.get_children()[0], 'values')
        self.assertEqual(row[1], '2025-11-01')
        self.assertEqual(row[2], '张三')
        print('F13 只读下真实查询：清空列表→按供应商查询→%d 行 %s'
              % (tab.table.count(), row[:4]))

    def test_f14b_restore_degraded_status(self):
        self.env.db.enter_read_only('测试：审计与降级日志均失败')
        self.app.after_restore({'ok': True, 'read_only': True,
                                'degraded_log': None,
                                'message': '恢复成功，但审计日志与降级日志均写入失败，已进入只读保护模式'})
        self.assertIn('只读保护', self.app.protection_var.get())

    def test_f14a_degraded_yellow_status(self):
        self.app.after_restore({'ok': True, 'read_only': False,
                                'degraded_log': 'restore-log.txt',
                                'message': '已恢复但审计日志写入失败，已记录到文件'})
        self.assertIn('已记录到文件', self.app.status_var.get())
        self.assertEqual(self.app.status_label.cget('fg'), '#B36B00')


class RestoreUiTest(UiBase):
    # F05 的确认框取证见 tests/test_native_dialogs.py（真实 #32770，不替换）
    pass


class ReportRefreshAfterRestoreTest(UiBase):
    """R01 / F16：恢复后所有依赖数据库的标签页（含 4 个报表页）都不得残留旧数据。"""

    def _month_rows(self):
        rows = {}
        for item in self.app.report_tab.table.tree.get_children():
            values = self.app.report_tab.table.tree.item(item, 'values')
            rows[values[0]] = values[1]
        return rows

    def _setup_report(self):
        self.env.add_purchase('2026-03-05', '张三', '小黄姜', '100', '3')
        self.env.add_sale('2026-03-20', '王五', '小黄姜', '60', '5')
        backup, error = self.env.db.make_backup()
        self.assertIsNone(error)
        tab = self.app.report_tab
        set_entry(tab.entry_month, '2026-03')
        tab.btn_month.invoke()
        self.assertEqual(self._month_rows()['月销售额'], '300.00')
        # 恢复前又录了两笔 → 报表变脏
        self.env.add_purchase('2026-03-25', '李四', '小黄姜', '100', '4')
        self.env.add_sale('2026-03-26', '赵六', '小黄姜', '50', '8')
        self.app.refresh_all()
        self.assertEqual(self._month_rows()['月销售额'], '700.00')
        return backup

    def test_f16_normal_restore_refreshes_report(self):
        backup = self._setup_report()
        result = self.env.db.restore(backup)
        self.assertTrue(result['ok'], result)
        self.app.after_restore(result)
        rows = self._month_rows()
        self.assertEqual(rows['月销售额'], '300.00')
        self.assertEqual(rows['月进货额'], '300.00')
        tab = self.app.report_tab
        self.assertNotIn('700', str(tab.export_rows))
        self.assertEqual(self.app.purchase_tab.table.count(), 1)
        self.assertEqual(self.env.count_sales(), 1)
        print('\nF16 正常恢复后报表=%s（恢复前脏值 700.00 已消失）' % rows)

    def test_f16_all_four_reports_refresh_after_restore(self):
        """4 个报表入口逐个验证：恢复后展示区的旧数据必须被重载替换。"""
        self.env.add_purchase('2026-03-05', '张三', '小黄姜', '100', '3')
        self.env.add_sale('2026-03-20', '王五', '小黄姜', '60', '5')
        self.env.add_purchase('2026-04-10', '李四', '大黄姜', '50', '4')
        backup, error = self.env.db.make_backup()
        self.assertIsNone(error)
        tab = self.app.report_tab

        def table_rows():
            return [tuple(tab.table.tree.item(item, 'values'))
                    for item in tab.table.tree.get_children()]

        entries = [
            ('月度汇总', lambda: (set_entry(tab.entry_month, '2026-03'),
                                  tab.btn_month.invoke())),
            ('品种分析', tab.btn_variety.invoke),
            ('供应商分析', tab.btn_supplier.invoke),
            ('客户分析', tab.btn_customer.invoke),
        ]
        for name, action in entries:
            with self.subTest(report=name):
                # 每个入口从同一个备份基线开始（互不影响）
                baseline = self.env.db.restore(backup)
                self.assertTrue(baseline['ok'], baseline)
                self.app.after_restore(baseline)
                action()
                original = table_rows()
                self.assertGreaterEqual(len(original), 1)
                # 造脏数据（显示月份 2026-03 内）后报表必须变化
                self.env.add_purchase('2026-03-28', '赵六', '老姜', '30', '5')
                self.env.add_sale('2026-03-29', '孙七', '老姜', '10', '9')
                self.app.refresh_all()
                dirty = table_rows()
                self.assertNotEqual(dirty, original, '%s 脏数据未体现' % name)
                # 恢复 → 展示区必须回到备份时点
                result = self.env.db.restore(backup)
                self.assertTrue(result['ok'], result)
                self.app.after_restore(result)
                self.assertEqual(table_rows(), original,
                                 '%s 恢复后仍残留旧数据' % name)
                print('\nF16 报表入口 %s：脏数据 %d 行 → 恢复后 %d 行（与备份时点一致）'
                      % (name, len(dirty), len(table_rows())))

    def test_f16_first_report_load_failure_forces_reload(self):
        """路径①：首次报表加载失败（故障注入在真实 monthly_summary 内部）→ 强制重载成功。"""
        from ginger_erp.report import service as report_service
        backup = self._setup_report()
        result = self.env.db.restore(backup)
        self.assertTrue(result['ok'], result)
        tab = self.app.report_tab
        real = report_service.monthly_summary
        calls = {'n': 0}
        seen = {}

        def flaky(db, month):
            calls['n'] += 1
            if calls['n'] == 1:
                # 失败瞬间取证：旧报表与导出缓存必须已经被丢弃
                seen['rows'] = tab.table.count()
                seen['header'] = list(tab.export_header)
                seen['export'] = [list(row) for row in tab.export_rows]
                raise RuntimeError('注入：首次报表加载失败')
            return real(db, month)

        with mock.patch.object(report_service, 'monthly_summary', flaky):
            self.app.after_restore(result)

        self.assertEqual(calls['n'], 2, '首次失败后应再真实重载一次')
        self.assertEqual(seen['rows'], 0)
        self.assertEqual(seen['header'], [])
        self.assertEqual(seen['export'], [])
        self.assertFalse(self.env.db.read_only)
        self.assertEqual(self._month_rows()['月销售额'], '300.00')
        self.assertIn(['月销售额', '300.00'], [list(row) for row in tab.export_rows])
        self.assertNotIn('700', str(tab.export_rows))
        self.assertEqual(self.app.purchase_tab.table.count(), 1)
        print('\nF16① 首次报表加载失败→强制重载成功：monthly_summary 调用=%d 次，'
              '失败瞬间行数=%d 导出缓存=%r，重载后报表=%s'
              % (calls['n'], seen['rows'], seen['export'],
                 self._month_rows()['月销售额']))

    def test_f16_both_report_loads_fail_readonly(self):
        """路径②：首次与第二次报表加载均失败 → 只读保护 + 「请重启程序」。"""
        from ginger_erp.report import service as report_service
        backup = self._setup_report()
        result = self.env.db.restore(backup)
        self.assertTrue(result['ok'], result)
        tab = self.app.report_tab
        calls = {'n': 0}
        seen = []

        def always_fail(db, month):
            calls['n'] += 1
            seen.append((tab.table.count(), list(tab.export_header),
                         [list(row) for row in tab.export_rows]))
            raise RuntimeError('注入：报表加载失败 #%d' % calls['n'])

        with mock.patch.object(report_service, 'monthly_summary', always_fail):
            self.app.after_restore(result)

        self.assertEqual(calls['n'], 2, '首次失败后强制重载必须再真实失败一次')
        self.assertTrue(self.env.db.read_only)
        self.assertIn('只读保护', self.app.protection_var.get())
        self.assertIn('请重启程序', str(self.errors[-1][1]))
        # 两次失败瞬间：旧报表数据与导出缓存都不残留
        for rows, header, export in seen:
            self.assertEqual(rows, 0)
            self.assertEqual(header, [])
            self.assertEqual(export, [])
        self.assertEqual(tab.table.count(), 0)
        self.assertEqual(tab.export_header, [])
        self.assertEqual(tab.export_rows, [])
        for other in (self.app.purchase_tab, self.app.sale_tab,
                      self.app.inventory_tab, self.app.tools_tab):
            self.assertEqual(other.table.count(), 0)
        print('\nF16② 两次报表加载均失败→只读保护：调用=%d 次，失败瞬间=%r，'
              '最终报表行数=%d 导出缓存=%r 只读=%s 提示=%r'
              % (calls['n'], seen, tab.table.count(),
                 (tab.export_header, tab.export_rows),
                 self.env.db.read_only, str(self.errors[-1][1])))

    def test_f16_plain_tab_switch_keeps_friendly_hint(self):
        """普通标签页切换（非恢复流程）：报表加载失败只提示，不进入只读保护。"""
        from ginger_erp.report import service as report_service
        backup = self._setup_report()
        result = self.env.db.restore(backup)
        self.assertTrue(result['ok'], result)
        self.app.after_restore(result)
        tab = self.app.report_tab
        self.assertEqual(self._month_rows()['月销售额'], '300.00')
        calls = {'n': 0}

        def fail_on_tab_switch(db, month):
            calls['n'] += 1
            raise RuntimeError('注入：普通切换加载失败')

        with mock.patch.object(report_service, 'monthly_summary',
                               fail_on_tab_switch):
            # 真实切换标签页：Notebook 选中报表页 → on_tab_changed → refresh()
            self.app.notebook.select(tab)
            self.app.update()

        self.assertEqual(calls['n'], 1)
        self.assertIn('报表重新加载失败', tab.hint_var.get())
        self.assertEqual(tab.table.count(), 0)
        self.assertEqual(tab.export_header, [])
        self.assertEqual(tab.export_rows, [])
        self.assertFalse(self.env.db.read_only)
        print('\nF16 普通切换失败：提示=%r 报表行数=%d 导出缓存=%r 只读=%s'
              % (tab.hint_var.get(), tab.table.count(),
                 (tab.export_header, tab.export_rows), self.env.db.read_only))

    def test_f16_refresh_propagates_only_on_request(self):
        """refresh() 的契约：默认吞掉并提示，raise_on_error=True 时清空后抛出。"""
        from ginger_erp.report import service as report_service
        self._setup_report()
        tab = self.app.report_tab
        with mock.patch.object(report_service, 'monthly_summary',
                               side_effect=RuntimeError('注入：直接调用')):
            with self.assertRaises(RuntimeError):
                tab.refresh(raise_on_error=True)
            self.assertEqual(tab.table.count(), 0)
            self.assertEqual(tab.export_header, [])
            self.assertEqual(tab.export_rows, [])
            tab.refresh()  # 默认 False：不抛异常
        self.assertIn('报表重新加载失败', tab.hint_var.get())
        self.assertEqual(tab.table.count(), 0)
        self.assertFalse(self.env.db.read_only)
        print('\nF16 refresh(raise_on_error=True) 抛出；默认 False 提示=%r 不抛'
              % tab.hint_var.get())


class StartupWarningTest(unittest.TestCase):
    """A06：备份目录不可写时，主流程正常且状态栏警告。"""

    def test_a06_status_warning(self):
        env = TempEnv()
        app = None
        try:
            blocker = os.path.join(env.root, 'blocker')
            write_text(blocker, 'not a dir')
            env.db.backup_dir = os.path.join(blocker, 'backups')
            path, error = env.db.maybe_auto_backup()
            self.assertIsNone(path)
            self.assertTrue(error)
            app = App(env.db)
            app.withdraw()
            app.update_idletasks()
            self.assertIn('备份失败', app.status_var.get())
            self.assertEqual(app.status_label.cget('fg'), '#B36B00')
            self.assertEqual(app.purchase_tab.table.count(), 0)
        finally:
            if app is not None:
                app.destroy()
            env.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
