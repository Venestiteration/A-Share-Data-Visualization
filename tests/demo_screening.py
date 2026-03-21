#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
演示筛选策略在回测中的应用
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backtest import run_backtest
from datetime import datetime
import logging

# 配置日志级别为WARNING，减少输出
logging.getLogger().setLevel(logging.WARNING)

def demo_screening_backtest():
    """演示筛选策略回测功能"""
    print("=== 筛选策略回测演示 ===")
    print("本演示展示优化后的backtest.py功能：")
    print("1. 初始股票池根据筛选策略自动选择")
    print("2. 支持多种筛选策略")
    print("3. 支持定期重新筛选股票池")
    print()
    
    # 演示1: 均线突破策略
    print("演示1: 均线突破策略筛选")
    print("-" * 40)
    result1 = run_backtest(
        strategy_name="ma_breakout",
        initial_cash=100000,
        start_date=datetime(2025, 1, 1),
        end_date=datetime(2025, 9, 19),
        test_stocks=None,  # 自动筛选
        use_screening=True,
        max_screening_stocks=50,  # 筛选50只股票计算指标
        max_holding_stocks=3      # 随机选择3只股票持有
    )
    
    if result1:
        print(f"✓ 均线突破策略回测完成")
        print(f"  初始资金: {result1['start_value']:,.2f}")
        print(f"  最终资金: {result1['end_value']:,.2f}")
        print(f"  总收益率: {result1['total_return']:.2%}")
    else:
        print("✗ 均线突破策略回测失败")
    
    print()
    
    # 演示2: MACD策略
    print("演示2: MACD金叉策略筛选")
    print("-" * 40)
    result2 = run_backtest(
        strategy_name="macd_cross",
        initial_cash=100000,
        start_date=datetime(2025, 1, 1),
        end_date=datetime(2025, 9, 19),
        test_stocks=None,  # 自动筛选
        use_screening=True,
        max_screening_stocks=30,  # 筛选30只股票计算指标
        max_holding_stocks=2      # 随机选择2只股票持有
    )
    
    if result2:
        print(f"✓ MACD策略回测完成")
        print(f"  初始资金: {result2['start_value']:,.2f}")
        print(f"  最终资金: {result2['end_value']:,.2f}")
        print(f"  总收益率: {result2['total_return']:.2%}")
    else:
        print("✗ MACD策略回测失败")
    
    print()
    
    # 演示3: 传统方式对比
    print("演示3: 传统指定股票池方式")
    print("-" * 40)
    result3 = run_backtest(
        strategy_name="ma_breakout",
        initial_cash=100000,
        start_date=datetime(2025, 1, 1),
        end_date=datetime(2025, 9, 19),
        test_stocks=['000001', '000002'],  # 指定股票
        use_screening=False  # 不使用筛选
    )
    
    if result3:
        print(f"✓ 传统方式回测完成")
        print(f"  初始资金: {result3['start_value']:,.2f}")
        print(f"  最终资金: {result3['end_value']:,.2f}")
        print(f"  总收益率: {result3['total_return']:.2%}")
    else:
        print("✗ 传统方式回测失败")
    
    print()
    print("=== 演示完成 ===")
    print("优化说明：")
    print("✓ 初始股票池现在会根据筛选策略自动选择")
    print("✓ 支持多种筛选策略（ma_breakout, macd_cross, rsi_oversold）")
    print("✓ 策略会定期重新筛选股票池（默认30天）")
    print("✓ 保持向后兼容性，仍支持传统指定股票池方式")

if __name__ == "__main__":
    demo_screening_backtest()
