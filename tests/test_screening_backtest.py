#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试筛选策略在回测中的应用
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backtest import run_backtest
from datetime import datetime

def test_screening_functionality():
    """测试筛选功能是否正常工作"""
    print("=== 测试筛选策略功能 ===")
    
    # 测试1: 使用筛选策略
    print("\n测试1: 使用筛选策略选择初始股票池")
    try:
        result = run_backtest(
            strategy_name="ma_breakout",
            initial_cash=100000,
            start_date=datetime(2025, 1, 1),
            end_date=datetime(2025, 9, 19),
            test_stocks=None,  # 让系统自动选择
            use_screening=True,
            max_screening_stocks=3
        )
        if result:
            print(f"✓ 筛选策略测试成功，收益率: {result['total_return']:.2%}")
        else:
            print("✗ 筛选策略测试失败")
    except Exception as e:
        print(f"✗ 筛选策略测试异常: {e}")
    
    # 测试2: 不使用筛选策略（传统方式）
    print("\n测试2: 使用指定股票池")
    try:
        result = run_backtest(
            strategy_name="ma_breakout",
            initial_cash=100000,
            start_date=datetime(2025, 1, 1),
            end_date=datetime(2025, 9, 19),
            test_stocks=['000001', '000002'],  # 指定股票
            use_screening=False
        )
        if result:
            print(f"✓ 指定股票池测试成功，收益率: {result['total_return']:.2%}")
        else:
            print("✗ 指定股票池测试失败")
    except Exception as e:
        print(f"✗ 指定股票池测试异常: {e}")
    
    # 测试3: 测试不同策略
    print("\n测试3: 测试MACD策略筛选")
    try:
        result = run_backtest(
            strategy_name="macd_cross",
            initial_cash=100000,
            start_date=datetime(2025, 1, 1),
            end_date=datetime(2025, 9, 19),
            test_stocks=None,
            use_screening=True,
            max_screening_stocks=2
        )
        if result:
            print(f"✓ MACD策略测试成功，收益率: {result['total_return']:.2%}")
        else:
            print("✗ MACD策略测试失败")
    except Exception as e:
        print(f"✗ MACD策略测试异常: {e}")

if __name__ == "__main__":
    test_screening_functionality()
    print("\n=== 测试完成 ===")
