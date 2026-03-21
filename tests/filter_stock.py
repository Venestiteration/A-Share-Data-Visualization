from Ashare import *          # 股票数据库    https://github.com/mpquant/Ashare
from MyTT import *
import akshare as ak
import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
import time

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def get_stock_list(exclude_st=True, exclude_bjse=True, exclude_kc=False):
    """
    获取A股股票列表
    
    Args:
        exclude_st: 是否排除ST/*ST股票
    
    Returns:
        DataFrame: 包含股票代码和名称的DataFrame
    """
    try:
        stock_list = ak.stock_info_a_code_name()
        if exclude_st:
            # 剔除 ST/*ST
            stock_list = stock_list[~stock_list['name'].str.contains('ST', case=False)]
        if exclude_bjse:
            # 剔除北交所股票 (代码以 83, 87, 88 开头)
            stock_list = stock_list[~stock_list['code'].str.startswith(('8', '4', '9'))]
        if exclude_kc:
            # 剔除科创板股票 (代码以 68 开头)
            stock_list = stock_list[~stock_list['code'].str.startswith('68')]
        logger.info(f"成功获取股票列表，共 {len(stock_list)} 只股票")
        return stock_list
    except Exception as e:
        logger.error(f"获取股票列表失败: {e}")
        return pd.DataFrame(columns=['code', 'name'])

def correct_stock_code(ak_code):
    """
    转换股票代码格式
    
    Args:
        ak_code: akshare格式的股票代码
    
    Returns:
        str: 转换后的股票代码格式 (sh000001/sz000001)
    """
    if ak_code.startswith('6'):
        return 'sh' + ak_code
    elif ak_code.startswith(('0', '3')):
        return 'sz' + ak_code
    return None

def get_stock_data(code, count=30, frequency='1d', end_date=None):
    """
    获取股票历史数据
    
    Args:
        code: 股票代码
        count: 数据条数
        frequency: 频率 ('1d', '1w', '1m', '5m', etc.)
        end_date: 结束日期
    
    Returns:
        DataFrame: 股票历史数据
    """
    try:
        ts_code = correct_stock_code(code)
        if ts_code is None:
            return pd.DataFrame()
        
        df = get_price(ts_code, frequency=frequency, count=count, end_date=end_date)
        if df.empty:
            logger.warning(f"股票 {code} 数据为空")
            return pd.DataFrame()
        
        return df
    except Exception as e:
        logger.error(f"获取股票 {code} 数据失败: {e}")
        return pd.DataFrame()

def calculate_technical_indicators(df):
    """
    计算技术指标
    
    Args:
        df: 股票数据DataFrame
    
    Returns:
        DataFrame: 包含技术指标的DataFrame
    """
    if df.empty or len(df) < 20:  # 至少需要20条数据
        return df
    
    close = df['close'].values
    high = df['high'].values
    low = df['low'].values
    volume = df['volume'].values
    
    try:
        # 计算均线
        df['MA5'] = MA(close, 5)
        df['MA10'] = MA(close, 10)
        df['MA20'] = MA(close, 20)
        df['MA60'] = MA(close, 60)
        
        # 计算MACD
        dif, dea, macd = MACD(close)
        df['MACD_DIF'] = dif
        df['MACD_DEA'] = dea
        df['MACD'] = macd
        
        # 计算KDJ
        k, d, j = KDJ(close, high, low)
        df['KDJ_K'] = k
        df['KDJ_D'] = d
        df['KDJ_J'] = j
        
        # 计算RSI
        df['RSI'] = RSI(close, 14)
        
        # 计算布林带
        upper, mid, lower = BOLL(close)
        df['BOLL_UPPER'] = upper
        df['BOLL_MID'] = mid
        df['BOLL_LOWER'] = lower
        
        # 计算成交量均线
        df['VOL_MA5'] = MA(volume, 5)
        df['VOL_MA10'] = MA(volume, 10)
        
        logger.debug(f"成功计算技术指标，数据长度: {len(df)}")
        
    except Exception as e:
        logger.error(f"计算技术指标失败: {e}")
    
    return df

