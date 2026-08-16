# A-Share-Data-Visualization

> A 股选股辅助决策、技术指标分析、逐笔成交可视化与回测工具。/ A-share screening, technical-analysis, tick-visualization, and backtesting toolkit.

仓库：<https://github.com/Venestiteration/A-Share-Data-Visualization>

## 中文说明

### 项目简介

项目提供 Streamlit Web UI 和 CLI：从 AkShare 获取股票列表，用腾讯/新浪行情接口取得 OHLCV，集中计算均线、MACD、KDJ、RSI、BOLL、成交量等指标，再按策略条件筛选股票；同时支持逐笔成交图表、CSV/XLSX 导出和 Backtrader 回测。

### 核心流程

```text
AkShare 股票列表
  -> 腾讯行情 / 新浪 fallback
  -> calculate.py 技术指标
  -> strategy.py + condition.py 筛选
  -> Streamlit 图表 / CSV / XLSX
  -> Backtrader 回测与结果分析
```

内置策略当前以源码为准：

- `ma_breakout`：MA10/20/60 多头排列与向上条件。
- `macd_cross`：MACD 金叉并站上 MA20。
- `rsi_oversold`：RSI<30 且低于 MA60。

### 页面与目录

```text
app.py                  Streamlit 筛选、个股分析、逐笔成交三页
main.py                 CLI 批量筛选
initialize.py           股票列表与代码处理
calculate.py            技术指标
condition.py/strategy.py 条件与策略
filter.py               筛选与导出
backtest.py             Backtrader 回测
libs/Ashare.py/MyTT.py  行情和指标辅助库
data/tick_data/         外部提供的逐笔数据目录
tests/                  示例、调试与回测脚本
```

### 快速开始

要求：Python 3.8+。项目默认需要联网访问 AkShare、腾讯或新浪行情接口；仓库不提供行情数据库，也不提供 `data/tick_data` 下的示例文件。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

CLI：

```bash
python main.py
python backtest.py
```

逐笔成交页需要自行准备 `data/tick_data/{code}_tick_data.xlsx`：每个交易日一个 sheet，至少包含时间、价格、成交量和买卖方向字段。无样例数据时可以先使用筛选和个股分析页面。

可离线检查源码语法：

```bash
python -m compileall -q app.py backtest.py calculate.py condition.py filter.py initialize.py strategy.py libs tests
```

### 回测与限制

- Backtrader 支持佣金、仓位、止损、止盈和定期筛选参数；结果只反映给定数据与参数，不构成实盘结论。
- 行情接口使用 HTTP，部分请求没有 timeout；外部接口限流或字段变化会导致空表。
- `filter.py` 对空数据最多重试 2 次，默认间隔 2 秒；行情服务限流时仍可能得到空表，应先用小股票池验证。
- `strategy.py` 中 MA breakout 的价格/放量条件被注释，和旧文档描述不完全一致；回测 rebalance 也只记录目标代码，未动态增删数据源。
- `tests/` 主要是示例/调试脚本，部分测试需要联网行情，不等同于完整 pytest 套件。
- 仅用于学习研究，不构成投资建议。

### STAR 项目介绍

- **问题背景**：A 股行情、指标和逐笔数据分散，人工筛选难以复用且缺少回测入口。
- **任务目标**：把多源行情、组合条件、交互图表和策略回测放进一个可运行工具。
- **关键行动**：封装腾讯/新浪 fallback，集中计算指标，提供三类筛选策略、逐笔成交图和 Backtrader 参数化回测。
- **结果沉淀**：形成 Streamlit/CLI 双入口与 CSV/XLSX 导出；数据质量、限流和回测偏差仍需使用者自行评估。

## English

### Overview

This project provides a Streamlit UI and CLI for A-share screening, indicator analysis, tick visualization, and Backtrader experiments. It retrieves stock lists through AkShare, uses Tencent/Sina market-data fallbacks, computes common indicators, applies composable strategies, and exports results to CSV/XLSX.

### Current strategies

- `ma_breakout`: bullish MA10/20/60 arrangement with upward conditions.
- `macd_cross`: MACD golden cross and price above MA20.
- `rsi_oversold`: RSI below 30 and below MA60.

The app includes screening, single-stock analysis, and tick pages. Historical tick files use `data/tick_data/{code}_tick_data.xlsx` with one date per sheet; no market data is bundled.

### Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
python main.py
python backtest.py
```

Backtests expose commission, position, stop-loss, take-profit, and screening parameters. Treat outputs as data-dependent research, not live performance.

### Limitations

Public HTTP APIs may rate-limit or change fields; some requests lack timeouts. Screening now retries empty responses briefly, but a data outage still produces an incomplete result. The current MA strategy differs from older documentation, and rebalance does not dynamically attach or remove Cerebro feeds. Tests are mostly network-dependent scripts rather than a complete pytest suite. Review data bias before drawing conclusions.

### STAR summary

- **Situation**: A-share market data and technical signals are fragmented across tools.
- **Task**: Combine multi-source data, composable screening, interactive ticks, and backtesting.
- **Action**: Added API fallback, centralized indicators, strategy conditions, Streamlit pages, exports, and Backtrader controls.
- **Result**: A runnable research toolkit with CLI/UI entry points and explicit data, rate-limit, and backtest boundaries.

## License

MIT License. See the repository’s `LICENSE` file for the complete terms.
