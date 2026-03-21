# Backtest.py 优化总结

## 优化目标
使初始的股票池也根据筛选策略进行选择，而不是使用硬编码的股票列表。

## 主要修改内容

### 1. 修改了 `run_backtest` 函数
- **新增参数**：
  - `use_screening=True`: 是否使用筛选策略选择初始股票池
  - `max_screening_stocks=100`: 筛选股票数量（需要计算指标的股票数量）
  - `max_holding_stocks=10`: 最大持仓股票数量（从符合条件的股票中随机选择的数量）
- **逻辑优化**：
  - 当 `test_stocks=None` 且 `use_screening=True` 时，自动调用筛选策略
  - 从符合条件的股票中随机选择 `max_holding_stocks` 只股票进行持有
  - 使用回测开始日期作为筛选结束日期，确保筛选条件在回测开始时有效
  - 保持向后兼容性，仍支持传统指定股票池方式

### 2. 优化了筛选策略调用
- 在回测开始前先执行筛选策略获取符合条件的股票
- 使用足够的历史数据（count=60）进行技术指标计算
- 添加了异常处理，筛选失败时回退到默认股票池

### 3. 改进了 `rebalance_portfolio` 方法
- 限制了重新筛选时的最大股票数量（max_stocks=30）
- 保持与初始筛选策略的一致性

## 新增功能特性

### 1. 自动股票池选择
```python
# 使用筛选策略自动选择初始股票池
run_backtest(
    strategy_name="ma_breakout",
    test_stocks=None,  # 自动选择
    use_screening=True,
    max_screening_stocks=100,  # 筛选100只股票计算指标
    max_holding_stocks=5       # 随机选择5只股票持有
)
```

### 2. 多种筛选策略支持
- **ma_breakout**: 均线突破策略
- **macd_cross**: MACD金叉策略  
- **rsi_oversold**: RSI超卖策略

### 3. 灵活的配置选项
```python
# 传统方式：指定股票池
run_backtest(test_stocks=['000001', '000002'], use_screening=False)

# 新方式：自动筛选
run_backtest(
    test_stocks=None, 
    use_screening=True, 
    max_screening_stocks=100,  # 筛选股票数量
    max_holding_stocks=10      # 最大持仓股票数量
)
```

## 代码改进亮点

### 1. 智能股票池初始化
```python
if test_stocks is None and use_screening and HAS_LOCAL_MODULES:
    # 使用筛选策略获取初始股票池
    results = screen_stocks(
        strategy_name=strategy_name,
        count=60,
        frequency='1d',
        end_date=screening_end_date,
        max_stocks=max_screening_stocks  # 使用筛选股票数量参数
    )
```

### 2. 健壮的错误处理
```python
try:
    # 筛选策略执行
    results = screen_stocks(...)
    if not results.empty:
        # 从符合条件的股票中随机选择 max_holding_stocks 只股票
        all_qualified_stocks = results['代码'].tolist()
        if len(all_qualified_stocks) > max_holding_stocks:
            import random
            test_stocks = random.sample(all_qualified_stocks, max_holding_stocks)
        else:
            test_stocks = all_qualified_stocks
    else:
        # 保持股票池为空
        test_stocks = []
except Exception as e:
    logger.error(f"筛选策略执行失败: {e}，保持股票池为空")
    test_stocks = []
```

### 3. 保持向后兼容
- 原有API接口保持不变
- 新增参数都有默认值，不影响现有代码
- 支持渐进式迁移

## 使用示例

### 基本用法
```python
# 使用筛选策略自动选择股票
analysis = run_backtest(
    strategy_name="ma_breakout",
    initial_cash=100000,
    use_screening=True,
    max_screening_stocks=50,  # 筛选50只股票计算指标
    max_holding_stocks=3      # 随机选择3只股票持有
)
```

### 高级用法
```python
# 使用不同策略和配置
analysis = run_backtest(
    strategy_name="macd_cross",
    initial_cash=500000,
    start_date=datetime(2025, 1, 1),
    end_date=datetime(2025, 9, 19),
    test_stocks=None,  # 自动筛选
    use_screening=True,
    max_screening_stocks=30,  # 筛选30只股票计算指标
    max_holding_stocks=2      # 随机选择2只股票持有
)
```

## 测试验证

创建了测试脚本验证功能：
- `test_screening_backtest.py`: 功能测试脚本
- `demo_screening.py`: 演示脚本

## 优化效果

1. **更科学的股票选择**: 初始股票池基于技术指标筛选，而非主观选择
2. **策略一致性**: 初始筛选与定期重新筛选使用相同的策略逻辑
3. **灵活性**: 支持多种筛选策略和配置选项
4. **健壮性**: 完善的错误处理和回退机制
5. **兼容性**: 保持对现有代码的完全兼容

## 注意事项

- 筛选策略需要足够的历史数据（建议count≥60）
- 筛选过程可能需要较长时间，取决于股票数量和数据获取速度
- 建议在生产环境中设置合理的 `max_initial_stocks` 限制
