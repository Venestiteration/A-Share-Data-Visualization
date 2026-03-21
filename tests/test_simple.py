import akshare as ak
import pandas as pd
from datetime import datetime

# 测试数据获取和处理
print("测试数据获取和处理...")

# 获取数据
df = ak.stock_zh_a_hist(symbol='000001', period="daily", 
                       start_date='20230101',
                       end_date='20230630', 
                       adjust="hfq")

print(f"原始数据形状: {df.shape}")
print(f"原始列名: {df.columns.tolist()}")

# 重命名列
df = df.rename(columns={
    '日期': 'date',
    '开盘': 'open', 
    '收盘': 'close',
    '最高': 'high',
    '最低': 'low',
    '成交量': 'volume'
})

print(f"重命名后列名: {df.columns.tolist()}")

# 设置日期索引
df.index = pd.to_datetime(df['date'])
print(f"设置索引后形状: {df.shape}")

# 只保留需要的列
required_cols = ['date', 'open', 'close', 'high', 'low', 'volume']
df = df[required_cols] if all(col in df.columns for col in required_cols) else df

print(f"最终数据形状: {df.shape}")
print(f"最终列名: {df.columns.tolist()}")
print(f"数据是否为空: {df.empty}")
print(f"前3行数据:\n{df.head(3)}")
