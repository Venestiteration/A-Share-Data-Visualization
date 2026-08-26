from __future__ import annotations

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from single_stock_service import SingleStockResult, SingleStockService


# 页面配置由应用入口统一设置。



@st.cache_resource
def get_service() -> SingleStockService:
    return SingleStockService()


@st.cache_data(ttl=3600, show_spinner=False)
def load_universe() -> pd.DataFrame:
    return get_service().universe()


@st.cache_data(ttl=300, show_spinner=False)
def load_market_analysis(code: str, name: str, count: int) -> SingleStockResult:
    return get_service().market_analysis(code, name, count)


def fmt(value, digits: int = 2, suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "--"
    return f"{float(value):,.{digits}f}{suffix}"


def kline_chart(frame: pd.DataFrame, title: str) -> go.Figure:
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.72, 0.28],
    )
    fig.add_trace(
        go.Candlestick(
            x=frame.index,
            open=frame["open"],
            high=frame["high"],
            low=frame["low"],
            close=frame["close"],
            name="K线",
            increasing_line_color="#dc2626",
            decreasing_line_color="#16a34a",
        ),
        row=1,
        col=1,
    )
    colors = ["#dc2626" if close >= opening else "#16a34a" for close, opening in zip(frame["close"], frame["open"])]
    for column, color in {"MA5": "#f59e0b", "MA10": "#2563eb", "MA20": "#7c3aed", "MA60": "#db2777"}.items():
        fig.add_trace(
            go.Scatter(x=frame.index, y=frame[column], name=column, line={"color": color, "width": 1}),
            row=1,
            col=1,
        )
    fig.add_trace(go.Bar(x=frame.index, y=frame["volume"], name="成交量", marker_color=colors), row=2, col=1)
    fig.update_layout(
        title=title,
        height=620,
        template="plotly_white",
        hovermode="x unified",
        xaxis_rangeslider_visible=False,
        legend={"orientation": "h", "y": 1.03},
    )
    fig.update_xaxes(rangebreaks=[{"bounds": ["sat", "mon"]}])
    return fig


def indicator_chart(frame: pd.DataFrame, indicators: list[str]) -> go.Figure:
    fig = make_subplots(rows=len(indicators), cols=1, shared_xaxes=True, subplot_titles=indicators)
    for row, indicator in enumerate(indicators, 1):
        if indicator == "MACD":
            fig.add_trace(go.Scatter(x=frame.index, y=frame["MACD_DIF"], name="DIF"), row=row, col=1)
            fig.add_trace(go.Scatter(x=frame.index, y=frame["MACD_DEA"], name="DEA"), row=row, col=1)
            colors = ["#dc2626" if value >= 0 else "#16a34a" for value in frame["MACD"].fillna(0)]
            fig.add_trace(go.Bar(x=frame.index, y=frame["MACD"], name="MACD", marker_color=colors), row=row, col=1)
        elif indicator == "RSI":
            fig.add_trace(go.Scatter(x=frame.index, y=frame["RSI"], name="RSI(14)"), row=row, col=1)
            fig.add_hline(y=70, line_dash="dash", line_color="#dc2626", row=row, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="#16a34a", row=row, col=1)
        elif indicator == "KDJ":
            for column in ("KDJ_K", "KDJ_D", "KDJ_J"):
                fig.add_trace(go.Scatter(x=frame.index, y=frame[column], name=column), row=row, col=1)
        elif indicator == "BOLL":
            for column in ("BOLL_UPPER", "BOLL_MID", "BOLL_LOWER", "close"):
                fig.add_trace(go.Scatter(x=frame.index, y=frame[column], name=column), row=row, col=1)
    fig.update_layout(height=max(260, len(indicators) * 220), template="plotly_white", hovermode="x unified")
    fig.update_xaxes(rangebreaks=[{"bounds": ["sat", "mon"]}])
    return fig


def valuation_table(result: SingleStockResult) -> pd.DataFrame:
    stock = (result.valuation or {}).get("stock", {})
    return pd.DataFrame(
        [
            {
                "情景": scenario.capitalize(),
                "估值指标": stock.get(f"{scenario}_valuation_metric"),
                "估值值": stock.get(f"{scenario}_valuation_value"),
                "目标价格": stock.get(f"{scenario}_target_price"),
            }
            for scenario in ("bear", "base", "bull")
        ]
    )


