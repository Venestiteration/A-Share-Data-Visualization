import akshare as ak
import pandas as pd
from datetime import datetime

# 测试akshare数据获取
print("测试akshare数据获取...")

# 测试000001
try:
    df = ak.stock_zh_a_hist(symbol='000001', period="daily", 
                           start_date='20230101',
                           end_date='20230630', 
                           adjust="hfq")
    print(f"000001 数据形状: {df.shape}")
    print(f"000001 列名: {df.columns.tolist()}")
    print(f"000001 前5行:\n{df.head()}")
except Exception as e:
    print(f"000001 获取失败: {e}")

print("\n" + "="*50 + "\n")

# 测试600036  
try:
    df = ak.stock_zh_a_hist(symbol='600036', period="daily", 
                           start_date='20230101',
                           end_date='20230630', 
                           adjust="hfq")
    print(f"600036 数据形状: {df.shape}")
    print(f"600036 列名: {df.columns.tolist()}")
    print(f"600036 前5行:\n{df.head()}")
except Exception as e:
    print(f"600036 获取失败: {e}")
