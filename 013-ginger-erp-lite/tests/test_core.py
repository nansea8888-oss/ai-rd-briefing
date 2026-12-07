# -*- coding: utf-8 -*-
"""D 组（库存与成本）+ E 组（报表）核心断言。"""

import unittest
from decimal import Decimal

from ginger_erp.core import calc, model
from ginger_erp.inventory import service as inventory_service
from ginger_erp.report import service as report_service
from tests.helpers import TempEnv


def D(text):
    return Decimal(text)


class CoreAlgorithmTest(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()

    def tearDown(self):
        self.env.close()

    # -- 基础 -------------------------------------------------------------
    def test_d01_basic(self):
        self.env.add_purchase('2025-01-01', '张三', '小黄姜', '100', '2')
        rows = inventory_service.build_rows(self.env.db)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row['qty'], D('100'))
        self.assertEqual(model.fmt_money(row['cost']), '200.00')
        self.assertEqual(model.fmt_unit_cost(row['avg']), '2.0000')

    def test_d02_loss_and_freight(self):
        self.env.add_purchase('2025-01-01', '张三', '小黄姜', '100', '2',
                              freight='240', loss_rate='5')
        row = inventory_service.build_rows(self.env.db)[0]
        self.assertEqual(row['qty'], D('95'))
        self.assertEqual(model.fmt_money(row['cost']), '440.00')
        self.assertEqual(model.fmt_unit_cost(row['avg']), '4.6316')

    # -- 移动加权 ---------------------------------------------------------
    def test_d03_d04_moving_average(self):
        self.env.add_purchase('2025-12-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2025-12-02', '李四', '小黄姜', '100', '3')
        self.env.add_purchase('2025-12-03', '王五', '小黄姜', '100', '4')
        replay = self.env.replay()
        sale_id = int(self.env.sales()[0]['id'])
        cost = replay.sale_cost[sale_id]
        profit = calc.sale_amount('100', '3') - cost
        self.assertEqual(model.fmt_money(cost), '200.00')     # D04
        self.assertEqual(model.fmt_money(profit), '100.00')   # D03
        self.assertEqual(replay.sale_flag[sale_id], calc.FLAG_EXACT)

    def test_d05_exact_sellout_no_remainder(self):
        self.env.add_purchase('2025-12-01', '张三', '小黄姜', '3', '3', freight='1')
        self.env.add_sale('2025-12-02', '李四', '小黄姜', '3', '5')
        replay = self.env.replay()
        sale_id = int(self.env.sales()[0]['id'])
        self.assertEqual(replay.sale_cost[sale_id], D('10'))
        self.assertEqual(replay.sale_flag[sale_id], calc.FLAG_EXACT)
        state = replay.inventory['小黄姜']
        self.assertEqual(state['qty'], D('0'))
        self.assertEqual(state['cost'], D('0'))
        self.assertIsNone(state['avg'])
        print('\nD05 sales_cost=%s qty=%s cost=%s avg=%r flag=%s'
              % (replay.sale_cost[sale_id], state['qty'], state['cost'],
                 state['avg'], replay.sale_flag[sale_id]))

    # -- 超卖 -------------------------------------------------------------
    def test_d06_partial_oversell(self):
        self.env.add_purchase('2025-02-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2025-02-02', '李四', '小黄姜', '150', '5')
        replay = self.env.replay()
        sale_id = int(self.env.sales()[0]['id'])
        self.assertEqual(replay.sale_flag[sale_id], calc.FLAG_ESTIMATED)
        state = replay.inventory['小黄姜']
        self.assertEqual(state['qty'], D('-50'))
        self.assertEqual(state['cost'], D('0'))
        self.assertEqual(model.fmt_money(replay.sale_cost[sale_id]), '300.00')

    def test_d07_no_stock_sale_unknown(self):
        self.env.add_sale('2025-03-01', '李四', '小黄姜', '100', '3')
        replay = self.env.replay()
        sale_id = int(self.env.sales()[0]['id'])
        profit = calc.sale_amount('100', '3') - replay.sale_cost[sale_id]
        self.assertEqual(model.fmt_money(replay.sale_cost[sale_id]), '0.00')
        self.assertEqual(model.fmt_money(profit), '300.00')
        self.assertEqual(replay.sale_flag[sale_id], calc.FLAG_UNKNOWN)

    def test_d08_restock_exact_shortage(self):
        self.env.add_sale('2025-04-01', '李四', '小黄姜', '100', '3')
        self.env.add_purchase('2025-04-02', '张三', '小黄姜', '100', '2')
        replay = self.env.replay()
        state = replay.inventory['小黄姜']
        self.assertEqual(state['qty'], D('0'))
        self.assertEqual(state['cost'], D('0'))
        self.assertIsNone(state['avg'])

    def test_d09_restock_partial_shortage(self):
        self.env.add_sale('2025-04-01', '李四', '小黄姜', '100', '3')
        self.env.add_purchase('2025-04-02', '张三', '小黄姜', '150', '2')
        replay = self.env.replay()
        state = replay.inventory['小黄姜']
        self.assertEqual(state['qty'], D('50'))
        self.assertEqual(state['cost'], D('100'))
        self.assertEqual(model.fmt_unit_cost(state['avg']), '2.0000')

    # -- 删除重算 / 次序 / 隔离 -------------------------------------------
    def test_d10_delete_purchase_replay(self):
        purchase = self.env.add_purchase('2025-11-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2025-11-02', '李四', '小黄姜', '50', '3')
        replay = self.env.replay()
        sale_id = int(self.env.sales()[0]['id'])
        self.assertEqual(model.fmt_money(replay.sale_cost[sale_id]), '100.00')

        from ginger_erp.purchase import repo as purchase_repo
        purchase_repo.delete_purchase(self.env.db, purchase['id'])

        replay2 = self.env.replay()
        cost = replay2.sale_cost[sale_id]
        profit = calc.sale_amount('50', '3') - cost
        self.assertEqual(cost, D('0'))
        self.assertEqual(model.fmt_money(profit), '150.00')
        self.assertEqual(replay2.sale_flag[sale_id], calc.FLAG_UNKNOWN)

    def test_d11_multi_purchase_average(self):
        self.env.add_purchase('2025-05-01', '张三', '小黄姜', '100', '2')
        self.env.add_purchase('2025-05-01', '李四', '小黄姜', '100', '4')
        row = inventory_service.build_rows(self.env.db)[0]
        self.assertEqual(row['qty'], D('200'))
        self.assertEqual(row['cost'], D('600'))
        self.assertEqual(model.fmt_unit_cost(row['avg']), '3.0000')

    def test_d12_partial_sale_then_purchase(self):
        self.env.add_purchase('2025-06-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2025-06-02', '李四', '小黄姜', '30', '5')
        self.env.add_purchase('2025-06-03', '王五', '小黄姜', '100', '4')
        row = inventory_service.build_rows(self.env.db)[0]
        self.assertEqual(row['qty'], D('170'))
        self.assertEqual(row['cost'], D('540'))
        self.assertEqual(model.fmt_unit_cost(row['avg']), '3.1765')

    def test_d13_same_day_purchase_first(self):
        # 先录销售，再录当天进货；重放时必须进货先入账
        self.env.add_sale('2025-07-01', '李四', '小黄姜', '100', '5')
        self.env.add_purchase('2025-07-01', '张三', '小黄姜', '100', '2')
        replay = self.env.replay()
        sale_id = int(self.env.sales()[0]['id'])
        self.assertEqual(model.fmt_money(replay.sale_cost[sale_id]), '200.00')
        self.assertEqual(replay.sale_flag[sale_id], calc.FLAG_EXACT)

    def test_d14_restock_less_than_shortage(self):
        self.env.add_sale('2025-08-01', '李四', '小黄姜', '100', '3')
        self.env.add_purchase('2025-08-02', '张三', '小黄姜', '60', '2')
        state = self.env.replay().inventory['小黄姜']
        self.assertEqual(state['qty'], D('-40'))
        self.assertEqual(state['cost'], D('0'))
        self.assertIsNone(state['avg'])

    def test_d15_variety_isolation(self):
        self.env.add_purchase('2025-09-01', '张三', '小黄姜', '100', '2')
        self.env.add_purchase('2025-09-01', '张三', '大黄姜', '100', '4')
        rows = {row['variety']: row for row in
                inventory_service.build_rows(self.env.db)}
        self.assertEqual(model.fmt_unit_cost(rows['小黄姜']['avg']), '2.0000')
        self.assertEqual(model.fmt_unit_cost(rows['大黄姜']['avg']), '4.0000')

    def test_d16_profit_not_retroactive(self):
        self.env.add_purchase('2025-12-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2025-12-02', '李四', '小黄姜', '100', '3')
        sale_id = int(self.env.sales()[0]['id'])
        before = self.env.replay().sale_cost[sale_id]
        self.env.add_purchase('2025-12-03', '王五', '小黄姜', '100', '4')
        after = self.env.replay().sale_cost[sale_id]
        self.assertEqual(before, after)
        self.assertEqual(model.fmt_money(calc.sale_amount('100', '3') - after), '100.00')


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.env = TempEnv()

    def tearDown(self):
        self.env.close()

    def _e01_data(self):
        self.env.add_purchase('2026-03-05', '张三', '小黄姜', '100', '3', freight='30')
        self.env.add_purchase('2026-03-10', '李四', '大黄姜', '200', '4')
        self.env.add_sale('2026-03-20', '王五', '小黄姜', '60', '5')
        self.env.add_sale('2026-03-25', '赵六', '大黄姜', '100', '6')

    def test_e01_monthly_summary(self):
        self._e01_data()
        data = report_service.monthly_summary(self.env.db, '2026-03')
        self.assertEqual(model.fmt_money(data['purchase_amount']), '1130.00')
        self.assertEqual(model.fmt_money(data['sales_amount']), '900.00')
        self.assertEqual(model.fmt_money(data['profit_all']), '302.00')
        self.assertEqual(model.fmt_pct(data['rate']), '33.6')
        print('\nE01 月进货额=%s 月销售额=%s 月毛利=%s 月毛利率=%s%%'
              % (model.fmt_money(data['purchase_amount']),
                 model.fmt_money(data['sales_amount']),
                 model.fmt_money(data['profit_all']),
                 model.fmt_pct(data['rate'])))

    def test_e02_zero_sales_rate_dash(self):
        self.env.add_purchase('2026-04-05', '张三', '小黄姜', '100', '3')
        data = report_service.monthly_summary(self.env.db, '2026-04')
        self.assertEqual(data['sales_amount'], D('0'))
        self.assertIsNone(data['rate'])

    def test_e03_variety_analysis_fields(self):
        self._e01_data()
        rows = report_service.variety_analysis(self.env.db)
        row = [item for item in rows if item['variety'] == '小黄姜'][0]
        expected = ['purchase_count', 'purchase_weight', 'purchase_sellable',
                    'purchase_amount', 'qty', 'cost', 'avg', 'sale_count',
                    'sale_weight', 'sale_amount', 'profit', 'rate']
        for key in expected:
            self.assertIn(key, row)
        self.assertEqual(row['purchase_count'], 1)
        self.assertEqual(row['purchase_weight'], D('100'))
        self.assertEqual(row['purchase_sellable'], D('100'))
        self.assertEqual(model.fmt_money(row['purchase_amount']), '330.00')
        self.assertEqual(row['qty'], D('40'))
        self.assertEqual(model.fmt_money(row['cost']), '132.00')
        self.assertEqual(model.fmt_unit_cost(row['avg']), '3.3000')
        self.assertEqual(row['sale_count'], 1)
        self.assertEqual(model.fmt_money(row['profit']), '102.00')
        self.assertEqual(model.fmt_pct(row['rate']), '34.0')

    def test_e04_supplier_analysis(self):
        self.env.add_purchase('2026-05-01', '张三', '小黄姜', '100', '3', freight='30')
        self.env.add_purchase('2026-05-02', '张三', '小黄姜', '200', '3.5')
        self.env.add_purchase('2026-05-03', '张三', '小黄姜', '50', '4', freight='20')
        rows = report_service.supplier_analysis(self.env.db)
        self.assertEqual(len(rows), 1)
        item = rows[0]
        self.assertEqual(model.fmt_money(item['amount']), '1250.00')
        self.assertEqual(item['weight'], D('350'))
        self.assertEqual(model.fmt_unit_cost(item['avg']), '3.5714')

    def test_e05_estimated_profit_mixed(self):
        self.env.add_purchase('2026-06-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2026-06-02', '李四', '小黄姜', '50', '5')
        self.env.add_sale('2026-06-03', '李四', '小黄姜', '80', '5')
        self.env.add_purchase('2026-06-04', '张三', '小黄姜', '30', '10')
        self.env.add_sale('2026-06-05', '李四', '小黄姜', '20', '5')
        data = report_service.monthly_summary(self.env.db, '2026-06')
        self.assertEqual(model.fmt_money(data['profit_exact']), '150.00')
        self.assertEqual(model.fmt_money(data['profit_all']), '490.00')
        self.assertEqual(data['estimated_count'], 2)
        print('\nE05 已知成本毛利=%s 含估算毛利=%s 估算笔数=%d'
              % (model.fmt_money(data['profit_exact']),
                 model.fmt_money(data['profit_all']), data['estimated_count']))

    def test_e05b_only_estimated(self):
        self.env.add_purchase('2026-09-01', '张三', '小黄姜', '100', '2')
        self.env.add_sale('2026-09-02', '李四', '小黄姜', '120', '5')
        data = report_service.monthly_summary(self.env.db, '2026-09')
        self.assertEqual(model.fmt_money(data['profit_exact']), '0.00')
        self.assertEqual(model.fmt_money(data['profit_all']), '360.00')
        self.assertEqual(data['estimated_count'], 1)

    def test_e06_customer_analysis(self):
        self.env.add_sale('2026-07-01', '王五', '小黄姜', '60', '5')
        self.env.add_sale('2026-07-02', '王五', '大黄姜', '100', '6')
        rows = report_service.customer_analysis(self.env.db)
        item = [row for row in rows if row['customer'] == '王五'][0]
        self.assertEqual(item['count'], 2)
        self.assertEqual(item['weight'], D('160'))
        self.assertEqual(model.fmt_money(item['amount']), '900.00')
        self.assertEqual(model.fmt_unit_cost(item['avg']), '5.6250')

    def test_e07_purchase_sellable_field(self):
        self.env.add_purchase('2026-08-01', '张三', '小黄姜', '100', '3', loss_rate='5')
        row = report_service.variety_analysis(self.env.db)[0]
        self.assertEqual(row['purchase_sellable'], D('95'))


class ModelTest(unittest.TestCase):
    def test_kilogram_conversion_precision(self):
        row = model.validate_sale({
            'sell_date': '2025-01-01', 'customer': '李四', 'variety': '小黄姜',
            'weight_jin': '10', 'unit_price': '3.1235', 'price_unit': model.UNIT_KG,
            'note': ''}, today=None)
        self.assertEqual(row['unit_price'], '1.56175')

    def test_sellable_rounding(self):
        self.assertEqual(model.as_text(calc.sellable_qty('100', '5')), '95')


if __name__ == '__main__':
    unittest.main(verbosity=2)
