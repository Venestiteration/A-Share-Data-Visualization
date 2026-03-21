# -*- coding: utf-8 -*-
"""
A股选股辅助决策系统 - Streamlit 可视化界面
基于技术指标的股票筛选与可视化分析 + 逐笔成交分析
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time
import logging
import os

# 页面配置
st.set_page_config(
    page_title="A股选股辅助决策系统",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 抑制第三方库的日志输出
logging.getLogger("matplotlib").setLevel(logging.WARNING)

# ========== 导入项目模块 ==========
from initialize import get_stock_list, get_stock_data, correct_stock_code
from calculate import calculate_technical_indicators
from condition import *
from strategy import SCREENING_STRATEGIES
from filter import screen_stocks

# datetime 必须在 condition 导入之后，因为 condition -> Ashare 中
# `import datetime` 会将 datetime 模块注入当前命名空间，覆盖 datetime 类
from datetime import datetime

# 逐笔成交分析模块
import akshare as ak

# ========== 样式定义 ==========
st.markdown("""
<style>
    .block-container { padding-top: 2rem; }
    div[data-testid="stMetric"] { background-color: #f0f2f6; border-radius: 8px; padding: 10px; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
</style>
""", unsafe_allow_html=True)

# ========== 数据路径 ==========
TICK_DATA_DIR = os.path.join(os.path.dirname(__file__), "data", "tick_data")


# ========== 辅助函数 ==========

@st.cache_data(ttl=3600)
def load_stock_list():
    """获取股票列表（缓存1小时）"""
    try:
        return get_stock_list()
    except Exception as e:
        st.error(f"获取股票列表失败: {e}")
        return pd.DataFrame(columns=['code', 'name'])


@st.cache_data(ttl=300)
def fetch_stock_data(code, count=120, frequency='1d', end_date=None):
    """获取单只股票数据（缓存5分钟）"""
    try:
        ts_code = correct_stock_code(code)
        if ts_code is None:
            return pd.DataFrame()
        df = get_stock_data(code, count, frequency, end_date)
        if not df.empty:
            df = calculate_technical_indicators(df)
        return df
    except Exception as e:
        st.warning(f"获取 {code} 数据失败: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=600)
def run_screening(strategy_name, count, end_date, max_stocks):
    """执行股票筛选（缓存10分钟）"""
    try:
        results = screen_stocks(
            strategy_name=strategy_name,
            count=count,
            frequency='1d',
            end_date=end_date,
            max_stocks=max_stocks,
            output_file=None
        )
        return results
    except Exception as e:
        st.error(f"筛选执行失败: {e}")
        return pd.DataFrame()


# ========== 逐笔成交 - 数据函数 ==========

def get_available_tick_stocks():
    """获取本地已有的逐笔数据股票列表"""
    if not os.path.exists(TICK_DATA_DIR):
        return []
    files = [f.replace("_tick_data.xlsx", "") for f in os.listdir(TICK_DATA_DIR)
             if f.endswith("_tick_data.xlsx")]
    return sorted(files)


def get_available_dates(code):
    """获取某只股票可用的历史日期列表"""
    import openpyxl
    file_path = os.path.join(TICK_DATA_DIR, f"{code}_tick_data.xlsx")
    if not os.path.exists(file_path):
        return []
    try:
        wb = openpyxl.load_workbook(file_path, read_only=True)
        dates = [name for name in wb.sheetnames if name.replace("-", "").isdigit()]
        wb.close()
        return sorted(dates)
    except Exception:
        return []


def fetch_realtime_tick(code):
    """获取实时逐笔成交数据"""
    try:
        df = ak.stock_zh_a_tick_tx_js(symbol=code)
        if df is not None and not df.empty:
            return df
    except Exception:
        pass
    return pd.DataFrame()


def load_history_tick(code, dates):
    """从本地 xlsx 加载多日历史逐笔数据"""
    df_list = []
    for date in dates:
        file_path = os.path.join(TICK_DATA_DIR, f"{code}_tick_data.xlsx")
        try:
            df = pd.read_excel(file_path, sheet_name=date)
            df['日期'] = date
            df_list.append(df)
        except Exception:
            continue
    if not df_list:
        return pd.DataFrame()
    return pd.concat(df_list, ignore_index=True)


def process_tick_data(df, is_multi_day=False):
    """
    处理逐笔数据：过滤非交易时间，构造时间索引
    is_multi_day=True 时构造跨日连续交易索引
    """
    if df.empty:
        return df

    df = df.copy()

    # 确保成交时间为字符串
    df['成交时间'] = df['成交时间'].astype(str).str.strip()

    if is_multi_day and '日期' in df.columns:
        df['datetime'] = pd.to_datetime(df['日期'] + " " + df['成交时间'])
    else:
        today_str = datetime.now().strftime('%Y-%m-%d')
        df['datetime'] = pd.to_datetime(today_str + " " + df['成交时间'])

    # 过滤非交易时间
    time_str = df['datetime'].dt.strftime('%H:%M')
    mask = ((time_str >= '09:30') & (time_str <= '11:30')) | \
           ((time_str >= '13:00') & (time_str <= '15:00'))
    df = df[mask].copy()

    # 排序
    df = df.sort_values('datetime').reset_index(drop=True)

    # 构造连续交易索引
    def intraday_index(dt):
        t = dt.strftime('%H:%M')
        if '09:30' <= t <= '11:30':
            return (dt.hour * 60 + dt.minute) - (9 * 60 + 30)
        elif '13:00' <= t <= '15:00':
            return 120 + (dt.hour * 60 + dt.minute - 13 * 60)
        return np.nan

    if is_multi_day and '日期' in df.columns:
        df['intra_index'] = df['datetime'].apply(intraday_index)
        day_offsets = {}
        offset = 0
        for d in sorted(df['日期'].unique()):
            day_offsets[d] = offset
            offset += 240
        df['trade_index'] = df.apply(
            lambda row: row['intra_index'] + day_offsets.get(row['日期'], 0), axis=1
        )
        # 构造显示用时间标签
        df['display_time'] = df.apply(
            lambda row: f"{row['日期'][5:]} {row['datetime'].strftime('%H:%M')}", axis=1
        )
    else:
        df['trade_index'] = df['datetime'].dt.hour * 60 + df['datetime'].dt.minute
        df['display_time'] = df['datetime'].dt.strftime('%H:%M:%S')

    return df


# ========== 逐笔成交 - 可视化函数 ==========

def create_tick_scatter_plot(df, is_multi_day=False):
    """创建逐笔成交散点图（Plotly 交互版）"""
    if df.empty:
        return go.Figure()

    sell = df[df['性质'] == '卖盘']
    buy = df[df['性质'] == '买盘']

    # 散点大小缩放：使中位数成交量映射到约10px
    median_vol = df['成交量'].median()
    scale = max(median_vol / 10, 1)

    fig = go.Figure()

    # 卖盘 - 绿色
    if not sell.empty:
        fig.add_trace(go.Scatter(
            x=sell['trade_index'], y=sell['成交价格'],
            mode='markers', name='卖盘',
            marker=dict(
                size=np.clip(sell['成交量'] / scale, 2, 40),
                color='#22c55e', opacity=0.5,
                line=dict(width=0.5, color='#16a34a')
            ),
            text=[f"成交量: {v:.0f}" for v in sell['成交量']],
            hovertemplate='%{text}<br>价格: ¥%{y:.2f}<extra>卖盘</extra>',
            customdata=sell['display_time']
        ))

    # 买盘 - 红色
    if not buy.empty:
        fig.add_trace(go.Scatter(
            x=buy['trade_index'], y=buy['成交价格'],
            mode='markers', name='买盘',
            marker=dict(
                size=np.clip(buy['成交量'] / scale, 2, 40),
                color='#ef4444', opacity=0.5,
                line=dict(width=0.5, color='#dc2626')
            ),
            text=[f"成交量: {v:.0f}" for v in buy['成交量']],
            hovertemplate='%{text}<br>价格: ¥%{y:.2f}<extra>买盘</extra>',
            customdata=buy['display_time']
        ))

    # 价格均价线
    avg_price = df['成交价格'].mean()
    fig.add_hline(y=avg_price, line_dash="dash", line_color="#6b7280",
                  annotation_text=f"均价 ¥{avg_price:.2f}")

    # X轴刻度
    if is_multi_day and '日期' in df.columns:
        xticks, xlabels = [], []
        for d in sorted(df['日期'].unique()):
            for t in ["09:30", "11:30", "13:00", "15:00"]:
                real_dt = pd.to_datetime(f"{d} {t}")
                t_str = real_dt.strftime('%H:%M')
                if '09:30' <= t_str <= '11:30':
                    idx = (real_dt.hour * 60 + real_dt.minute) - (9 * 60 + 30)
                elif '13:00' <= t_str <= '15:00':
                    idx = 120 + (real_dt.hour * 60 + real_dt.minute - 13 * 60)
                else:
                    continue
                # 找到该日期的offset
                day_sorted = sorted(df['日期'].unique())
                day_idx = day_sorted.index(d) if d in day_sorted else 0
                xticks.append(idx + day_idx * 240)
                xlabels.append(f"{d[5:]} {t}")
        fig.update_xaxes(tickvals=xticks, ticktext=xlabels, tickangle=45)
    else:
        # 单日模式：显示时间刻度
        xticks = [0, 30, 60, 90, 120, 150, 180, 210, 240]
        xlabels = ["09:30", "10:00", "10:30", "11:00", "11:30", "13:00", "13:30", "14:00", "14:30"]
        # 去掉超出范围的刻度
        max_idx = df['trade_index'].max() if not df.empty else 240
        valid_ticks, valid_labels = [], []
        for t, l in zip(xticks, xlabels):
            if t <= max_idx:
                valid_ticks.append(t)
                valid_labels.append(l)
        fig.update_xaxes(tickvals=valid_ticks, ticktext=valid_labels)

    fig.update_layout(
        height=550,
        template="plotly_white",
        hovermode='closest',
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=60, r=30, t=40, b=60),
        xaxis_title="交易时间",
        yaxis_title="成交价格 (¥)",
    )

    return fig


def create_volume_bar_chart(df, is_multi_day=False):
    """创建分时段买卖成交量对比柱状图"""
    if df.empty:
        return go.Figure()

    if is_multi_day and '日期' in df.columns:
        # 按天+上午/下午分组
        df['时段'] = df['datetime'].dt.hour.apply(lambda h: '上午' if h < 12 else '下午')
        grouped = df.groupby(['日期', '时段'])
    else:
        # 单日：按30分钟分组
        def time_group(t):
            idx = t.hour * 60 + t.minute
            if idx < 660:
                return '09:30-10:00'
            elif idx < 690:
                return '10:00-10:30'
            elif idx < 720:
                return '10:30-11:00'
            elif idx < 750:
                return '11:00-11:30'
            elif idx < 810:
                return '13:00-13:30'
            elif idx < 840:
                return '13:30-14:00'
            elif idx < 870:
                return '14:00-14:30'
            else:
                return '14:30-15:00'
        df['时段'] = df['datetime'].apply(time_group)
        grouped = df.groupby('时段')

    buy_vol = grouped.apply(lambda x: x[x['性质'] == '买盘']['成交量'].sum() if len(x[x['性质'] == '买盘']) > 0 else 0)
    sell_vol = grouped.apply(lambda x: x[x['性质'] == '卖盘']['成交量'].sum() if len(x[x['性质'] == '卖盘']) > 0 else 0)

    if is_multi_day:
        labels = [f"{d[5:]} {t}" for d, t in buy_vol.index]
    else:
        # 保持时间顺序
        time_order = ['09:30-10:00', '10:00-10:30', '10:30-11:00', '11:00-11:30',
                      '13:00-13:30', '13:30-14:00', '14:00-14:30', '14:30-15:00']
        labels = [t for t in time_order if t in buy_vol.index]
        buy_vol = buy_vol.reindex(time_order).dropna()
        sell_vol = sell_vol.reindex(time_order).dropna()

    fig = go.Figure()
    fig.add_trace(go.Bar(name='买盘', x=labels, y=buy_vol.values,
                         marker_color='#ef4444', opacity=0.8))
    fig.add_trace(go.Bar(name='卖盘', x=labels, y=sell_vol.values,
                         marker_color='#22c55e', opacity=0.8))

    fig.update_layout(
        height=350,
        barmode='group',
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=60, r=30, t=30, b=60),
        xaxis_title="时间段",
        yaxis_title="成交量",
        xaxis_tickangle=45 if is_multi_day else 0
    )

    return fig


def create_price_distribution_chart(df):
    """创建成交价格分布直方图"""
    if df.empty:
        return go.Figure()

    sell = df[df['性质'] == '卖盘']['成交价格']
    buy = df[df['性质'] == '买盘']['成交价格']

    fig = go.Figure()
    if not buy.empty:
        fig.add_trace(go.Histogram(
            x=buy, name='买盘', opacity=0.6,
            marker_color='#ef4444', nbinsx=30
        ))
    if not sell.empty:
        fig.add_trace(go.Histogram(
            x=sell, name='卖盘', opacity=0.6,
            marker_color='#22c55e', nbinsx=30
        ))

    fig.update_layout(
        height=350,
        barmode='overlay',
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=60, r=30, t=30, b=30),
        xaxis_title="成交价格 (¥)",
        yaxis_title="成交笔数",
        bargap=0.05
    )

    return fig


def show_tick_metrics(df):
    """显示逐笔成交关键指标"""
    if df.empty:
        return

    total_vol = df['成交量'].sum()
    buy_df = df[df['性质'] == '买盘']
    sell_df = df[df['性质'] == '卖盘']
    buy_vol = buy_df['成交量'].sum() if not buy_df.empty else 0
    sell_vol = sell_df['成交量'].sum() if not sell_df.empty else 0
    buy_ratio = buy_vol / total_vol * 100 if total_vol > 0 else 0

    # 大单统计（成交量大前10%）
    vol_threshold = df['成交量'].quantile(0.9)
    big_orders = df[df['成交量'] >= vol_threshold]
    big_buy = len(big_orders[big_orders['性质'] == '买盘'])
    big_sell = len(big_orders[big_orders['性质'] == '卖盘'])

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("总成交笔数", f"{len(df):,}")
    with col2:
        st.metric("总成交量", f"{total_vol:,.0f}")
    with col3:
        st.metric("买盘占比", f"{buy_ratio:.1f}%",
                  "偏多" if buy_ratio > 55 else "偏空" if buy_ratio < 45 else "均衡")
    with col4:
        st.metric("均价", f"¥{df['成交价格'].mean():.2f}")
    with col5:
        st.metric("大单买卖比", f"{big_buy}:{big_sell}",
                  "买方强" if big_buy > big_sell else "卖方强" if big_sell > big_buy else "均衡")


# ========== K线与技术指标图表 ==========

def create_kline_chart(df, title="K线图"):
    """创建交互式 K 线图"""
    if df.empty:
        return go.Figure()

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True,
        vertical_spacing=0.08,
        row_heights=[0.7, 0.3],
        subplot_titles=(title, "成交量")
    )

    # K线
    fig.add_trace(go.Candlestick(
        x=df.index,
        open=df['open'], high=df['high'],
        low=df['low'], close=df['close'],
        name="K线",
        increasing_line_color='#ef4444',
        decreasing_line_color='#22c55e',
        increasing_fillcolor='#ef4444',
        decreasing_fillcolor='#22c55e',
    ), row=1, col=1)

    # 均线
    ma_colors = {'MA5': '#f59e0b', 'MA10': '#3b82f6', 'MA20': '#8b5cf6', 'MA60': '#ec4899'}
    for ma_name, color in ma_colors.items():
        if ma_name in df.columns:
            fig.add_trace(go.Scatter(
                x=df.index, y=df[ma_name],
                mode='lines', name=ma_name,
                line=dict(color=color, width=1)
            ), row=1, col=1)

    # 成交量
    colors = ['#ef4444' if c >= o else '#22c55e' for c, o in zip(df['close'], df['open'])]
    fig.add_trace(go.Bar(
        x=df.index, y=df['volume'],
        name="成交量", marker_color=colors,
        opacity=0.7
    ), row=2, col=1)

    fig.update_layout(
        height=600,
        xaxis_rangeslider_visible=False,
        template="plotly_white",
        hovermode='x unified',
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=60, r=30, t=40, b=30)
    )

    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])

    return fig


def create_indicator_chart(df, indicators=['MACD', 'RSI', 'KDJ']):
    """创建技术指标图表"""
    if df.empty:
        return go.Figure()

    rows = len(indicators)
    fig = make_subplots(
        rows=rows, cols=1, shared_xaxes=True,
        vertical_spacing=0.06,
        subplot_titles=tuple(indicators)
    )

    for i, indicator in enumerate(indicators, 1):
        if indicator == 'MACD' and all(c in df.columns for c in ['MACD_DIF', 'MACD_DEA', 'MACD']):
            fig.add_trace(go.Scatter(x=df.index, y=df['MACD_DIF'], name='DIF', line=dict(color='#3b82f6', width=1.5)), row=i, col=1)
            fig.add_trace(go.Scatter(x=df.index, y=df['MACD_DEA'], name='DEA', line=dict(color='#f59e0b', width=1.5)), row=i, col=1)
            macd_colors = ['#ef4444' if v >= 0 else '#22c55e' for v in df['MACD']]
            fig.add_trace(go.Bar(x=df.index, y=df['MACD'], name='MACD', marker_color=macd_colors, opacity=0.6), row=i, col=1)

        elif indicator == 'RSI' and 'RSI' in df.columns:
            fig.add_trace(go.Scatter(x=df.index, y=df['RSI'], name='RSI', line=dict(color='#8b5cf6', width=1.5)), row=i, col=1)
            fig.add_hline(y=70, line_dash="dash", line_color="#ef4444", annotation_text="超买 70", row=i, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="#22c55e", annotation_text="超卖 30", row=i, col=1)

        elif indicator == 'KDJ' and all(c in df.columns for c in ['KDJ_K', 'KDJ_D', 'KDJ_J']):
            fig.add_trace(go.Scatter(x=df.index, y=df['KDJ_K'], name='K', line=dict(color='#3b82f6', width=1.5)), row=i, col=1)
            fig.add_trace(go.Scatter(x=df.index, y=df['KDJ_D'], name='D', line=dict(color='#f59e0b', width=1.5)), row=i, col=1)
            fig.add_trace(go.Scatter(x=df.index, y=df['KDJ_J'], name='J', line=dict(color='#8b5cf6', width=1)), row=i, col=1)

        elif indicator == 'BOLL' and all(c in df.columns for c in ['BOLL_UPPER', 'BOLL_MID', 'BOLL_LOWER']):
            fig.add_trace(go.Scatter(x=df.index, y=df['BOLL_UPPER'], name='上轨', line=dict(color='#ef4444', width=1)), row=i, col=1)
            fig.add_trace(go.Scatter(x=df.index, y=df['BOLL_MID'], name='中轨', line=dict(color='#f59e0b', width=1.5)), row=i, col=1)
            fig.add_trace(go.Scatter(x=df.index, y=df['BOLL_LOWER'], name='下轨', line=dict(color='#22c55e', width=1)), row=i, col=1)
            fig.add_trace(go.Scatter(x=df.index, y=df['close'], name='收盘价', line=dict(color='gray', width=1)), row=i, col=1)

    fig.update_layout(
        height=200 * rows,
        template="plotly_white",
        hovermode='x unified',
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=60, r=30, t=30, b=30),
        showlegend=True
    )
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])

    return fig


def show_stock_metrics(df, code, name):
    """显示股票关键指标"""
    if df.empty:
        return

    col1, col2, col3, col4, col5 = st.columns(5)
    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else latest

    price_change = latest['close'] - prev['close']
    price_change_pct = price_change / prev['close'] * 100

    with col1:
        delta_str = f"{price_change_pct:+.2f}%" if price_change_pct != 0 else "0.00%"
        st.metric("最新价", f"¥{latest['close']:.2f}", delta_str)

    with col2:
        st.metric("今日最高", f"¥{latest['high']:.2f}")

    with col3:
        st.metric("今日最低", f"¥{latest['low']:.2f}")

    with col4:
        vol_change = (latest['volume'] - df['volume'].mean()) / df['volume'].mean() * 100
        st.metric("成交量", f"{latest['volume']:,.0f}", f"{vol_change:+.1f}%")

    with col5:
        if 'RSI' in df.columns and not pd.isna(latest['RSI']):
            rsi_val = latest['RSI']
            st.metric("RSI(14)", f"{rsi_val:.1f}",
                      "超买区" if rsi_val > 70 else "超卖区" if rsi_val < 30 else "正常")
        else:
            st.metric("RSI(14)", "N/A")


# ========== 逐笔成交分析页面 ==========

def tick_analysis_page():
    """逐笔成交分析页面"""
    st.header("📊 逐笔成交分析")
    st.caption("实时/历史逐笔成交数据可视化，洞察买卖力量对比")

    # 数据源选择
    available_stocks = get_available_tick_stocks()

    col_mode, col_stock = st.columns([1, 3])
    with col_mode:
        data_mode = st.radio("数据模式", ["实时数据", "历史数据"], horizontal=True)
    with col_stock:
        if data_mode == "历史数据" and available_stocks:
            selected_tick_code = st.selectbox(
                "选择股票（本地数据）",
                options=available_stocks,
                format_func=lambda x: x,
                help="仅显示本地已保存 tick 数据的股票"
            )
        else:
            selected_tick_code = st.text_input(
                "输入股票代码（如 sz001221）",
                value="sz001221",
                help="格式：sh600xxx（沪市）/ sz000xxx/sz300xxx（深市）"
            )
            selected_tick_code = selected_tick_code.strip()

    # 历史模式：日期选择
    selected_dates = []
    is_multi_day = False
    if data_mode == "历史数据" and selected_tick_code:
        available_dates = get_available_dates(selected_tick_code)
        if available_dates:
            selected_dates = st.multiselect(
                "选择日期",
                options=available_dates,
                default=available_dates[-min(4, len(available_dates)):] if len(available_dates) > 4 else available_dates,
                help="可选择多个日期进行对比分析"
            )
            is_multi_day = len(selected_dates) > 1
            if not selected_dates:
                st.warning("请至少选择一个日期")
                return
        else:
            st.warning("该股票没有可用的历史 tick 数据")
            return

    # 获取数据
    if data_mode == "实时数据":
        if st.button("获取实时逐笔数据", type="primary", use_container_width=True):
            with st.spinner("正在获取实时逐笔数据..."):
                tick_df = fetch_realtime_tick(selected_tick_code)
        else:
            st.info("点击上方按钮获取当日实时逐笔成交数据")
            return
    else:
        with st.spinner("正在加载历史数据..."):
            tick_df = load_history_tick(selected_tick_code, selected_dates)

    if tick_df.empty:
        st.warning("未获取到数据，请检查股票代码或网络连接。")
        return

    # 处理数据
    tick_df = process_tick_data(tick_df, is_multi_day=is_multi_day)

    if tick_df.empty:
        st.warning("数据处理后为空，可能非交易时段。")
        return

    st.success(f"数据加载成功，共 **{len(tick_df):,}** 笔成交记录")

    # 关键指标
    show_tick_metrics(tick_df)

    st.divider()

    # 散点图
    st.subheader("逐笔成交散点图")
    st.caption("点的大小反映成交量，红色=买盘，绿色=卖盘，鼠标悬停查看详情")
    scatter_fig = create_tick_scatter_plot(tick_df, is_multi_day)
    st.plotly_chart(scatter_fig, use_container_width=True)

    # 买卖力量对比 + 价格分布
    st.subheader("买卖力量分析")
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.plotly_chart(
            create_volume_bar_chart(tick_df, is_multi_day),
            use_container_width=True
        )

    with chart_col2:
        st.plotly_chart(
            create_price_distribution_chart(tick_df),
            use_container_width=True
        )

    # 数据下载
    st.divider()
    csv_data = tick_df.to_csv(index=False, encoding='utf-8-sig').encode('utf-8-sig')
    st.download_button(
        label="📥 下载逐笔数据 (CSV)",
        data=csv_data,
        file_name=f"tick_{selected_tick_code}_{'_'.join(selected_dates) if selected_dates else 'realtime'}.csv",
        mime="text/csv"
    )

    # 原始数据
    with st.expander("📋 查看原始数据"):
        st.dataframe(
            tick_df[['display_time', '成交价格', '成交量', '性质']].tail(500),
            use_container_width=True,
            height=400,
            column_config={
                "display_time": "时间",
                "成交价格": st.column_config.NumberColumn("价格", format="¥%.2f"),
                "成交量": "成交量",
                "性质": "方向"
            }
        )


# ========== 主界面 ==========

def main():
    st.title("📈 A股选股辅助决策系统")
    st.caption("基于技术指标的智能股票筛选与可视化分析")

    # 侧边栏
    with st.sidebar:
        st.header("⚙️ 控制面板")

        # 功能选择
        tab_mode = st.radio(
            "选择功能",
            ["🔍 股票筛选", "📊 个股分析", "📊 逐笔成交"],
            label_visibility="collapsed"
        )

        st.divider()

        # 通用参数（仅筛选和个股分析需要）
        if tab_mode != "📊 逐笔成交":
            st.subheader("参数设置")
            end_date = st.date_input("结束日期", datetime.now())
            end_date_str = end_date.strftime('%Y%m%d')
            data_count = st.slider("历史数据天数", 30, 250, 120)
            st.divider()

        # 筛选参数
        if tab_mode == "🔍 股票筛选":
            st.subheader("筛选设置")
            strategy_options = {v['name']: k for k, v in SCREENING_STRATEGIES.items()}
            selected_strategy_name = st.selectbox(
                "选择策略",
                options=list(strategy_options.keys()),
                format_func=lambda x: x
            )
            strategy_key = strategy_options[selected_strategy_name]
            strategy_info = SCREENING_STRATEGIES[strategy_key]

            with st.expander("策略条件详情"):
                for cond_name in strategy_info['conditions'].keys():
                    st.write(f"- {cond_name}")

            max_stocks = st.number_input(
                "最大扫描股票数", 50, 5500, 200, step=50,
                help="扫描的股票数量越多，耗时越长"
            )

        # 个股分析参数
        elif tab_mode == "📊 个股分析":
            st.subheader("个股设置")
            stock_list = load_stock_list()
            if not stock_list.empty:
                stock_options = {f"{row['code']} - {row['name']}": row['code']
                                 for _, row in stock_list.iterrows()}
                selected_stock = st.selectbox(
                    "选择股票",
                    options=list(stock_options.keys()),
                    help="输入股票代码或名称搜索"
                )
                stock_code = stock_options[selected_stock]
            else:
                selected_stock = st.text_input("输入股票代码", "000001")
                stock_code = selected_stock.strip()

    # ========== 股票筛选页面 ==========
    if tab_mode == "🔍 股票筛选":
        st.header("🔍 技术指标筛选")

        if st.button("🚀 开始筛选", type="primary", use_container_width=True):
            with st.spinner(f"正在执行 {selected_strategy_name}，扫描最多 {max_stocks} 只股票..."):
                progress_bar = st.progress(0, text="初始化...")
                start_time = time.time()

                results = run_screening(strategy_key, data_count, end_date_str, max_stocks)

                elapsed = time.time() - start_time
                progress_bar.progress(1.0, text=f"筛选完成！耗时 {elapsed:.1f} 秒")

            if not results.empty:
                st.success(f"🎉 筛选完成！共找到 **{len(results)}** 只符合条件的股票（耗时 {elapsed:.1f}s）")

                st.dataframe(
                    results,
                    use_container_width=True,
                    height=max(300, len(results) * 40),
                    column_config={
                        "代码": st.column_config.TextColumn("代码", width=80),
                        "名称": st.column_config.TextColumn("名称", width=100),
                    }
                )

                csv_data = results.to_csv(index=False, encoding='utf-8-sig').encode('utf-8-sig')
                st.download_button(
                    label="📥 下载筛选结果 (CSV)",
                    data=csv_data,
                    file_name=f"筛选结果_{end_date_str}.csv",
                    mime="text/csv"
                )
            else:
                st.warning("未找到符合条件的股票，请尝试调整策略参数。")
        else:
            st.info("👆 点击上方按钮开始筛选")
            st.subheader("可用策略说明")
            cols = st.columns(3)
            for i, (key, val) in enumerate(SCREENING_STRATEGIES.items()):
                with cols[i]:
                    st.markdown(f"**{val['name']}**")
                    st.markdown(f"策略键: `{key}`")
                    for cond_name in val['conditions'].keys():
                        st.markdown(f"- {cond_name}")

    # ========== 个股分析页面 ==========
    elif tab_mode == "📊 个股分析":
        st.header("📊 个股技术分析")

        st.markdown(f"**当前分析: {selected_stock}**")

        df = fetch_stock_data(stock_code, data_count, '1d', end_date_str)

        if df.empty:
            st.warning("无法获取该股票数据，请检查股票代码或网络连接。")
        else:
            stock_name = selected_stock.split(" - ")[-1] if " - " in selected_stock else stock_code

            show_stock_metrics(df, stock_code, stock_name)

            st.divider()

            st.subheader("K线走势图")
            kline_fig = create_kline_chart(df, f"{stock_name} 日K线")
            st.plotly_chart(kline_fig, use_container_width=True)

            st.subheader("技术指标")
            indicator_cols = st.columns(4)
            selected_indicators = []
            all_indicators = ['MACD', 'RSI', 'KDJ', 'BOLL']
            for i, ind in enumerate(all_indicators):
                with indicator_cols[i]:
                    if st.checkbox(ind, value=(i < 3)):
                        selected_indicators.append(ind)

            if selected_indicators:
                ind_fig = create_indicator_chart(df, selected_indicators)
                st.plotly_chart(ind_fig, use_container_width=True)

            with st.expander("📋 查看原始数据"):
                st.dataframe(
                    df.tail(30),
                    use_container_width=True,
                    height=400
                )

    # ========== 逐笔成交分析页面 ==========
    elif tab_mode == "📊 逐笔成交":
        tick_analysis_page()


if __name__ == "__main__":
    main()
