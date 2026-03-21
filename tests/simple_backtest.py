import backtrader as bt
import akshare as ak
import pandas as pd
from datetime import datetime

# 创建一个简单的单股票回测演示
print("开始简单回测演示...")

# 获取数据
df = ak.stock_zh_a_hist(symbol='000001', period="daily", 
                       start_date='20230101',
                       end_date='20230630', 
                       adjust="hfq")

# 准备数据格式
df = df.rename(columns={
    '日期': 'date',
    '开盘': 'open', 
    '收盘': 'close',
    '最高': 'high',
    '最低': 'low',
    '成交量': 'volume'
})

# 设置日期索引
df.index = pd.to_datetime(df['date'])
df = df[['date', 'open', 'close', 'high', 'low', 'volume']]

print(f"数据形状: {df.shape}")
print(f"数据列名: {df.columns.tolist()}")

# 创建回测引擎 - 尝试设置exactbars参数
try:
    cerebro = bt.Cerebro(exactbars=False)
except TypeError:
    # 如果exactbars参数不被支持，使用默认构造函数
    cerebro = bt.Cerebro()

# 添加数据
data = bt.feeds.PandasData(
    dataname=df,
    fromdate=datetime(2023, 1, 1),
    todate=datetime(2023, 6, 30)
)

cerebro.adddata(data, name='000001')

# 设置初始资金
cerebro.broker.setcash(100000.0)

# 设置佣金
cerebro.broker.setcommission(commission=0.002)

# 添加简单策略
class TestStrategy(bt.Strategy):
    def __init__(self):
        self.sma = bt.indicators.SimpleMovingAverage(self.data.close, period=20)
        
    def next(self):
        if not self.position:
            if self.data.close[0] > self.sma[0]:
                self.buy(size=100)
        else:
            if self.data.close[0] < self.sma[0]:
                self.sell(size=100)

cerebro.addstrategy(TestStrategy)

# 运行回测
print("运行回测...")
results = cerebro.run()

# 分析结果
start_value = cerebro.broker.startingcash
end_value = cerebro.broker.getvalue()
total_return = (end_value - start_value) / start_value

print(f"\n=== 回测结果 ===")
print(f"初始资金: {start_value:,.2f}")
print(f"最终资金: {end_value:,.2f}")
print(f"总收益率: {total_return:.2%}")

# 尝试绘图
try:
    # 尝试正常绘图
    cerebro.plot(style='candlestick')
except AttributeError as e:
    if '_exactbars' in str(e):
        # 处理 _exactbars 属性错误 - 尝试替代绘图方法
        print("检测到 _exactbars 属性错误，尝试替代绘图方法")
        try:
            # 尝试不使用 style 参数
            cerebro.plot()
        except Exception as inner_e:
            print(f"替代绘图方法也失败: {inner_e}")
            print("回测完成，但绘图功能出现异常，请检查backtrader版本兼容性")
    else:
        print(f"绘图失败: {e}")
        print("回测完成！")
except Exception as e:
    print(f"绘图失败: {e}")
    print("回测完成！")
