import argparse
import sys
from pathlib import Path

from src import DataLoader, BudgetAnalyzer, ReportExporter


def run_analysis(expenses_csv: str, budget_json: str, output_dir: str = None):
    if output_dir is None:
        output_dir = Path.cwd()
    else:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 50)
    print("个人财务预算分析器")
    print("=" * 50)
    
    print("\n[1/4] 加载数据...")
    loader = DataLoader()
    
    try:
        expenses_df = loader.load_expenses(expenses_csv)
        print(f"  [OK] 成功加载账单记录: {len(expenses_df)} 条")
    except Exception as e:
        print(f"  [ERROR] 加载账单失败: {e}")
        sys.exit(1)
    
    try:
        budget_config = loader.load_budget(budget_json)
        print(f"  [OK] 成功加载预算配置: {len(budget_config.get('categories', {}))} 个分类")
    except Exception as e:
        print(f"  [ERROR] 加载预算配置失败: {e}")
        sys.exit(1)
    
    months = loader.get_available_months()
    print(f"  数据涵盖月份: {', '.join(months)}")
    
    print("\n[2/4] 执行预算分析...")
    analyzer = BudgetAnalyzer(expenses_df, budget_config)
    
    monthly_analysis = analyzer.get_monthly_category_analysis()
    over_budget = analyzer.get_over_budget_categories()
    monthly_summary = analyzer.get_monthly_summary()
    payment_summary = analyzer.get_total_by_payment_method()
    merchant_ranking = analyzer.get_merchant_ranking(top_n=10)
    
    print("  [OK] 分析完成")
    
    print("\n[3/4] 检测异常消费...")
    anomalies = analyzer.detect_anomaly_expenses()
    print(f"  发现异常消费记录: {len(anomalies)} 条")
    
    print("\n[4/4] 导出报告...")
    exporter = ReportExporter()
    
    report_path = output_dir / "monthly_report.xlsx"
    exporter.export_monthly_report(
        monthly_analysis=monthly_analysis,
        over_budget=over_budget,
        monthly_summary=monthly_summary,
        payment_summary=payment_summary,
        merchant_ranking=merchant_ranking,
        output_path=str(report_path)
    )
    
    anomaly_path = output_dir / "anomaly_expenses.csv"
    exporter.export_anomaly_expenses(
        anomalies=anomalies,
        output_path=str(anomaly_path)
    )
    
    print("\n" + "=" * 50)
    print("分析完成！")
    print("=" * 50)
    
    print("\n报告摘要:")
    for month, analyses in sorted(monthly_analysis.items()):
        total_spent = sum(a.actual_spent for a in analyses)
        over_count = sum(1 for a in analyses if a.is_over_budget)
        print(f"\n  {month}:")
        print(f"    总支出: ¥{total_spent:.2f}")
        print(f"    超预算分类: {over_count} 个")
        
        if over_count > 0:
            over_list = [a for a in analyses if a.is_over_budget]
            for item in over_list:
                print(f"      - {item.category}: ¥{item.actual_spent:.2f} (预算 ¥{item.budget_limit:.2f}, 超支 ¥{item.over_amount:.2f})")
    
    if anomalies:
        print(f"\n异常消费 ({len(anomalies)} 条):")
        for anomaly in anomalies:
            print(f"  - {anomaly.date} {anomaly.category} - {anomaly.merchant}: ¥{anomaly.amount:.2f} (月平均 ¥{anomaly.avg_transaction:.2f}, {anomaly.multiple:.1f}倍)")
    
    print("\n生成的文件:")
    print(f"  - {report_path}")
    print(f"  - {anomaly_path}")


def main():
    parser = argparse.ArgumentParser(
        description='个人财务预算分析器 - 分析账单CSV和预算配置，生成月度报告和异常消费检测',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例用法:
  python main.py --expenses expenses.csv --budget budget.json
  python main.py --expenses data/expenses.csv --budget config/budget.json --output reports/
        '''
    )
    
    parser.add_argument(
        '--expenses', '-e',
        required=True,
        help='账单CSV文件路径 (必需字段: 日期,分类,商户,金额,支付方式,备注)'
    )
    
    parser.add_argument(
        '--budget', '-b',
        required=True,
        help='预算配置JSON文件路径 (格式: {"categories": {"分类名": 预算金额, ...}})'
    )
    
    parser.add_argument(
        '--output', '-o',
        default=None,
        help='输出目录路径 (默认为当前目录)'
    )
    
    args = parser.parse_args()
    
    run_analysis(
        expenses_csv=args.expenses,
        budget_json=args.budget,
        output_dir=args.output
    )


if __name__ == '__main__':
    main()
