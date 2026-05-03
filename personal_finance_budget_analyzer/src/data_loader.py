import pandas as pd
import json
from pathlib import Path
from typing import Dict, Any


class DataLoader:
    REQUIRED_EXPENSE_COLUMNS = ['日期', '分类', '商户', '金额', '支付方式', '备注']
    
    def __init__(self):
        self.expenses_df = None
        self.budget_config = None
    
    def load_expenses(self, file_path: str) -> pd.DataFrame:
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"账单文件不存在: {file_path}")
        
        df = pd.read_csv(file_path, encoding='utf-8-sig')
        
        missing_columns = [col for col in self.REQUIRED_EXPENSE_COLUMNS if col not in df.columns]
        if missing_columns:
            raise ValueError(f"账单CSV缺少必要字段: {', '.join(missing_columns)}")
        
        df['日期'] = pd.to_datetime(df['日期'])
        df['金额'] = pd.to_numeric(df['金额'], errors='coerce')
        
        invalid_amounts = df['金额'].isna()
        if invalid_amounts.any():
            raise ValueError(f"存在无效的金额数据，行号: {df[invalid_amounts].index.tolist()}")
        
        df['月份'] = df['日期'].dt.to_period('M')
        df['年份'] = df['日期'].dt.year
        
        self.expenses_df = df
        return df
    
    def load_budget(self, file_path: str) -> Dict[str, Any]:
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"预算配置文件不存在: {file_path}")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        if 'categories' not in config:
            raise ValueError("预算配置缺少 'categories' 字段")
        
        for category, budget in config['categories'].items():
            if not isinstance(budget, (int, float)) or budget < 0:
                raise ValueError(f"分类 '{category}' 的预算值无效: {budget}")
        
        self.budget_config = config
        return config
    
    def get_expenses_by_month(self, year_month: str = None) -> pd.DataFrame:
        if self.expenses_df is None:
            raise RuntimeError("请先加载账单数据")
        
        if year_month is None:
            return self.expenses_df
        
        return self.expenses_df[self.expenses_df['月份'] == year_month]
    
    def get_available_months(self) -> list:
        if self.expenses_df is None:
            return []
        
        return sorted(self.expenses_df['月份'].unique().astype(str).tolist())
    
    def get_budget_for_category(self, category: str) -> float:
        if self.budget_config is None:
            return 0.0
        
        return self.budget_config.get('categories', {}).get(category, 0.0)
