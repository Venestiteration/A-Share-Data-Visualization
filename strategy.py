from condition import *

# 预定义的筛选策略
SCREENING_STRATEGIES = {
    "ma_breakout": {
        "name": "均线突破策略",
        "conditions": {
            "均线多头排列": lambda df: condition_ma_multiple(df, [10, 20, 60]),
            "均线向上": lambda df: condition_ma_upward(df, [10, 20, 60]),
            #"价格在20日均线上": lambda df: condition_price_above_ma(df, 20),
            #"价格在5日均线下": lambda df: condition_price_under_ma(df, 5),
            #"成交量放大": lambda df: condition_volume_increase(df, 5, 1.1)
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