def show_metrics(result: SingleStockResult) -> None:
    metrics, snapshot = result.metrics, result.snapshot
    columns = st.columns(6)
    values = [
        ("当前价格", fmt(snapshot.get("current_price"))),
        ("动态 PE", fmt(snapshot.get("pe_dynamic"))),
        ("PB", fmt(snapshot.get("pb"))),
        ("RSI(14)", fmt(metrics.get("rsi14"), 1)),
        ("一年回撤", fmt(metrics.get("drawdown_1y"), 1, "%")),
        ("超跌评分", fmt(metrics.get("oversold_score"), 1)),
    ]
    for column, (label, value) in zip(columns, values):
        column.metric(label, value)
    st.caption(f"市场数据日期：{snapshot.get('price_date') or '--'}；来源：{snapshot.get('valuation_source') or '--'}")


def main() -> None:
    st.title("A股个股分析与估值研究")
    st.caption("融合多源行情、技术指标、逐股深度研究与 Bear/Base/Bull 结构化估值")

    try:
        universe = load_universe()
    except Exception as exc:
        universe = pd.DataFrame(columns=["code", "name"])
        st.warning(f"股票列表获取失败，可直接输入代码：{exc}")

    with st.sidebar:
        st.header("分析参数")
        if universe.empty:
            code = st.text_input("股票代码", "600000").strip()
            name = code
        else:
            options = {
                f"{row.code} - {row.name}": (str(row.code), str(row.name))
                for row in universe.itertuples(index=False)
            }
            selected = st.selectbox("股票", list(options))
            code, name = options[selected]
        count = st.slider("历史交易数据条数", 60, 320, 250, 10)
        analyze = st.button("加载市场与技术分析", type="primary", use_container_width=True)
        st.divider()
        st.caption("大模型调用仅由下方按钮触发，不会因页面刷新自动执行。")

    state_key = f"single_stock_{code}_{count}"
    if analyze:
        try:
            with st.spinner("正在获取行情并计算指标..."):
                st.session_state[state_key] = load_market_analysis(code, name, count)
        except Exception as exc:
            st.error(f"分析失败：{exc}")

    result = st.session_state.get(state_key)
    if result is None:
        st.info("请在左侧选择股票并加载分析。")
        return

    st.subheader(f"{result.name}（{result.code}）")
    show_metrics(result)
    st.plotly_chart(kline_chart(result.history, f"{result.name} 日 K 线"), use_container_width=True)

    selected_indicators = st.multiselect("技术指标", ["MACD", "RSI", "KDJ", "BOLL"], ["MACD", "RSI", "KDJ"])
    if selected_indicators:
        st.plotly_chart(indicator_chart(result.history, selected_indicators), use_container_width=True)

    st.divider()
    st.subheader("大模型深度研究")
    col_research, col_valuation = st.columns(2)
    if col_research.button("第一阶段：生成个股研究", use_container_width=True):
        try:
            with st.spinner("正在执行个股深度研究..."):
                get_service().deep_research(result)
                st.session_state[state_key] = result
        except Exception as exc:
            st.error(f"个股研究失败：{exc}")
    if col_valuation.button("第二阶段：提取三情景估值", use_container_width=True, disabled=not bool(result.analysis)):
        try:
            with st.spinner("正在审核并提取结构化估值..."):
                get_service().valuation_summary(result)
                st.session_state[state_key] = result
        except Exception as exc:
            st.error(f"估值汇总失败：{exc}")

    if result.analysis:
        st.markdown(result.analysis)
    else:
        st.caption("尚未运行第一阶段研究。")

    if result.valuation:
        st.subheader("Bear / Base / Bull 估值")
        st.write(result.valuation.get("summary") or "")
        st.dataframe(valuation_table(result), use_container_width=True, hide_index=True)

    st.divider()
    history_csv = result.history.reset_index().to_csv(index=False).encode("utf-8-sig")
    result_json = json.dumps(result.serializable(), ensure_ascii=False, indent=2, default=str).encode("utf-8")
    download_columns = st.columns(2)
    download_columns[0].download_button("下载历史与指标 CSV", history_csv, f"{result.code}_history.csv", "text/csv", use_container_width=True)
    download_columns[1].download_button("下载研究结果 JSON", result_json, f"{result.code}_research.json", "application/json", use_container_width=True)

    with st.expander("查看最近 30 条行情数据"):
        st.dataframe(result.history.tail(30), use_container_width=True)


if __name__ == "__main__":
    main()