def filter_stocks(stock_list, filter_conditions, count=30, frequency='1d', 
                 end_date=None, max_stocks=None, delay=0.1):
    """
    通用股票筛选函数
    
    Args:
        stock_list: 股票列表DataFrame
        filter_conditions: 筛选条件函数列表
        count: 历史数据条数
        frequency: 数据频率
        end_date: 结束日期
        max_stocks: 最大处理股票数量 (None表示全部)
        delay: 请求延迟时间(秒)，避免频繁请求
    
    Returns:
        list: 符合条件的股票列表，每个元素为 (code, name, details)
    """
    target_stocks = []
    
    if max_stocks:
        stock_list = stock_list.head(max_stocks)
    
    logger.info(f"开始处理 {len(stock_list)} 只股票...")
    
    for idx, (_, row) in enumerate(stock_list.iterrows()):
        code, name = row['code'], row['name']
        
        if idx > 0 and delay > 0:
            time.sleep(delay)  # 避免频繁请求
        
        logger.info(f"处理进度: {idx+1}/{len(stock_list)} - {code} {name}")
        
        count = 0
        # 获取股票数据
        while True:
            df = get_stock_data(code, count, frequency, end_date)
            print(f"获取 {code} 数据 {len(df)} 条")

            if count >= 3:  # 重试3次后放弃
                logger.error(f"获取股票 {code} 数据失败，跳过...")
                break
            elif not df.empty:  # 如果有数据就跳出循环
                break
            else:
                logger.warning(f"{code} 数据为空，300s 后重试...")
                count += 1
                time.sleep(310)
        
        # 计算技术指标
        df = calculate_technical_indicators(df)
        # print('MA5:', df['MA5'].iloc[-1] if 'MA5' in df.columns else 'N/A',
        #       'MA10:', df['MA10'].iloc[-1] if 'MA10' in df.columns else 'N/A',
        #       'MA20:', df['MA20'].iloc[-1] if 'MA20' in df.columns else 'N/A')
        if df.empty:
            print('未计算出技术指标')
            continue
        
        # 应用筛选条件
        passed = True
        details = {}
        
        for condition_name, condition_func in filter_conditions.items():
            try:
                result = condition_func(df)
                if isinstance(result, tuple):
                    condition_passed, condition_details = result
                    details[condition_name] = condition_details
                else:
                    condition_passed = result
                    details[condition_name] = condition_passed
                
                if not condition_passed:
                    passed = False
                    break
                    
            except Exception as e:
                logger.warning(f"应用条件 {condition_name} 失败: {e}")
                passed = False
                break
        
        if passed:
            target_stocks.append((code, name, details))
            logger.info(f"股票 {code} {name} 符合筛选条件")
    
    return target_stocks

# 预定义的筛选条件函数
def condition_ma_multiple(df, windows=[5, 10, 20, 60], check_days=3):
    """均线多头排列条件"""
    if len(df) < max(windows) + check_days:
        return False, "数据不足"
    
    ma_cols = [f'MA{w}' for w in windows]
    
    # 检查所有均线列是否存在
    for col in ma_cols:
        if col not in df.columns or df[col].isna().any():
            return False, f"均线{col}数据缺失"
    
    # 检查最近check_days天是否满足多头排列
    last = df.iloc[-check_days:]
    for i in range(len(ma_cols) - 1):
        if not (last[ma_cols[i]] > last[ma_cols[i + 1]]).all():
            return False, "均线未多头排列"
    
    return True, "均线多头排列"

def condition_ma_upward(df, windows=[5, 10, 20], slope_days=5):
    """均线拐头向上条件"""
    if len(df) < max(windows) + slope_days:
        return False, "数据不足"
    
    slopes = []
    for w in windows:
        ma_col = f'MA{w}'
        if ma_col not in df.columns:
            return False, f"均线{ma_col}不存在"
        
        current_ma = df[ma_col].iloc[-1]
        previous_ma = df[ma_col].iloc[-slope_days]
        slope = (current_ma - previous_ma) / previous_ma * 100  # 百分比斜率
        slopes.append(slope)
        
        if slope <= 0:
            return False, f"MA{w}斜率({slope:.2f}%)非正"
    
    return True, f"均线斜率: {[f'{s:.2f}%' for s in slopes]}"

def condition_price_above_ma(df, ma_window=20):
    """价格在均线之上条件"""
    if f'MA{ma_window}' not in df.columns:
        return False, f"MA{ma_window}不存在"
    
    current_close = df['close'].iloc[-1]
    current_ma = df[f'MA{ma_window}'].iloc[-1]
    
    if current_close > current_ma:
        return True, f"价格({current_close:.2f}) > MA{ma_window}({current_ma:.2f})"
    else:
        return False, f"价格({current_close:.2f}) ≤ MA{ma_window}({current_ma:.2f})"

def condition_volume_increase(df, compare_days=5, increase_ratio=1.2):
    """成交量放大条件"""
    if len(df) < compare_days + 1:
        return False, "数据不足"
    
    current_volume = df['volume'].iloc[-1]
    avg_volume = df['volume'].iloc[-(compare_days+1):-1].mean()
    
    if current_volume > avg_volume * increase_ratio:
        return True, f"成交量({current_volume:.0f}) > 平均({avg_volume:.0f}) * {increase_ratio}"
    else:
        return False, f"成交量({current_volume:.0f}) ≤ 平均({avg_volume:.0f}) * {increase_ratio}"

def condition_macd_golden_cross(df):
    """MACD金叉条件"""
    if 'MACD_DIF' not in df.columns or 'MACD_DEA' not in df.columns:
        return False, "MACD数据缺失"
    
    current_dif = df['MACD_DIF'].iloc[-1]
    current_dea = df['MACD_DEA'].iloc[-1]
    prev_dif = df['MACD_DIF'].iloc[-2]
    prev_dea = df['MACD_DEA'].iloc[-2]
    
    # 金叉: DIF上穿DEA
    if prev_dif <= prev_dea and current_dif > current_dea:
        return True, f"MACD金叉(DIF:{current_dif:.3f} > DEA:{current_dea:.3f})"
    else:
        return False, f"MACD未金叉(DIF:{current_dif:.3f}, DEA:{current_dea:.3f})"

