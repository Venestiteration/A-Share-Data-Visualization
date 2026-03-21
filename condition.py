from libs.Ashare import *     # 股票数据库
from libs.MyTT import *
def condition_ma_multiple(df, windows=[5, 10, 20, 60], check_days=2):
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

#def condition_field_trend_up(df, field='', check_days=5):  # 板块与个股共振,个股均线向上
    """板块与个股共振条件"""
    # 这里假设df包含板块数据，实际应用中需要根据具体数据结构调整
    if field not in df.columns:
        return False, f"{field}数据缺失"
    
    if len(df) < check_days:
        return False, "数据不足"
    
    recent = df[field].iloc[-check_days:]
    if (recent.diff() > 0).all():
        return True, f"{field}连续{check_days}天上涨"
    else:
        return False, f"{field}未连续上涨"
def condition_ma_dif_pos(df, windows=[5, 10, 20], slope_days=2):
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

    for i in range(len(windows) - 1):
        if df[f'MA{windows[0]}'].iloc[-1] > df[f'MA{windows[1]}'].iloc[-1] and df[f'MA{windows[1]}'].iloc[-1] > df[f'MA{windows[2]}'].iloc[-1] and slopes[0] > slopes[1] :  # 五日线要大于10日线，以此类推
            return True, f"均线已在向上趋势"
    
    return False, f"均线未在向上趋势"

def condition_ma_upward(df, windows=[5, 10, 20], slope_days=2):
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
        
        if slope <= 0.1:  # 向上斜率有区间限制  0.2~1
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
    
def condition_price_under_ma(df, ma_window=20):
    """价格在均线之下条件"""
    if f'MA{ma_window}' not in df.columns:
        return False, f"MA{ma_window}不存在"
    
    current_close = df['close'].iloc[-1]
    current_ma = df[f'MA{ma_window}'].iloc[-1]
    
    if current_close < current_ma:
        return True, f"价格({current_close:.2f}) < MA{ma_window}({current_ma:.2f})"
    else:
        return False, f"价格({current_close:.2f}) ≥ MA{ma_window}({current_ma:.2f})"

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



# def condition_hot_stock(df, volume_threshold=1e7, price_change_threshold=0.05):  # 热门股
#     """热门股条件"""
#     if len(df) < 2:
#         return False, "数据不足"
    
#     current_volume = df['volume'].iloc[-1]
#     prev_close = df['close'].iloc[-2]
#     current_close = df['close'].iloc[-1]
#     price_change = (current_close - prev_close) / prev_close
    
#     if current_volume > volume_threshold and abs(price_change) > price_change_threshold:
#         return True, f"热门股(成交量:{current_volume:.0f}, 涨跌幅:{price_change*100:.2f}%)"
#     else:
#         return False, f"非热门股(成交量:{current_volume:.0f}, 涨跌幅:{price_change*100:.2f}%)"