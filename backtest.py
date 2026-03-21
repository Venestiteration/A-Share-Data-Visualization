import backtrader as bt
import akshare as ak
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import time

# 尝试导入本地模块，如果失败则使用备用方案
try:
    from filter import screen_stocks
    from strategy import SCREENING_STRATEGIES
    from initialize import get_stock_data, correct_stock_code
    HAS_LOCAL_MODULES = True
except ImportError:
    HAS_LOCAL_MODULES = False
    print("警告: 无法导入本地模块，使用简化模式")

plt.rcParams["font.sans-serif"] = ["SimHei"]
plt.rcParams["axes.unicode_minus"] = False

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MultiStockStrategy(bt.Strategy):
    """
    多股票策略，支持定期更换股票池（优化版）
    """
    params = (
        ("strategy_name", "ma_breakout"),  # 策略名称
        ("rebalance_frequency", 30),       # 重新筛选频率（天）
        ("max_stocks", 10),                # 最大持仓股票数量
        ("position_size", 0.1),            # 单只股票仓位比例
        ("stop_loss", 0.1),                # 止损比例
        ("take_profit", 0.2),              # 止盈比例
    )

    def __init__(self):
        """
        初始化函数 - 优化版本，减少冗余计算
        """
        # 存储每个数据对应的指标
        self.indicators = {}
        self.orders = {}
        self.last_rebalance = None
        self.current_portfolio = set()  # 当前持仓股票代码
        self.cached_buy_signals = {}    # 缓存买入信号，避免重复计算
        self.cached_sell_signals = {}   # 缓存卖出信号，避免重复计算
        
        # 为每个数据源创建技术指标（使用更高效的方式）
        for data in self.datas:
            # 使用指标缓存，避免重复创建相同指标
            if data not in self.indicators:
                self.indicators[data] = {
                    'sma20': bt.indicators.SimpleMovingAverage(data.close, period=20),
                    'sma60': bt.indicators.SimpleMovingAverage(data.close, period=60),
                    'rsi': bt.indicators.RSI(data.close, period=14),
                }
            self.orders[data] = None
            self.cached_buy_signals[data] = False
            self.cached_sell_signals[data] = False

    def next(self):
        """
        执行逻辑
        """
        current_date = self.datas[0].datetime.date(0)
        
        # 检查是否需要重新筛选股票池
        if self.last_rebalance is None or \
           (current_date - self.last_rebalance).days >= self.params.rebalance_frequency:
            self.rebalance_portfolio(current_date)
        
        # 执行交易逻辑
        self.execute_trading_logic()

    def rebalance_portfolio(self, current_date):
        """
        重新筛选股票池
        """
        logger.info(f"开始重新筛选股票池，日期: {current_date}")
        
        try:
            # 使用筛选策略获取新的股票池
            end_date = current_date.strftime('%Y%m%d')
            results = screen_stocks(
                strategy_name=self.params.strategy_name,
                count=60,
                frequency='1d',
                end_date=end_date,
                max_stocks=self.params.max_stocks,  # 使用策略参数限制最大股票数量
                output_file=None
            )
            
            if not results.empty:
                # 获取筛选出的股票代码
                target_codes = results['代码'].tolist()
                logger.info(f"筛选出 {len(target_codes)} 只股票: {target_codes}")
                
                # 这里可以添加逻辑来处理新的股票池
                # 在实际实现中，需要动态添加/删除数据源
                
            self.last_rebalance = current_date
            
        except Exception as e:
            logger.error(f"重新筛选股票池失败: {e}")

    def execute_trading_logic(self):
        """
        执行交易逻辑 - 优化版本，减少重复计算
        """
        # 清空所有未完成订单
        for data in self.datas:
            if self.orders[data] is not None:
                self.cancel(self.orders[data])
                self.orders[data] = None
        
        # 计算当前总资产和可用资金（只计算一次）
        total_value = self.broker.getvalue()
        cash = self.broker.getcash()
        
        # 对每只股票执行交易逻辑
        for data in self.datas:
            position = self.getposition(data)
            
            if not position:
                # 没有持仓，检查买入条件（使用缓存避免重复计算）
                if self.cached_buy_signals.get(data, False) or self.check_buy_condition(data):
                    # 计算买入数量
                    size = int((total_value * self.params.position_size) / data.close[0])
                    if size > 0 and cash >= size * data.close[0]:
                        self.orders[data] = self.buy(data=data, size=size)
                        self.cached_buy_signals[data] = False  # 重置缓存
            else:
                # 有持仓，检查卖出条件（使用缓存避免重复计算）
                if self.cached_sell_signals.get(data, False) or self.check_sell_condition(data):
                    self.orders[data] = self.sell(data=data, size=position.size)
                    self.cached_sell_signals[data] = False  # 重置缓存
                    
        # 更新信号缓存（为下一次计算做准备）
        self.update_signal_cache()

    def check_buy_condition(self, data):
        """
        检查买入条件 - 优化版本，减少重复计算
        """
        indicators = self.indicators[data]
        
        # 缓存常用值，避免重复访问
        close_price = data.close[0]
        sma20 = indicators['sma20'][0]
        sma60 = indicators['sma60'][0]
        rsi = indicators['rsi'][0]
        
        # 简单的均线突破策略
        if (close_price > sma20 and 
            sma20 > sma60 and
            rsi > 50):
            return True
        
        return False

    def check_sell_condition(self, data):
        """
        检查卖出条件 - 优化版本，减少重复计算
        """
        position = self.getposition(data)
        if not position:
            return False
        
        # 缓存常用值，避免重复访问
        entry_price = position.price
        current_price = data.close[0]
        pnl_ratio = (current_price - entry_price) / entry_price
        
        # 止损条件
        if pnl_ratio <= -self.params.stop_loss:
            return True
        
        # 止盈条件
        if pnl_ratio >= self.params.take_profit:
            return True
        
        # 技术指标卖出信号
        indicators = self.indicators[data]
        close_price = data.close[0]
        sma20 = indicators['sma20'][0]
        rsi = indicators['rsi'][0]
        
        if (close_price < sma20 or rsi < 30):
            return True
        
        return False

    def update_signal_cache(self):
        """
        更新信号缓存，避免下一周期重复计算
        """
        for data in self.datas:
            # 预计算下一周期的信号并缓存
            self.cached_buy_signals[data] = self.check_buy_condition(data)
            self.cached_sell_signals[data] = self.check_sell_condition(data)

    def notify_order(self, order):
        """
        订单状态通知
        """
        if order.status in [order.Completed]:
            if order.isbuy():
                logger.info(f"买入完成: {order.data._name}, 价格: {order.executed.price:.2f}, 成本: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}")
            elif order.issell():
                logger.info(f"卖出完成: {order.data._name}, 价格: {order.executed.price:.2f}, 收益: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}")
            
            self.orders[order.data] = None

