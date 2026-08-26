from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class Settings:
    root: Path = Path(__file__).resolve().parent
    cache_dir: Path = root / "data" / "cache"
    output_dir: Path = root / "output"
    prompt_path: Path = root / "prompt.md"
    summary_prompt_path: Path = root / "valuation_summary_prompt.md"
    periods: tuple[tuple[str, int], ...] = (
        ("近一周", 5),
        ("近一个月", 21),
        ("近一个季度", 63),
        ("近一年", 252),
    )
    top_n: int = 3
    max_stocks: int = int(os.getenv("MAX_ANALYSIS_STOCKS", "30"))
    history_start: str = os.getenv("HISTORY_START", "")
    request_pause: float = float(os.getenv("REQUEST_PAUSE", "0.12"))
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_base_url: str | None = os.getenv("OPENAI_BASE_URL")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    def prepare(self) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)


COLUMN_ALIASES = {
    "代码": "code",
    "名称": "name",
    "最新价": "price",
    "涨跌幅": "daily_pct",
    "成交额": "turnover",
    "板块名称": "category_name",
    "板块代码": "category_code",
    "日期": "date",
    "开盘": "open",
    "开盘价": "open",
    "最高": "high",
    "最高价": "high",
    "最低": "low",
    "最低价": "low",
    "收盘": "close",
    "收盘价": "close",
    "成交量": "volume",
}


def normalize_columns(frame):
    """统一 AkShare 中文字段，隔离上游小幅字段变动。"""
    mapping = {key: value for key, value in COLUMN_ALIASES.items() if key in frame.columns}
    return frame.rename(columns=mapping)


def safe_number(value, default=float("nan")):
    try:
        text = str(value).replace("%", "").replace(",", "")
        return float(text)
    except (TypeError, ValueError):
        return default