from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd

from config import Settings
from stock_screener import LLMResearcher, MarketCollector, StockAnalyzer, ValuationSummarizer


@dataclass
class SingleStockResult:
    code: str
    name: str
    history: pd.DataFrame
    metrics: dict[str, Any]
    snapshot: dict[str, Any]
    analysis: str | None = None
    valuation: dict[str, Any] | None = None

    def context(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "name": self.name,
            **self.metrics,
            **self.snapshot,
            "analysis": self.analysis,
        }

    def serializable(self) -> dict[str, Any]:
        payload = asdict(self)
        payload.pop("history", None)
        return payload


class SingleStockService:
    """供 Streamlit 和其他调用方复用的单股分析入口。"""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.settings.prepare()
        self.collector = MarketCollector(self.settings)
        self.analyzer = StockAnalyzer(self.collector, self.settings)

    def universe(self) -> pd.DataFrame:
        return self.collector.stock_universe()

    @staticmethod
    def _normalize_history(history: pd.DataFrame) -> pd.DataFrame:
        frame = history.copy()
        for column in ("open", "high", "low", "close", "volume"):
            if column in frame:
                frame[column] = pd.to_numeric(frame[column], errors="coerce")
        if "date" in frame:
            frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
            frame = frame.dropna(subset=["date"]).sort_values("date").set_index("date")
        else:
            frame.index = pd.to_datetime(frame.index, errors="coerce")
            frame = frame[~frame.index.isna()].sort_index()
        return frame.dropna(subset=["open", "high", "low", "close"])

    @staticmethod
    def technical_indicators(history: pd.DataFrame) -> pd.DataFrame:
        frame = history.copy()
        close = frame["close"]
        for days in (5, 10, 20, 60):
            frame[f"MA{days}"] = close.rolling(days).mean()

        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        frame["MACD_DIF"] = ema12 - ema26
        frame["MACD_DEA"] = frame["MACD_DIF"].ewm(span=9, adjust=False).mean()
        frame["MACD"] = 2 * (frame["MACD_DIF"] - frame["MACD_DEA"])

        low9 = frame["low"].rolling(9, min_periods=9).min()
        high9 = frame["high"].rolling(9, min_periods=9).max()
        rsv = (close - low9) / (high9 - low9).replace(0, np.nan) * 100
        frame["KDJ_K"] = rsv.ewm(alpha=1 / 3, adjust=False).mean()
        frame["KDJ_D"] = frame["KDJ_K"].ewm(alpha=1 / 3, adjust=False).mean()
        frame["KDJ_J"] = 3 * frame["KDJ_K"] - 2 * frame["KDJ_D"]

        delta = close.diff()
        gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
        loss = -delta.clip(upper=0).ewm(alpha=1 / 14, adjust=False).mean()
        frame["RSI"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
        frame.loc[(loss == 0) & (gain > 0), "RSI"] = 100

        frame["BOLL_MID"] = close.rolling(20).mean()
        boll_std = close.rolling(20).std(ddof=0)
        frame["BOLL_UPPER"] = frame["BOLL_MID"] + 2 * boll_std
        frame["BOLL_LOWER"] = frame["BOLL_MID"] - 2 * boll_std
        return frame

    def market_analysis(self, code: str, name: str | None = None, count: int = 320) -> SingleStockResult:
        normalized_code = str(code).strip().zfill(6)
        if not normalized_code.startswith(("0", "3", "6")):
            raise ValueError("仅支持沪深交易所代码以 0、3 或 6 开头的 A 股")
        history = self._normalize_history(self.collector.stock_history(normalized_code)).tail(count)
        if history.empty:
            raise ValueError(f"未获取到 {normalized_code} 的历史行情")
        history = self.technical_indicators(history)
        metrics = self.analyzer.features(history.reset_index())
        snapshot = self.collector.stock_snapshot(normalized_code)
        if name is None:
            matches = self.universe()
            matches = matches[matches["code"] == normalized_code]
            name = str(matches.iloc[0]["name"]) if not matches.empty else normalized_code
        return SingleStockResult(normalized_code, name, history, metrics, snapshot)

    def deep_research(self, result: SingleStockResult) -> SingleStockResult:
        result.analysis = LLMResearcher(self.settings).analyze(result.context())
        return result

    def valuation_summary(self, result: SingleStockResult, skip_llm: bool = False) -> SingleStockResult:
        summary = ValuationSummarizer(self.settings).summarize([result.context()], skip_llm=skip_llm)
        result.valuation = {
            "summary": summary.get("summary", ""),
            "stock": (summary.get("stocks") or [{}])[0],
        }
        return result