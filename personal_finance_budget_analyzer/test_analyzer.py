import unittest
import pandas as pd
import numpy as np
from datetime import datetime

from src.analyzer import BudgetAnalyzer, CategoryBudgetAnalysis, AnomalyExpense


class TestBudgetAnalyzer(unittest.TestCase):
    
    def setUp(self):
        pass
    
    def create_test_expenses(self):
        data = {
            '日期': pd.to_datetime([
                '2026-01-05', '2026-01-10', '2026-01-15',
                '2026-01-20',
                '2026-02-03', '2026-02-08',
            ]),
            '分类': ['餐饮', '餐饮', '餐饮', '购物',
                     '餐饮', '娱乐'],
            '商户': ['星巴克', '肯德基', '海底捞', '京东',
                     '必胜客', '电影院'],
            '金额': [35.0, 40.0, 200.0, 500.0,
                     100.0, 80.0],
            '支付方式': ['微信', '支付宝', '信用卡', '信用卡',
                       '微信', '支付宝'],
            '备注': ['咖啡', '午餐', '聚餐', '耳机',
                     '约会', '电影'],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        return df
    
    def get_test_budget(self):
        return {
            'categories': {
                '餐饮': 300.0,
                '购物': 600.0,
                '娱乐': 100.0,
                '交通': 200.0,
            }
        }

    # =========================================================================
    # 测试1：月度分类支出汇总
    # 统计口径：按【月份 + 分类】分组，计算该组的【金额总和】、【交易笔数】、【平均单笔金额】
    # =========================================================================
    def test_monthly_summary_calculation(self):
        df = self.create_test_expenses()
        budget = self.get_test_budget()
        analyzer = BudgetAnalyzer(df, budget)
        
        summary = analyzer.get_monthly_summary()
        
        jan_food = summary[(summary['月份'] == '2026-01') & (summary['分类'] == '餐饮')]
        self.assertEqual(len(jan_food), 1)
        self.assertEqual(jan_food['总支出'].iloc[0], 35.0 + 40.0 + 200.0)
        self.assertEqual(jan_food['交易笔数'].iloc[0], 3)
        expected_avg = (35.0 + 40.0 + 200.0) / 3
        self.assertAlmostEqual(jan_food['平均单笔金额'].iloc[0], expected_avg, places=2)
        
        jan_shop = summary[(summary['月份'] == '2026-01') & (summary['分类'] == '购物')]
        self.assertEqual(jan_shop['总支出'].iloc[0], 500.0)
        self.assertEqual(jan_shop['交易笔数'].iloc[0], 1)
        self.assertEqual(jan_shop['平均单笔金额'].iloc[0], 500.0)
        
        feb_ent = summary[(summary['月份'] == '2026-02') & (summary['分类'] == '娱乐')]
        self.assertEqual(feb_ent['总支出'].iloc[0], 80.0)

    # =========================================================================
    # 测试2：预算使用率计算
    # 统计口径：预算使用率 = (实际支出 / 预算金额) * 100，保留2位小数
    # 边界条件：
    # - 预算金额为0时，使用率为0
    # - 结果四舍五入到2位小数
    # =========================================================================
    def test_budget_usage_rate(self):
        df = self.create_test_expenses()
        budget = self.get_test_budget()
        analyzer = BudgetAnalyzer(df, budget)
        
        analysis = analyzer.get_monthly_category_analysis()
        
        jan_analysis = analysis['2026-01']
        
        food_analysis = next((a for a in jan_analysis if a.category == '餐饮'), None)
        self.assertIsNotNone(food_analysis)
        self.assertEqual(food_analysis.actual_spent, 275.0)
        self.assertEqual(food_analysis.budget_limit, 300.0)
        expected_rate = (275.0 / 300.0) * 100
        self.assertAlmostEqual(food_analysis.budget_usage_rate, round(expected_rate, 2), places=2)
        
        shop_analysis = next((a for a in jan_analysis if a.category == '购物'), None)
        self.assertEqual(shop_analysis.actual_spent, 500.0)
        self.assertEqual(shop_analysis.budget_limit, 600.0)
        expected_rate_shop = (500.0 / 600.0) * 100
        self.assertAlmostEqual(shop_analysis.budget_usage_rate, round(expected_rate_shop, 2), places=2)

    def test_budget_usage_rate_zero_budget(self):
        df = self.create_test_expenses()
        budget = {'categories': {'餐饮': 0.0}}
        analyzer = BudgetAnalyzer(df, budget)
        
        analysis = analyzer.get_monthly_category_analysis()
        jan_analysis = analysis['2026-01']
        food_analysis = next((a for a in jan_analysis if a.category == '餐饮'), None)
        
        self.assertEqual(food_analysis.budget_usage_rate, 0.0)

    # =========================================================================
    # 测试3：超预算分类识别
    # 统计口径：
    # - 超预算条件 = 实际支出 > 预算金额 AND 预算金额 > 0
    # - 等于预算不算超预算
    # - 超支金额 = max(0, 实际支出 - 预算金额)
    # =========================================================================
    def test_over_budget_detection(self):
        df = self.create_test_expenses()
        budget = self.get_test_budget()
        analyzer = BudgetAnalyzer(df, budget)
        
        analysis = analyzer.get_monthly_category_analysis()
        jan_analysis = analysis['2026-01']
        
        food_analysis = next((a for a in jan_analysis if a.category == '餐饮'), None)
        self.assertEqual(food_analysis.actual_spent, 275.0)
        self.assertEqual(food_analysis.budget_limit, 300.0)
        self.assertFalse(food_analysis.is_over_budget)
        self.assertEqual(food_analysis.over_amount, 0.0)

    def test_over_budget_actual_exceeds(self):
        data = {
            '日期': pd.to_datetime(['2026-01-05']),
            '分类': ['餐饮'],
            '商户': ['海底捞'],
            '金额': [350.0],
            '支付方式': ['信用卡'],
            '备注': ['聚餐'],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        budget = {'categories': {'餐饮': 300.0}}
        analyzer = BudgetAnalyzer(df, budget)
        
        analysis = analyzer.get_monthly_category_analysis()
        jan_analysis = analysis['2026-01']
        food_analysis = next((a for a in jan_analysis if a.category == '餐饮'), None)
        
        self.assertTrue(food_analysis.is_over_budget)
        self.assertEqual(food_analysis.over_amount, 50.0)

    def test_over_budget_equal_not_over(self):
        data = {
            '日期': pd.to_datetime(['2026-01-05']),
            '分类': ['餐饮'],
            '商户': ['海底捞'],
            '金额': [300.0],
            '支付方式': ['信用卡'],
            '备注': ['聚餐'],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        budget = {'categories': {'餐饮': 300.0}}
        analyzer = BudgetAnalyzer(df, budget)
        
        analysis = analyzer.get_monthly_category_analysis()
        jan_analysis = analysis['2026-01']
        food_analysis = next((a for a in jan_analysis if a.category == '餐饮'), None)
        
        self.assertFalse(food_analysis.is_over_budget)
        self.assertEqual(food_analysis.over_amount, 0.0)

    def test_get_over_budget_categories(self):
        data = {
            '日期': pd.to_datetime(['2026-01-05', '2026-01-10', '2026-01-15']),
            '分类': ['餐饮', '购物', '娱乐'],
            '商户': ['A', 'B', 'C'],
            '金额': [350.0, 700.0, 80.0],
            '支付方式': ['微信', '支付宝', '信用卡'],
            '备注': ['', '', ''],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        budget = {'categories': {
            '餐饮': 300.0,
            '购物': 600.0,
            '娱乐': 100.0,
        }}
        analyzer = BudgetAnalyzer(df, budget)
        
        over_budget = analyzer.get_over_budget_categories()
        
        self.assertIn('2026-01', over_budget)
        over_list = over_budget['2026-01']
        
        over_categories = [a.category for a in over_list]
        self.assertIn('餐饮', over_categories)
        self.assertIn('购物', over_categories)
        self.assertNotIn('娱乐', over_categories)

    # =========================================================================
    # 测试4：异常消费倍数计算
    # 统计口径：
    # - 月平均单笔金额 = 该分类当月所有交易金额的平均值
    # - 倍数 = 单笔金额 / 月平均单笔金额
    # - 异常条件：倍数 >= 3.0 倍（注意边界条件：
    #   - 正好等于3倍：算异常
    #   - 小于3倍（如2.99倍）：不算异常
    #   - 大于3倍（如3.01倍）：算异常
    # =========================================================================
    def test_anomaly_multiple_calculation(self):
        data = {
            '日期': pd.to_datetime(['2026-01-05', '2026-01-10', '2026-01-15']),
            '分类': ['餐饮', '餐饮', '餐饮'],
            '商户': ['A', 'B', 'C'],
            '金额': [100.0, 100.0, 100.0],
            '支付方式': ['微信', '支付宝', '信用卡'],
            '备注': ['', '', ''],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        budget = {'categories': {'餐饮': 500.0}}
        analyzer = BudgetAnalyzer(df, budget)
        
        anomalies = analyzer.detect_anomaly_expenses()
        
        for anomaly in anomalies:
            self.assertAlmostEqual(anomaly.avg_transaction, 100.0, places=2)
            self.assertAlmostEqual(anomaly.multiple, 1.0, places=2)
        
        self.assertEqual(len(anomalies), 0)

    def test_anomaly_exactly_3_times(self):
        data = {
            '日期': pd.to_datetime(['2026-01-05', '2026-01-10', '2026-01-15', '2026-01-20', '2026-01-25']),
            '分类': ['餐饮', '餐饮', '餐饮', '餐饮', '餐饮'],
            '商户': ['A', 'B', 'C', 'D', 'E'],
            '金额': [100.0, 100.0, 100.0, 100.0, 600.0],
            '支付方式': ['微信', '支付宝', '信用卡', '微信', '信用卡'],
            '备注': ['', '', '', '', '大额消费'],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        budget = {'categories': {'餐饮': 2000.0}}
        analyzer = BudgetAnalyzer(df, budget)
        
        anomalies = analyzer.detect_anomaly_expenses()
        
        total_amount = 100 + 100 + 100 + 100 + 600
        avg_amount = total_amount / 5
        expected_multiple = 600.0 / avg_amount
        
        self.assertAlmostEqual(expected_multiple, 3.0, places=5)
        self.assertEqual(len(anomalies), 1)
        
        anomaly = anomalies[0]
        self.assertEqual(anomaly.amount, 600.0)
        self.assertAlmostEqual(anomaly.avg_transaction, 200.0, places=2)
        self.assertAlmostEqual(anomaly.multiple, 3.0, places=2)

    def test_anomaly_less_than_3_times(self):
        data = {
            '日期': pd.to_datetime(['2026-01-05', '2026-01-10', '2026-01-15', '2026-01-20', '2026-01-25']),
            '分类': ['餐饮', '餐饮', '餐饮', '餐饮', '餐饮'],
            '商户': ['A', 'B', 'C', 'D', 'E'],
            '金额': [100.0, 100.0, 100.0, 100.0, 599.0],
            '支付方式': ['微信', '支付宝', '信用卡', '微信', '信用卡'],
            '备注': ['', '', '', '', ''],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        budget = {'categories': {'餐饮': 2000.0}}
        analyzer = BudgetAnalyzer(df, budget)
        
        anomalies = analyzer.detect_anomaly_expenses()
        
        total_amount = 100 + 100 + 100 + 100 + 599
        avg_amount = total_amount / 5
        multiple = 599.0 / avg_amount
        
        self.assertLess(multiple, 3.0)
        self.assertEqual(len(anomalies), 0)

    def test_anomaly_greater_than_3_times(self):
        data = {
            '日期': pd.to_datetime(['2026-01-05', '2026-01-10', '2026-01-15', '2026-01-20', '2026-01-25']),
            '分类': ['餐饮', '餐饮', '餐饮', '餐饮', '餐饮'],
            '商户': ['A', 'B', 'C', 'D', 'E'],
            '金额': [100.0, 100.0, 100.0, 100.0, 601.0],
            '支付方式': ['微信', '支付宝', '信用卡', '微信', '信用卡'],
            '备注': ['', '', '', '', ''],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        budget = {'categories': {'餐饮': 2000.0}}
        analyzer = BudgetAnalyzer(df, budget)
        
        anomalies = analyzer.detect_anomaly_expenses()
        
        total_amount = 100 + 100 + 100 + 100 + 601
        avg_amount = total_amount / 5
        multiple = 601.0 / avg_amount
        
        self.assertGreater(multiple, 3.0)
        self.assertEqual(len(anomalies), 1)
        
        anomaly = anomalies[0]
        self.assertEqual(anomaly.amount, 601.0)

    def test_anomaly_single_transaction(self):
        data = {
            '日期': pd.to_datetime(['2026-01-05']),
            '分类': ['餐饮'],
            '商户': ['A'],
            '金额': [100.0],
            '支付方式': ['微信'],
            '备注': [''],
        }
        df = pd.DataFrame(data)
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        budget = {'categories': {'餐饮': 500.0}}
        analyzer = BudgetAnalyzer(df, budget)
        
        anomalies = analyzer.detect_anomaly_expenses()
        
        self.assertEqual(len(anomalies), 0)

    def test_anomaly_threshold_constant(self):
        self.assertEqual(BudgetAnalyzer.ANOMALY_THRESHOLD_MULTIPLE, 3.0)

    # =========================================================================
    # 测试5：支付方式统计和商户排名
    # =========================================================================
    def test_payment_method_summary(self):
        df = self.create_test_expenses()
        budget = self.get_test_budget()
        analyzer = BudgetAnalyzer(df, budget)
        
        payment_summary = analyzer.get_total_by_payment_method('2026-01')
        
        wechat = payment_summary[payment_summary['支付方式'] == '微信']
        self.assertEqual(wechat['总支出'].iloc[0], 35.0)
        self.assertEqual(wechat['交易笔数'].iloc[0], 1)

    def test_merchant_ranking(self):
        df = self.create_test_expenses()
        budget = self.get_test_budget()
        analyzer = BudgetAnalyzer(df, budget)
        
        ranking = analyzer.get_merchant_ranking('2026-01', top_n=10)
        
        self.assertEqual(len(ranking), 4)
        
        sorted_ranking = ranking.sort_values('总支出', ascending=False)
        self.assertEqual(sorted_ranking.iloc[0]['商户'], '京东')
        self.assertEqual(sorted_ranking.iloc[0]['总支出'], 500.0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
