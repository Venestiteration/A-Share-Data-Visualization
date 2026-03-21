import time
import akshare as ak
import pandas as pd
from datetime import datetime

def test_data_processing_performance():
    """测试数据处理性能"""
    print("测试数据处理性能...")
    
    # 获取测试数据
    df = ak.stock_zh_a_hist(symbol='000001', period="daily", 
                           start_date='20230101',
                           end_date='20230630', 
                           adjust="hfq")
    
    # 测试原始方法
    start_time = time.time()
    for _ in range(1000):  # 重复1000次模拟高频调用
        df_temp = df.copy()
        df_temp = df_temp.rename(columns={
            '日期': 'date',
            '开盘': 'open', 
            '收盘': 'close',
            '最高': 'high',
            '最低': 'low',
            '成交量': 'volume'
        })
        df_temp.index = pd.to_datetime(df_temp['date'])
    end_time = time.time()
    print(f"原始方法耗时: {end_time - start_time:.4f}秒")
    
    # 测试优化方法（使用缓存）
    start_time = time.time()
    # 预处理一次数据
    df_processed = df.copy()
    df_processed = df_processed.rename(columns={
        '日期': 'date',
        '开盘': 'open', 
        '收盘': 'close',
        '最高': 'high',
        '最低': 'low',
        '成交量': 'volume'
    })
    df_processed.index = pd.to_datetime(df_processed['date'])
    
    for _ in range(1000):  # 重复使用预处理数据
        df_temp = df_processed.copy()
    end_time = time.time()
    print(f"优化方法耗时: {end_time - start_time:.4f}秒")
    
    # 测试条件检查性能
    test_condition_check_performance(df_processed)

def test_condition_check_performance(df):
    """测试条件检查性能"""
    print("\n测试条件检查性能...")
    
    # 模拟技术指标数据
    close_prices = df['close'].values
    sma20_values = df['close'].rolling(20).mean().values
    sma60_values = df['close'].rolling(60).mean().values
    
    # 测试原始条件检查
    start_time = time.time()
    for i in range(len(df)):
        if (close_prices[i] > sma20_values[i] and 
            sma20_values[i] > sma60_values[i]):
            pass  # 模拟条件检查
    end_time = time.time()
    print(f"原始条件检查耗时: {end_time - start_time:.4f}秒")
    
    # 测试优化条件检查（使用缓存值）
    start_time = time.time()
    for i in range(len(df)):
        close_price = close_prices[i]
        sma20 = sma20_values[i]
        sma60 = sma60_values[i]
        if (close_price > sma20 and sma20 > sma60):
            pass  # 模拟条件检查
    end_time = time.time()
    print(f"优化条件检查耗时: {end_time - start_time:.4f}秒")

if __name__ == "__main__":
    test_data_processing_performance()