class BacktestEngine:
    """
    回测引擎（优化版）- 减少冗余计算
    """
    def __init__(self):
        # 创建Cerebro对象时尝试设置exactbars参数
        try:
            self.cerebro = bt.Cerebro(exactbars=False)
        except TypeError:
            # 如果exactbars参数不被支持，使用默认构造函数
            self.cerebro = bt.Cerebro()
        self.results = None
        self.data_cache = {}  # 数据缓存，避免重复获取相同数据
    
    def add_strategy(self, strategy_class, **kwargs):
        """添加策略"""
        self.cerebro.addstrategy(strategy_class, **kwargs)
    
    def add_data(self, stock_codes, start_date, end_date, count=100):
        """添加股票数据 - 优化版本，使用缓存避免重复获取"""
        # 生成缓存键
        cache_key = f"{'_'.join(stock_codes)}_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}"
        
        # 检查缓存
        if cache_key in self.data_cache:
            logger.info(f"使用缓存数据: {cache_key}")
            for data in self.data_cache[cache_key]:
                self.cerebro.adddata(data)
            return
            
        added_data = []
        
        for code in stock_codes:
            try:
                # 获取股票数据 - 使用akshare直接获取
                if HAS_LOCAL_MODULES:
                    df = get_stock_data(code, count=count, frequency='1d', 
                                       end_date=end_date.strftime('%Y%m%d'))
                else:
                    # 使用akshare直接获取数据
                    df = ak.stock_zh_a_hist(symbol=code, period="daily", 
                                           start_date=start_date.strftime('%Y%m%d'),
                                           end_date=end_date.strftime('%Y%m%d'), 
                                           adjust="hfq")
                    # 重命名列以匹配backtrader格式
                    df = df.rename(columns={
                        '日期': 'date',
                        '开盘': 'open', 
                        '收盘': 'close',
                        '最高': 'high',
                        '最低': 'low',
                        '成交量': 'volume'
                    })
                
                if not df.empty:
                    # 处理数据格式
                    df = self._prepare_data(df, code)
                    data = bt.feeds.PandasData(dataname=df, fromdate=start_date, todate=end_date)
                    self.cerebro.adddata(data, name=code)
                    added_data.append(data)
                    logger.info(f"成功添加股票数据: {code}")
                
            except Exception as e:
                logger.error(f"添加股票数据 {code} 失败: {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        # 缓存数据
        self.data_cache[cache_key] = added_data
    
    def _prepare_data(self, df, code):
        """准备数据格式"""
        df = df.copy()
        
        # 处理akshare数据格式
        if '日期' in df.columns:
            df = df.rename(columns={
                '日期': 'date',
                '开盘': 'open', 
                '收盘': 'close',
                '最高': 'high',
                '最低': 'low',
                '成交量': 'volume'
            })
        # Ashare返回的数据列名为'time','open','close','high','low','volume'
        elif 'time' in df.columns:
            df = df.rename(columns={'time': 'date'})
        elif 'day' in df.columns:
            df = df.rename(columns={'day': 'date'})
        
        # 确保有date列
        if 'date' not in df.columns and not df.empty:
            df['date'] = df.index
        
        # 设置日期索引
        df.index = pd.to_datetime(df['date'])
        
        # 只保留需要的列
        required_cols = ['date', 'open', 'close', 'high', 'low', 'volume']
        df = df[required_cols] if all(col in df.columns for col in required_cols) else df
        
        return df
    
    def set_cash(self, cash):
        """设置初始资金"""
        self.cerebro.broker.setcash(cash)
    
    def set_commission(self, commission):
        """设置佣金"""
        self.cerebro.broker.setcommission(commission=commission)
    
    def run(self):
        """运行回测"""
        logger.info("开始回测...")
        self.results = self.cerebro.run()
        return self.results
    
    def get_results(self):
        """获取回测结果"""
        if self.results:
            return self.results[0] if len(self.results) > 0 else None
        return None
    
    def analyze_results(self):
        """分析回测结果"""
        if not self.results or len(self.results) == 0:
            return None
        
        strat = self.get_results()
        if strat is None:
            return None
        
        # 计算回测指标
        start_value = self.cerebro.broker.startingcash
        end_value = self.cerebro.broker.getvalue()
        total_return = (end_value - start_value) / start_value
        
        # 获取交易记录
        trades = []
        for analyzer in self.cerebro.analyzers:
            if hasattr(analyzer, 'get_analysis'):
                trades.append(analyzer.get_analysis())
        
        return {
            'start_value': start_value,
            'end_value': end_value,
            'total_return': total_return,
            'trades': trades
        }
    
    def plot(self):
        """绘制回测结果"""
        try:
            # 简化绘图逻辑，避免复杂的错误处理
            if not self.results or len(self.results) == 0:
                logger.warning("没有回测结果可供绘图")
                return
                
            # 尝试简单的绘图
            self.cerebro.plot()
            logger.info("绘图完成")
            
        except Exception as e:
            logger.warning(f"绘图功能出现异常: {e}")
            print("回测完成，但绘图功能暂时不可用")
            # 不尝试自定义绘图，避免更多错误

def run_backtest(strategy_name="ma_breakout", initial_cash=1000000, 
                start_date=datetime(2025, 1, 1), end_date=datetime(2025, 9, 19),
                test_stocks=None, use_screening=True, max_screening_stocks=100, max_holding_stocks=10):
    """
    运行完整的回测流程
    
    Args:
        strategy_name: 策略名称
        initial_cash: 初始资金
        start_date: 开始日期
        end_date: 结束日期
        test_stocks: 测试股票列表，如果为None则使用筛选策略
        use_screening: 是否使用筛选策略选择初始股票池
        max_screening_stocks: 筛选股票数量（需要计算指标的股票数量）
        max_holding_stocks: 最大持仓股票数量（从符合条件的股票中随机选择的数量）
    """
    # 创建回测引擎
    engine = BacktestEngine()
    
    # 确定初始股票池
    if test_stocks is None and use_screening and HAS_LOCAL_MODULES:
        # 使用筛选策略获取初始股票池
        logger.info(f"使用筛选策略 '{strategy_name}' 选择初始股票池...")
        try:
            # 使用回测开始日期作为筛选结束日期
            screening_end_date = start_date.strftime('%Y%m%d')
            results = screen_stocks(
                strategy_name=strategy_name,
                count=60,  # 使用足够的历史数据
                frequency='1d',
                end_date=screening_end_date,
                max_stocks=max_screening_stocks,  # 使用筛选股票数量参数
                output_file=None
            )
            
            if not results.empty:
                # 从符合条件的股票中随机选择 max_holding_stocks 只股票
                all_qualified_stocks = results['代码'].tolist()
                if len(all_qualified_stocks) > max_holding_stocks:
                    # 随机选择 max_holding_stocks 只股票
                    import random
                    test_stocks = random.sample(all_qualified_stocks, max_holding_stocks)
                    logger.info(f"筛选出 {len(all_qualified_stocks)} 只符合条件的股票，随机选择 {len(test_stocks)} 只: {test_stocks}")
                else:
                    test_stocks = all_qualified_stocks
                    logger.info(f"筛选策略选择出 {len(test_stocks)} 只股票: {test_stocks}")
            else:
                logger.warning("筛选策略未找到符合条件的股票，保持股票池为空")
                test_stocks = []  # 保持股票池为空
                
        except Exception as e:
            logger.error(f"筛选策略执行失败: {e}，保持股票池为空")
            test_stocks = []  # 保持股票池为空
    elif test_stocks is None:
        # 不使用筛选策略，使用默认股票池
        test_stocks = ['000001', '000002', '000063', '000858', '600036']
    
    logger.info(f"初始股票池: {test_stocks}")
    
    # 添加数据
    engine.add_data(test_stocks, start_date, end_date, count=200)
    
    # 设置资金和佣金
    engine.set_cash(initial_cash)
    engine.set_commission(0.002)
    
    # 添加策略
    engine.add_strategy(
        MultiStockStrategy,
        strategy_name=strategy_name,
        rebalance_frequency=30,  # 每月重新筛选
        max_stocks=max_holding_stocks,  # 使用最大持仓股票数量
        position_size=0.2,
        stop_loss=0.08,
        take_profit=0.15
    )
    
    # 运行回测
    results = engine.run()
    
    # 分析结果
    analysis = engine.analyze_results()
    
    if analysis:
        print(f"\n=== 回测结果 ===")
        print(f"初始资金: {analysis['start_value']:,.2f}")
        print(f"最终资金: {analysis['end_value']:,.2f}")
        print(f"总收益率: {analysis['total_return']:.2%}")
        print(f"策略名称: {strategy_name}")
        print(f"测试股票: {test_stocks}")
    
    # 绘制图表
    engine.plot()
    
    return analysis

if __name__ == "__main__":
    # 测试不同的回测模式
    print("=== 回测系统测试 ===")
    
    # 测试1: 使用筛选策略选择初始股票池
    print("\n1. 测试筛选策略选择初始股票池...")
    analysis1 = run_backtest(
        strategy_name="ma_breakout",
        initial_cash=100000,
        start_date=datetime(2024, 1, 1),
        end_date=datetime(2025, 9, 25),
        test_stocks=None,  # 让系统自动选择股票
        use_screening=True,
        max_screening_stocks=4900,  # 筛选100只股票计算指标
        max_holding_stocks=3       # 随机选择5只股票持有
    )
    
    # # 测试2: 使用指定股票池（传统方式）
    # print("\n2. 测试指定股票池...")
    # analysis2 = run_backtest(
    #     strategy_name="ma_breakout",
    #     initial_cash=100000,
    #     start_date=datetime(2025, 1, 1),
    #     end_date=datetime(2025, 9, 19),
    #     test_stocks=['000001', '000002'],  # 指定股票
    #     use_screening=False
    # )
    
    # # 测试3: 使用不同策略的筛选
    # print("\n3. 测试MACD策略筛选...")
    # analysis3 = run_backtest(
    #     strategy_name="macd_cross",
    #     initial_cash=100000,
    #     start_date=datetime(2025, 1, 1),
    #     end_date=datetime(2025, 9, 19),
    #     test_stocks=None,
    #     use_screening=True,
    #     max_initial_stocks=3
    # )
    
    print("\n=== 回测测试完成 ===")
    
    # 汇总结果
    results = [analysis1] #, analysis2, analysis3
    for i, analysis in enumerate(results, 1):
        if analysis:
            print(f"测试{i} - 总收益率: {analysis['total_return']:.2%}")
        else:
            print(f"测试{i} - 回测失败")