def condition_rsi_overbought(df, rsi_period=14, threshold=70):
    """RSI超买条件"""
    if 'RSI' not in df.columns:
        return False, "RSI数据缺失"
    
    current_rsi = df['RSI'].iloc[-1]
    if current_rsi > threshold:
        return True, f"RSI({current_rsi:.1f}) > {threshold}(超买)"
    else:
        return False, f"RSI({current_rsi:.1f}) ≤ {threshold}"

def condition_rsi_oversold(df, rsi_period=14, threshold=30):
    """RSI超卖条件"""
    if 'RSI' not in df.columns:
        return False, "RSI数据缺失"
    
    current_rsi = df['RSI'].iloc[-1]
    if current_rsi < threshold:
        return True, f"RSI({current_rsi:.1f}) < {threshold}(超卖)"
    else:
        return False, f"RSI({current_rsi:.1f}) ≥ {threshold}"

# 预定义的筛选策略
SCREENING_STRATEGIES = {
    "ma_breakout": {
        "name": "均线突破策略",
        "conditions": {
            "均线多头排列": lambda df: condition_ma_multiple(df, [5, 10, 20, 60]),
            "均线向上": lambda df: condition_ma_upward(df, [5, 10, 20]),
            "价格在20日均线上": lambda df: condition_price_above_ma(df, 20),
            "成交量放大": lambda df: condition_volume_increase(df, 5, 1.1)
        }
    },
    "macd_cross": {
        "name": "MACD金叉策略", 
        "conditions": {
            "MACD金叉": condition_macd_golden_cross,
            "价格在20日均线上": lambda df: condition_price_above_ma(df, 20)
        }
    },
    "rsi_oversold": {
        "name": "RSI超卖策略",
        "conditions": {
            "RSI超卖": lambda df: condition_rsi_oversold(df, 14, 30),
            "价格在60日均线下": lambda df: not condition_price_above_ma(df, 60)[0]
        }
    }
}

def screen_stocks(strategy_name="ma_breakout", count=30, frequency='1d', 
                 end_date=None, max_stocks=100, output_file=None):
    """
    执行股票筛选
    
    Args:
        strategy_name: 策略名称
        count: 历史数据条数
        frequency: 数据频率
        end_date: 结束日期
        max_stocks: 最大处理股票数量
        output_file: 输出文件名
    
    Returns:
        DataFrame: 筛选结果
    """
    if strategy_name not in SCREENING_STRATEGIES:
        available_strategies = list(SCREENING_STRATEGIES.keys())
        logger.error(f"策略 '{strategy_name}' 不存在。可用策略: {available_strategies}")
        return pd.DataFrame()
    
    strategy = SCREENING_STRATEGIES[strategy_name]
    logger.info(f"开始执行策略: {strategy['name']}")
    
    # 获取股票列表
    stock_list = get_stock_list()
    if stock_list.empty:
        return pd.DataFrame()
    
    # 筛选股票
    results = filter_stocks(
        stock_list, 
        strategy['conditions'], 
        count=count,
        frequency=frequency,
        end_date=end_date,
        max_stocks=max_stocks,
        delay=0.2
    )
    
    # 处理结果
    if results:
        # 转换为DataFrame
        results_list = []
        for code, name, details in results:
            result_dict = {'代码': code, '名称': name}
            # 添加详细的筛选条件结果
            for cond_name, cond_result in details.items():
                if isinstance(cond_result, str):
                    result_dict[cond_name] = cond_result
                else:
                    result_dict[cond_name] = str(cond_result)
            results_list.append(result_dict)
        
        results_df = pd.DataFrame(results_list)
        
        # 保存结果
        if output_file:
            if output_file.endswith('.xlsx'):
                results_df.to_excel(output_file, index=False)
            elif output_file.endswith('.csv'):
                results_df.to_csv(output_file, index=False, encoding='utf-8-sig')
            logger.info(f"结果已保存到: {output_file}")
        
        logger.info(f"筛选完成，找到 {len(results_df)} 只符合条件的股票")
        return results_df
    else:
        logger.info("未找到符合条件的股票")
        return pd.DataFrame()

if __name__ == "__main__":
    # 示例：执行均线突破策略
    print("开始股票筛选...")
    
    # 设置结束日期为今天
    end_date = datetime.now().strftime('%Y%m%d')
    
    # 执行筛选
    results = screen_stocks(
        strategy_name="ma_breakout",
        count=60,  # 60天数据
        frequency='1d',
        end_date=end_date,
        max_stocks=5300,  # 只处理前50只股票进行测试
        output_file="stock_screening_results.xlsx"
    )
    
    if not results.empty:
        print("\n筛选结果:")
        print(results[['代码', '名称']].to_string(index=False))
        print(f"\n详细结果已保存到 stock_screening_results.xlsx")
    else:
        print("未找到符合条件的股票")
