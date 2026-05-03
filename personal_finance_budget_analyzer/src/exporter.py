import pandas as pd
from pathlib import Path
from typing import Dict, List, Any
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows

from .analyzer import CategoryBudgetAnalysis, AnomalyExpense


class ReportExporter:
    def __init__(self):
        pass
    
    def export_monthly_report(self,
                               monthly_analysis: Dict[str, List[CategoryBudgetAnalysis]],
                               over_budget: Dict[str, List[CategoryBudgetAnalysis]],
                               monthly_summary: pd.DataFrame,
                               payment_summary: pd.DataFrame,
                               merchant_ranking: pd.DataFrame,
                               output_path: str) -> None:
        output_path = Path(output_path)
        
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            self._write_summary_sheet(writer, monthly_analysis)
            self._write_monthly_details_sheets(writer, monthly_analysis)
            self._write_over_budget_sheet(writer, over_budget)
            self._write_monthly_summary_sheet(writer, monthly_summary)
            
            if not payment_summary.empty:
                payment_summary.to_excel(writer, sheet_name='支付方式统计', index=False)
            
            if not merchant_ranking.empty:
                merchant_ranking.to_excel(writer, sheet_name='商户排名', index=False)
        
        self._format_excel_workbook(output_path)
        print(f"月度报告已导出至: {output_path}")
    
    def _write_summary_sheet(self, writer, monthly_analysis: Dict[str, List[CategoryBudgetAnalysis]]):
        summary_data = []
        
        for month, analyses in sorted(monthly_analysis.items()):
            total_spent = sum(a.actual_spent for a in analyses)
            total_budget = sum(a.budget_limit for a in analyses if a.budget_limit > 0)
            over_budget_count = sum(1 for a in analyses if a.is_over_budget)
            
            if total_budget > 0:
                overall_usage = (total_spent / total_budget) * 100
            else:
                overall_usage = 0
            
            summary_data.append({
                '月份': month,
                '总支出': round(total_spent, 2),
                '总预算': round(total_budget, 2),
                '预算使用率(%)': round(overall_usage, 2),
                '超预算分类数': over_budget_count
            })
        
        if summary_data:
            df = pd.DataFrame(summary_data)
            df.to_excel(writer, sheet_name='汇总概览', index=False)
    
    def _write_monthly_details_sheets(self, writer, monthly_analysis: Dict[str, List[CategoryBudgetAnalysis]]):
        all_data = []
        
        for month, analyses in sorted(monthly_analysis.items()):
            for analysis in analyses:
                all_data.append({
                    '月份': month,
                    '分类': analysis.category,
                    '实际支出': analysis.actual_spent,
                    '预算金额': analysis.budget_limit,
                    '预算使用率(%)': analysis.budget_usage_rate,
                    '是否超预算': '是' if analysis.is_over_budget else '否',
                    '超支金额': analysis.over_amount
                })
        
        if all_data:
            df = pd.DataFrame(all_data)
            df.to_excel(writer, sheet_name='各月分类详情', index=False)
    
    def _write_over_budget_sheet(self, writer, over_budget: Dict[str, List[CategoryBudgetAnalysis]]):
        all_over = []
        
        for month, analyses in sorted(over_budget.items()):
            for analysis in analyses:
                all_over.append({
                    '月份': month,
                    '分类': analysis.category,
                    '实际支出': analysis.actual_spent,
                    '预算金额': analysis.budget_limit,
                    '预算使用率(%)': analysis.budget_usage_rate,
                    '超支金额': analysis.over_amount
                })
        
        if all_over:
            df = pd.DataFrame(all_over)
            df.to_excel(writer, sheet_name='超预算分类', index=False)
        else:
            df = pd.DataFrame({'提示': ['本月无超预算分类']})
            df.to_excel(writer, sheet_name='超预算分类', index=False)
    
    def _write_monthly_summary_sheet(self, writer, monthly_summary: pd.DataFrame):
        if not monthly_summary.empty:
            monthly_summary['月份'] = monthly_summary['月份'].astype(str)
            monthly_summary.to_excel(writer, sheet_name='交易统计', index=False)
    
    def _format_excel_workbook(self, file_path: Path):
        from openpyxl import load_workbook
        
        wb = load_workbook(file_path)
        
        header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
        header_font = Font(bold=True, color='FFFFFF')
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            
            for col in ws.columns:
                max_length = 0
                column = col[0].column_letter
                
                for cell in col:
                    try:
                        if cell.value:
                            cell_length = len(str(cell.value))
                            if cell_length > max_length:
                                max_length = cell_length
                    except:
                        pass
                
                adjusted_width = min(max_length + 2, 25)
                ws.column_dimensions[column].width = adjusted_width
            
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center')
            
            for row in ws.iter_rows(min_row=2):
                for cell in row:
                    cell.border = thin_border
                    
                    if isinstance(cell.value, (int, float)):
                        cell.alignment = Alignment(horizontal='right')
                    else:
                        cell.alignment = Alignment(horizontal='left')
        
        wb.save(file_path)
    
    def export_anomaly_expenses(self, anomalies: List[AnomalyExpense], output_path: str) -> None:
        output_path = Path(output_path)
        
        if not anomalies:
            print("未发现异常消费记录")
            df = pd.DataFrame(columns=[
                '日期', '分类', '商户', '金额', '支付方式', '备注',
                '月平均单笔金额', '金额倍数', '异常原因'
            ])
        else:
            data = []
            for anomaly in anomalies:
                data.append({
                    '日期': anomaly.date,
                    '分类': anomaly.category,
                    '商户': anomaly.merchant,
                    '金额': anomaly.amount,
                    '支付方式': anomaly.payment_method,
                    '备注': anomaly.remark,
                    '月平均单笔金额': anomaly.avg_transaction,
                    '金额倍数': anomaly.multiple,
                    '异常原因': anomaly.reason
                })
            
            df = pd.DataFrame(data)
        
        df.to_csv(output_path, index=False, encoding='utf-8-sig')
        print(f"异常消费记录已导出至: {output_path}")
