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
        self.ask_answer = True
        self._patchers = [
            mock.patch.object(messagebox, 'showerror',
                              side_effect=lambda *a, **k: self.errors.append(a)),
            mock.patch.object(messagebox, 'showinfo',
                              side_effect=lambda *a, **k: self.infos.append(a)),
            mock.patch.object(messagebox, 'askyesno',
                              side_effect=lambda *a, **k: self.ask_answer),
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

    def test_b05_delete_cancel_keeps_row(self):
        self.fill_purchase('2025-11-01', '张三', '小黄姜', '10', '3')
        self.app.purchase_tab.btn_save.invoke()
        tab = self.app.purchase_tab
        tab.table.tree.selection_set(tab.table.tree.get_children()[0])
        self.ask_answer = False
        tab.btn_delete.invoke()
        self.assertEqual(tab.table.count(), 1)
        self.assertEqual(self.env.count_purchases(), 1)

    def test_c07_delete_confirm_removes_row(self):
        self.fill_purchase('2025-11-01', '张三', '小黄姜', '10', '3')
        self.app.purchase_tab.btn_save.invoke()
        tab = self.app.purchase_tab
        tab.table.tree.selection_set(tab.table.tree.get_children()[0])
        self.ask_answer = True
        tab.btn_delete.invoke()
        self.assertEqual(tab.table.count(), 0)
        self.assertEqual(self.env.count_purchases(), 0)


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

    def test_c05_c06_delete_sale(self):
        self.fill_sale('2025-12-02', '李四', '小黄姜', '10', '5')
        self.app.sale_tab.btn_save.invoke()
        tab = self.app.sale_tab
        tab.table.tree.selection_set(tab.table.tree.get_children()[0])
        self.ask_answer = False
        tab.btn_delete.invoke()
        self.assertEqual(self.env.count_sales(), 1)
        self.ask_answer = True
        tab.btn_delete.invoke()
        self.assertEqual(self.env.count_sales(), 0)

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

        self.errors[:] = []
        self.fill_purchase('2025-11-02', '李四', '小黄姜', '10', '3')
        self.app.purchase_tab.btn_save.invoke()
        self.assertIn('数据库处于异常状态，请人工处理', self.last_error())

        self.fill_sale('2025-11-03', '王五', '小黄姜', '10', '5')
        self.app.sale_tab.btn_save.invoke()
        self.assertIn('数据库处于异常状态，请人工处理', self.last_error())

        tab = self.app.purchase_tab
        tab.table.tree.selection_set(tab.table.tree.get_children()[0])
        tab.btn_delete.invoke()
        self.assertIn('数据库处于异常状态，请人工处理', self.last_error())

        with mock.patch.object(filedialog, 'askopenfilename', return_value=path):
            self.app.purchase_tab.btn_import.invoke()
        self.assertIn('数据库处于异常状态，请人工处理', self.last_error())

        self.app.tools_tab.btn_backup.invoke()
        self.assertIn('数据库处于异常状态，请人工处理', self.last_error())

        with mock.patch.object(filedialog, 'askopenfilename', return_value=backup):
            self.app.tools_tab.btn_restore.invoke()
        self.assertIn('数据库处于异常状态，请人工处理', self.last_error())

        # 查看功能仍可用
        self.assertEqual(self.app.purchase_tab.table.count(), 1)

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

    def test_f16_refresh_failure_forces_readonly(self):
        with mock.patch.object(self.app, 'refresh_all',
                               side_effect=RuntimeError('注入：刷新失败')), \
                mock.patch.object(self.app, '_force_reload',
                                  side_effect=RuntimeError('注入：重载失败')):
            self.app.after_restore({'ok': True, 'message': '恢复成功'})
        self.assertTrue(self.env.db.read_only)
        self.assertIn('只读保护', self.app.protection_var.get())
        self.assertIn('请重启程序', str(self.errors[-1][1]))


class RestoreUiTest(UiBase):
    def test_f05_restore_via_tools_tab(self):
        self.fill_purchase('2025-01-01', '张三', '小黄姜', '100', '2')
        self.app.purchase_tab.btn_save.invoke()
        backup, error = self.env.db.make_backup()
        self.assertIsNone(error)
        self.fill_purchase('2025-01-02', '李四', '小黄姜', '50', '3')
        self.app.purchase_tab.btn_save.invoke()
        self.assertEqual(self.env.count_purchases(), 2)

        with mock.patch.object(filedialog, 'askopenfilename', return_value=backup):
            self.app.tools_tab.btn_restore.invoke()
        self.assertEqual(self.env.count_purchases(), 1)
        self.assertEqual(self.app.purchase_tab.table.count(), 1)
        self.assertTrue(self.infos)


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
