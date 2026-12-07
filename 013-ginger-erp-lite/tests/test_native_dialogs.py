# -*- coding: utf-8 -*-
"""R04：原生确认框真实取证（B05 / C05 / C06 / C07 / F05）。

ACCEPTANCE §13：**原生确认框不替换**。
本模块不 mock `messagebox.askyesno`；每个用例都：
  真实点按钮 → 真弹 #32770 → PrintWindow 截图 → EnumChildWindows 找按钮
  → SendMessageW(BM_CLICK) → 断言业务结果

截图输出：_过程/evidence/013-developer/fix2/R04-*.png
运行：python -m unittest tests.test_native_dialogs -v
"""

import os
import unittest
from tkinter import filedialog, messagebox
from unittest import mock

from ginger_erp.ui.app import App
from tests.helpers import TempEnv
from tests.native_dialog import run_confirm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVIDENCE = os.path.join(ROOT, '_过程', 'evidence', '013-developer', 'fix2')


def set_entry(entry, value):
    entry.delete(0, 'end')
    entry.insert(0, str(value))


class NativeConfirmBase(unittest.TestCase):
    """真窗口、真对话框；只替换 showinfo/showerror（非确认框）。"""

    def setUp(self):
        self.env = TempEnv()
        self.app = App(self.env.db)
        self.app.geometry('+40+40')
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
        self.app.update()

    def tearDown(self):
        for patcher in self._patchers:
            patcher.stop()
        try:
            self.app.destroy()
        except Exception:
            pass
        self.env.close()

    # -- 表单 -------------------------------------------------------------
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

    def fill_sale(self, date, customer, variety, weight, price, note=''):
        tab = self.app.sale_tab
        set_entry(tab.entries['sell_date'], date)
        set_entry(tab.entries['customer'], customer)
        set_entry(tab.entries['variety'], variety)
        set_entry(tab.entries['weight_jin'], weight)
        set_entry(tab.entries['unit_price'], price)
        set_entry(tab.entries['note'], note)

    # -- 取证 -------------------------------------------------------------
    def confirm(self, action, answer, png_name, expect_title='确认删除'):
        path = os.path.join(EVIDENCE, png_name + '.png')
        result = run_confirm(action, answer, screenshot_path=path)
        self.assertNotIn('error', result, result)
        self.assertEqual(result.get('class'), '#32770', result)
        self.assertTrue(result.get('clicked'), result)
        self.assertTrue(result.get('screenshot'), result)
        self.assertGreater(os.path.getsize(result['screenshot']), 5000)
        self.assertIn(expect_title, result.get('title', ''))
        texts = [text for _cls, text in result.get('children', [])]
        print('\n[%s] hwnd=%s class=%s title=%r'
              % (png_name, result.get('hwnd'), result.get('class'),
                 result.get('title')))
        print('[%s] 对话框文字=%s' % (png_name, texts))
        print('[%s] 点击按钮=%r 用时=%.2fs 动作耗时=%ss'
              % (png_name, result.get('button_text'), result.get('elapsed', 0),
                 result.get('action_seconds')))
        print('[%s] 截图=%s（%d 字节）'
              % (png_name, result['screenshot'],
                 os.path.getsize(result['screenshot'])))
        return result, texts


class PurchaseNativeDialogTest(NativeConfirmBase):
    def test_b05_delete_cancel_keeps_row(self):
        self.fill_purchase('2025-11-01', '张三', '小黄姜', '10', '3')
        self.app.purchase_tab.btn_save.invoke()
        tab = self.app.purchase_tab
        children = tab.table.tree.get_children()
        tab.table.tree.selection_set(children[0])
        self.app.update()

        _result, texts = self.confirm(
            tab.btn_delete.invoke, 'no', 'R04-B05-进货删除-点取消')
        self.assertTrue(any('ID=' in text for text in texts), texts)
        self.assertEqual(tab.table.count(), 1)
        self.assertEqual(self.env.count_purchases(), 1)
        self.assertEqual(self.errors, [])
        print('[B05] 取消后 表格行数=1 数据库行数=1 → 记录未被删除')

    def test_c07_delete_confirm_removes_row(self):
        self.fill_purchase('2025-11-01', '张三', '小黄姜', '10', '3')
        self.app.purchase_tab.btn_save.invoke()
        tab = self.app.purchase_tab
        tab.table.tree.selection_set(tab.table.tree.get_children()[0])
        self.app.update()

        self.confirm(tab.btn_delete.invoke, 'yes', 'R04-C07-进货删除-点确定')
        self.assertEqual(tab.table.count(), 0)
        self.assertEqual(self.env.count_purchases(), 0)
        print('[C07] 确定后 表格行数=0 数据库行数=0 → 记录已删除')


class SaleNativeDialogTest(NativeConfirmBase):
    def _one_sale(self):
        self.fill_sale('2025-12-02', '李四', '小黄姜', '10', '5')
        self.app.sale_tab.btn_save.invoke()
        tab = self.app.sale_tab
        tab.table.tree.selection_set(tab.table.tree.get_children()[0])
        self.app.update()
        return tab

    def test_c05_delete_confirm_removes_row(self):
        tab = self._one_sale()
        self.confirm(tab.btn_delete.invoke, 'yes', 'R04-C05-销售删除-点确定')
        self.assertEqual(tab.table.count(), 0)
        self.assertEqual(self.env.count_sales(), 0)
        print('[C05] 确定后 销售表行数=0 → 记录已删除')

    def test_c06_delete_cancel_keeps_row(self):
        tab = self._one_sale()
        _result, texts = self.confirm(
            tab.btn_delete.invoke, 'no', 'R04-C06-销售删除-点取消')
        self.assertTrue(any('ID=' in text for text in texts), texts)
        self.assertEqual(tab.table.count(), 1)
        self.assertEqual(self.env.count_sales(), 1)
        print('[C06] 取消后 销售表行数=1 → 记录未被删除')


class RestoreNativeDialogTest(NativeConfirmBase):
    def test_f05_restore_confirm(self):
        self.fill_purchase('2025-01-01', '张三', '小黄姜', '100', '2')
        self.app.purchase_tab.btn_save.invoke()
        backup, error = self.env.db.make_backup()
        self.assertIsNone(error)
        self.assertIsNotNone(backup)
        self.fill_purchase('2025-01-02', '李四', '小黄姜', '50', '3')
        self.app.purchase_tab.btn_save.invoke()
        self.assertEqual(self.env.count_purchases(), 2)
        self.app.purchase_tab.refresh()
        self.app.update()

        with mock.patch.object(filedialog, 'askopenfilename', return_value=backup):
            result, texts = self.confirm(
                self.app.tools_tab.btn_restore.invoke, 'yes',
                'R04-F05-恢复-点确定', expect_title='确认恢复')
        self.assertTrue(any('来源' in text for text in texts), texts)
        self.assertEqual(self.env.count_purchases(), 1)
        self.assertEqual(self.app.purchase_tab.table.count(), 1)
        self.assertTrue(self.infos, '恢复成功应有提示')
        self.assertIn('恢复成功', str(self.infos[-1]))
        pre = [name for name in os.listdir(self.env.backup_dir)
               if name.startswith('ledger_preRestore_')]
        self.assertEqual(len(pre), 1)
        print('[F05] 确定后 数据回到备份时点：数据库行数=1 表格行数=1 preRestore=%s'
              % pre)


if __name__ == '__main__':
    unittest.main(verbosity=2)
