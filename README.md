# A股选股辅助决策系统

基于技术指标的 A 股股票智能筛选与可视化分析工具。支持多策略筛选、逐笔成交分析、回测验证，以及通过 Streamlit 进行交互式数据可视化。

## 功能特性

- **多策略筛选**：均线突破、MACD 金叉、RSI 超卖等预定义策略
- **逐笔成交分析**：实时/历史逐笔数据可视化，买卖力量对比（集成 tick 级别数据功能）
- **技术指标丰富**：MA、MACD、KDJ、RSI、布林带等 20+ 种指标
- **可视化分析**：交互式 K 线图、技术指标图表、散点图、柱状图
- **回测引擎**：基于 Backtrader 的多股票回测系统
- **实时数据**：通过腾讯/新浪财经 API 获取实时行情

## 功能页面预览
**股票筛选**
<img width="1897" height="910" alt="image" src="https://github.com/user-attachments/assets/e13f0d14-874b-42ff-89a9-33b6a50b3a4a" />

**逐笔成交**
<img width="1911" height="890" alt="image" src="https://github.com/user-attachments/assets/c0789af5-7460-498c-9580-7b9315a912ec" />

## 项目结构

```
.
├── app.py                  # Streamlit 可视化应用入口
├── main.py                 # 命令行筛选入口
├── initialize.py           # 数据获取与初始化
├── calculate.py            # 技术指标计算
├── condition.py            # 筛选条件定义
├── strategy.py             # 策略组合定义
├── filter.py               # 通用筛选引擎
├── backtest.py             # 回测引擎
├── requirements.txt        # Python 依赖
├── libs/                   # 第三方开源库
│   ├── Ashare.py           # A股行情数据 API (mpquant/Ashare)
│   └── MyTT.py             # 技术指标库 (mpquant/MyTT)
├── tests/                  # 测试与示例脚本
│   ├── Demo1.py            # Ashare 基础用法示例
│   ├── Demo2.py            # Ashare + MyTT 联合使用示例
│   ├── demo_screening.py   # 筛选回测演示
│   └── ...
├── docs/                   # 文档
│   └── 使用说明.md          # 详细使用说明
└── data/                   # 数据目录
    ├── tick_data/          # 逐笔成交历史数据
    │   └── *_tick_data.xlsx
    └── ...
```

## 快速开始

### 环境要求

- Python 3.8+
- pip

### 安装依赖

```bash
git clone https://github.com/Venestiteration/A-Share-Data-Visualization.git
cd A-Share-Data-Visualization
pip install -r requirements.txt
```

### 启动 Web 应用

```bash
streamlit run app.py
```

浏览器会自动打开 `http://localhost:8501`，即可使用可视化界面。

### 命令行筛选

```bash
python main.py
```

## 可用策略

| 策略 | 说明 | 条件 |
|------|------|------|
| `ma_breakout` | 均线突破 | 均线多头排列 + 均线向上 |
| `macd_cross` | MACD 金叉 | MACD 金叉 + 价格在 20 日均线上 |
| `rsi_oversold` | RSI 超卖 | RSI < 30 + 价格在 60 日均线下 |

## 技术指标

支持的技术指标（基于 [MyTT](https://github.com/mpquant/MyTT)）：

- **趋势类**：MA（移动均线）、EMA、SMA、MACD、DMI、TRIX
- **震荡类**：RSI、KDJ、WR（威廉指标）、CCI、BIAS
- **波动类**：BOLL（布林带）、ATR、VR
- **其他**：PSY、BRAR、MTM、ROC、DPO、EMV

## 致谢

- [Ashare](https://github.com/mpquant/Ashare) - A股实时行情数据 API
- [MyTT](https://github.com/mpquant/MyTT) - 通达信/同花顺麦语言指标 Python 实现
- [akshare](https://github.com/akfamily/akshare) - A股数据接口
- [backtrader](https://github.com/mementum/backtrader) - 回测框架

## 免责声明

本工具仅供学习和研究使用，不构成任何投资建议。股市有风险，投资需谨慎。

