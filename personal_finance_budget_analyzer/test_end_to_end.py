import unittest
import tempfile
import shutil
import os
import csv
from pathlib import Path

import openpyxl
import pandas as pd


class TestEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project_root = Path(__file__).parent
        cls.sample_dir = cls.project_root / 'sample'
        
        cls.EXPENSES_CSV = cls.sample_dir / 'expenses.csv'
        cls.BUDGET_JSON = cls.sample_dir / 'budget.json'
        
        cls.EXPECTED_EXCEL_SHEETS = [
            '汇总概览',
            '各月分类详情',
            '超预算分类',
            '交易统计',
            '支付方式统计',
            '商户排名'
        ]
        
        cls.REQUIRED_SHEETS = ['汇总概览', '超预算分类']
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix='budget_test_')
        
        self.temp_expenses = Path(self.temp_dir) / 'expenses.csv'
        self.temp_budget = Path(self.temp_dir) / 'budget.json'
        self.output_dir = Path(self.temp_dir) / 'output'
        
        shutil.copy2(self.EXPENSES_CSV, self.temp_expenses)
        shutil.copy2(self.BUDGET_JSON, self.temp_budget)
        self.output_dir.mkdir()
    
    def tearDown(self):
        if hasattr(self, 'temp_dir') and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def run_analysis(self):
        import sys
        sys.path.insert(0, str(self.project_root))
        
        from src.data_loader import DataLoader
        from src.analyzer import BudgetAnalyzer
        from src.exporter import ReportExporter
        
        loader = DataLoader()
        expenses_df = loader.load_expenses(str(self.temp_expenses))
        budget_config = loader.load_budget(str(self.temp_budget))
        
        analyzer = BudgetAnalyzer(expenses_df, budget_config)
        
        monthly_analysis = analyzer.get_monthly_category_analysis()
        over_budget = analyzer.get_over_budget_categories()
        monthly_summary = analyzer.get_monthly_summary()
        payment_summary = analyzer.get_total_by_payment_method()
        merchant_ranking = analyzer.get_merchant_ranking(top_n=10)
        anomalies = analyzer.detect_anomaly_expenses()
        
        exporter = ReportExporter()
        
        excel_path = self.output_dir / 'monthly_report.xlsx'
        csv_path = self.output_dir / 'anomaly_expenses.csv'
        
        exporter.export_monthly_report(
            monthly_analysis=monthly_analysis,
            over_budget=over_budget,
            monthly_summary=monthly_summary,
            payment_summary=payment_summary,
            merchant_ranking=merchant_ranking,
            output_path=str(excel_path)
        )
        
        exporter.export_anomaly_expenses(
            anomalies=anomalies,
            output_path=str(csv_path)
        )
        
        return excel_path, csv_path, len(anomalies)
    
    def test_01_output_files_exist(self):
        excel_path, csv_path, _ = self.run_analysis()
        
        self.assertTrue(excel_path.exists(), f"Excel 文件不存在: {excel_path}")
        self.assertTrue(csv_path.exists(), f"CSV 文件不存在: {csv_path}")
        
        self.assertGreater(os.path.getsize(excel_path), 0, "Excel 文件为空")
        self.assertGreater(os.path.getsize(csv_path), 0, "CSV 文件为空")
    
    def test_02_excel_has_required_sheets(self):
        excel_path, _, _ = self.run_analysis()
        
        wb = openpyxl.load_workbook(excel_path)
        actual_sheets = wb.sheetnames
        
        for sheet_name in self.REQUIRED_SHEETS:
            self.assertIn(sheet_name, actual_sheets, f"缺少必要工作表: {sheet_name}")
        
        wb.close()
    
    def test_03_excel_all_expected_sheets(self):
        excel_path, _, _ = self.run_analysis()
        
        wb = openpyxl.load_workbook(excel_path)
        actual_sheets = wb.sheetnames
        
        for expected in self.EXPECTED_EXCEL_SHEETS:
            self.assertIn(expected, actual_sheets, f"缺少预期工作表: {expected}")
        
        wb.close()
    
    def test_04_anomaly_csv_has_records(self):
        excel_path, csv_path, anomaly_count = self.run_analysis()
        
        self.assertGreater(anomaly_count, 0, "应该检测到至少1条异常消费")
        
        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            rows = list(reader)
        
        self.assertGreater(len(rows), 1, "CSV 应该包含表头和至少1条数据记录")
        
        header = rows[0]
        expected_columns = ['日期', '分类', '商户', '金额', '支付方式', '备注', 
                           '月平均单笔金额', '金额倍数', '异常原因']
        
        for col in expected_columns:
            self.assertIn(col, header, f"缺少必要列: {col}")
        
        data_rows = rows[1:]
        self.assertGreater(len(data_rows), 0, "应该有至少1条异常消费数据")
        
        for row in data_rows:
            self.assertGreater(len(row), 0, "数据行不能为空")
    
    def test_05_summary_sheet_has_data(self):
        excel_path, _, _ = self.run_analysis()
        
        wb = openpyxl.load_workbook(excel_path, data_only=True)
        ws = wb['汇总概览']
        
        header_row = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        self.assertIsNotNone(header_row, "汇总概览表应该有表头")
        
        data_rows = list(ws.iter_rows(min_row=2, values_only=True))
        data_rows = [r for r in data_rows if r[0] is not None]
        
        self.assertGreater(len(data_rows), 0, "汇总概览表应该有数据行")
        
        wb.close()
    
    def test_06_over_budget_sheet_has_data(self):
        excel_path, _, _ = self.run_analysis()
        
        wb = openpyxl.load_workbook(excel_path, data_only=True)
        ws = wb['超预算分类']
        
        header_row = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        self.assertIsNotNone(header_row, "超预算分类表应该有表头")
        
        data_rows = list(ws.iter_rows(min_row=2, values_only=True))
        data_rows = [r for r in data_rows if r[0] is not None]
        
        if len(data_rows) == 1 and data_rows[0][0] == '本月无超预算分类':
            pass
        else:
            self.assertGreater(len(data_rows), 0, "超预算分类表应该有数据行")
        
        wb.close()
    
    def test_07_full_integration(self):
        excel_path, csv_path, anomaly_count = self.run_analysis()
        
        self.assertTrue(excel_path.exists())
        self.assertTrue(csv_path.exists())
        
        wb = openpyxl.load_workbook(excel_path)
        self.assertIn('汇总概览', wb.sheetnames)
        self.assertIn('超预算分类', wb.sheetnames)
        wb.close()
        
        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            records = list(reader)
        
        self.assertGreater(len(records), 0, "应该有异常消费记录")
        
        for record in records:
            self.assertIn('日期', record)
            self.assertIn('分类', record)
            self.assertIn('商户', record)
            self.assertIn('金额', record)
            self.assertIn('金额倍数', record)
            
            amount = float(record['金额'])
            multiple = float(record['金额倍数'])
            
            self.assertGreater(amount, 0, "异常消费金额应该大于0")
            self.assertGreaterEqual(multiple, 3.0, "异常消费倍数应该 >= 3.0")


if __name__ == '__main__':
    unittest.main(verbosity=2)
