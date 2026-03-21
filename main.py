import pandas as pd
import logging
from initialize import *
from calculate import *
from strategy import *
from filter import *
from datetime import datetime

if __name__ == "__main__":
    # 示例：执行均线突破策略
    print("开始股票筛选...")
    
    # 设置结束日期为今天
    end_date = datetime.now().strftime('%Y%m%d')
    
    # 执行筛选
    results = screen_stocks(
        strategy_name="ma_breakout",
        count=90,  # 60天数据
        frequency='1d',
        end_date=end_date,
        max_stocks=5000,  # 只处理前50只股票进行测试
        output_file="stock_screening_results.xlsx"
    )
    print('results', results)
    
    if not results.empty:
        print("\n筛选结果:")
        print(results[['代码', '名称']].to_string(index=False))
        print(f"\n详细结果已保存到 stock_screening_results.xlsx")
    else:
        print("未找到符合条件的股票")