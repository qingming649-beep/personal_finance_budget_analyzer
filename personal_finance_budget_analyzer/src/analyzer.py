import pandas as pd
import numpy as np
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass


@dataclass
class CategoryBudgetAnalysis:
    category: str
    month: str
    actual_spent: float
    budget_limit: float
    budget_usage_rate: float
    is_over_budget: bool
    over_amount: float


@dataclass
class AnomalyExpense:
    date: str
    category: str
    merchant: str
    amount: float
    payment_method: str
    remark: str
    avg_transaction: float
    multiple: float
    reason: str


class BudgetAnalyzer:
    ANOMALY_THRESHOLD_MULTIPLE = 3.0
    
    def __init__(self, expenses_df: pd.DataFrame, budget_config: Dict[str, Any]):
        self.expenses_df = expenses_df.copy()
        self.budget_config = budget_config
        self.category_budgets = budget_config.get('categories', {})
    
    def get_monthly_summary(self) -> pd.DataFrame:
        if self.expenses_df.empty:
            return pd.DataFrame()
        
        monthly_summary = self.expenses_df.groupby(['月份', '分类']).agg({
            '金额': ['sum', 'count', 'mean']
        }).reset_index()
        
        monthly_summary.columns = ['月份', '分类', '总支出', '交易笔数', '平均单笔金额']
        return monthly_summary
    
    def get_monthly_category_analysis(self) -> Dict[str, List[CategoryBudgetAnalysis]]:
        result = {}
        
        monthly_summary = self.get_monthly_summary()
        if monthly_summary.empty:
            return result
        
        months = monthly_summary['月份'].unique()
        
        for month in months:
            month_str = str(month)
            result[month_str] = []
            
            month_data = monthly_summary[monthly_summary['月份'] == month]
            
            all_categories = set(month_data['分类'].unique()) | set(self.category_budgets.keys())
            
            for category in all_categories:
                cat_data = month_data[month_data['分类'] == category]
                
                if not cat_data.empty:
                    actual_spent = cat_data['总支出'].iloc[0]
                else:
                    actual_spent = 0.0
                
                budget_limit = self.category_budgets.get(category, 0.0)
                
                if budget_limit > 0:
                    budget_usage_rate = (actual_spent / budget_limit) * 100
                else:
                    budget_usage_rate = 0.0
                
                is_over_budget = actual_spent > budget_limit and budget_limit > 0
                over_amount = max(0, actual_spent - budget_limit)
                
                analysis = CategoryBudgetAnalysis(
                    category=category,
                    month=month_str,
                    actual_spent=round(actual_spent, 2),
                    budget_limit=round(budget_limit, 2),
                    budget_usage_rate=round(budget_usage_rate, 2),
                    is_over_budget=is_over_budget,
                    over_amount=round(over_amount, 2)
                )
                
                result[month_str].append(analysis)
        
        return result
    
    def get_over_budget_categories(self) -> Dict[str, List[CategoryBudgetAnalysis]]:
        all_analysis = self.get_monthly_category_analysis()
        result = {}
        
        for month, analyses in all_analysis.items():
            over_budget = [a for a in analyses if a.is_over_budget]
            if over_budget:
                result[month] = over_budget
        
        return result
    
    def _calculate_category_avg_transaction(self) -> Dict[Tuple[str, str], float]:
        result = {}
        
        if self.expenses_df.empty:
            return result
        
        monthly_category = self.expenses_df.groupby(['月份', '分类'])
        
        for (month, category), group in monthly_category:
            avg_amount = group['金额'].mean()
            result[(str(month), category)] = avg_amount
        
        return result
    
    def detect_anomaly_expenses(self) -> List[AnomalyExpense]:
        anomalies = []
        
        if self.expenses_df.empty:
            return anomalies
        
        category_avg = self._calculate_category_avg_transaction()
        
        for idx, row in self.expenses_df.iterrows():
            month = str(row['月份'])
            category = row['分类']
            amount = row['金额']
            
            key = (month, category)
            avg_transaction = category_avg.get(key, 0)
            
            if avg_transaction <= 0:
                continue
            
            multiple = amount / avg_transaction
            
            if multiple >= self.ANOMALY_THRESHOLD_MULTIPLE:
                anomaly = AnomalyExpense(
                    date=row['日期'].strftime('%Y-%m-%d'),
                    category=category,
                    merchant=str(row['商户']) if pd.notna(row['商户']) else '',
                    amount=round(amount, 2),
                    payment_method=str(row['支付方式']) if pd.notna(row['支付方式']) else '',
                    remark=str(row['备注']) if pd.notna(row['备注']) else '',
                    avg_transaction=round(avg_transaction, 2),
                    multiple=round(multiple, 2),
                    reason=f"单笔金额({amount:.2f})超过月平均单笔金额({avg_transaction:.2f})的{self.ANOMALY_THRESHOLD_MULTIPLE}倍"
                )
                anomalies.append(anomaly)
        
        return anomalies
    
    def get_total_by_payment_method(self, month: str = None) -> pd.DataFrame:
        df = self.expenses_df
        
        if month:
            df = df[df['月份'] == month]
        
        if df.empty:
            return pd.DataFrame()
        
        payment_summary = df.groupby('支付方式').agg({
            '金额': ['sum', 'count']
        }).reset_index()
        
        payment_summary.columns = ['支付方式', '总支出', '交易笔数']
        return payment_summary
    
    def get_merchant_ranking(self, month: str = None, top_n: int = 10) -> pd.DataFrame:
        df = self.expenses_df
        
        if month:
            df = df[df['月份'] == month]
        
        if df.empty:
            return pd.DataFrame()
        
        merchant_summary = df.groupby('商户').agg({
            '金额': ['sum', 'count']
        }).reset_index()
        
        merchant_summary.columns = ['商户', '总支出', '交易笔数']
        merchant_summary = merchant_summary.sort_values('总支出', ascending=False).head(top_n)
        
        return merchant_summary
