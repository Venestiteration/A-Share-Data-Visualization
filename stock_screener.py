from __future__ import annotations

import argparse
import json
import math
import re
import time
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import Callable

import akshare as ak
import numpy as np
import pandas as pd
import requests
from jinja2 import Environment, FileSystemLoader, select_autoescape

from config import Settings, normalize_columns


class MarketCollector:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.history_start = settings.history_start or (
            datetime.now() - timedelta(days=550)
        ).strftime("%Y%m%d")
        self._category_source: dict[str, str] = {}
        self._ths_category_tables: dict[str, pd.DataFrame] = {}
        self._ths_headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36",
            "Referer": "http://q.10jqka.com.cn/",
        }

    @staticmethod
    def _retry(call: Callable, attempts: int = 3):
        error = None
        for index in range(attempts):
            try:
                return call()
            except Exception as exc:  # 网络数据源可能瞬时失败
                error = exc
                time.sleep(1.5 * (index + 1))
        raise RuntimeError(f"数据请求连续失败: {error}") from error

    def stock_universe(self) -> pd.DataFrame:
        # 股票清单无需实时行情，使用轻量接口可显著降低首次请求量与失败率。
        spot = normalize_columns(self._retry(ak.stock_info_a_code_name)).copy()
        spot["code"] = spot["code"].astype(str).str.zfill(6)
        # 覆盖沪深交易所 A 股：深市主板/创业板及沪市主板/科创板；排除退市证券。
        spot = spot[spot["code"].str.startswith(("0", "3","6"))]
        spot = spot[~spot["name"].astype(str).str.contains("退", case=False, na=False)]
        return spot.drop_duplicates("code").reset_index(drop=True)

    def _category_cache(self, category_type: str) -> Path:
        return self.settings.cache_dir / f"{category_type}_names.csv"

    def _ths_category_table(self, category_type: str) -> pd.DataFrame:
        self._ths_category_tables = getattr(self, "_ths_category_tables", {})
        if category_type not in self._ths_category_tables:
            func = (
                ak.stock_board_industry_name_ths
                if category_type == "板块"
                else ak.stock_board_concept_name_ths
            )
            data = normalize_columns(self._retry(func)).copy()
            name_column = "category_name" if "category_name" in data else "name"
            self._ths_category_tables[category_type] = data[[name_column, "code"]].rename(
                columns={name_column: "category_name"}
            )
        return self._ths_category_tables[category_type]

    def category_names(self, category_type: str) -> list[str]:
        """整轮固定主题来源，确保名称、历史和成分的分类口径一致。"""
        cache = self._category_cache(category_type)
        em_func = (
            ak.stock_board_industry_name_em
            if category_type == "板块"
            else ak.stock_board_concept_name_em
        )
        errors = []
        for source, call in (("em", em_func), ("ths", lambda: self._ths_category_table(category_type))):
            try:
                data = normalize_columns(self._retry(call)).copy()
                column = "category_name" if "category_name" in data else "name"
                names = data[column].dropna().astype(str).drop_duplicates()
                if names.empty:
                    raise ValueError("主题列表为空")
                self._category_source[category_type] = source
                pd.DataFrame({"category_name": names, "source": source}).to_csv(cache, index=False)
                return names.tolist()
            except Exception as exc:
                errors.append(f"{source}: {exc}")
        if cache.exists():
            data = pd.read_csv(cache)
            source = str(data["source"].iloc[0]) if "source" in data and not data.empty else "ths"
            self._category_source[category_type] = source
            print(f"{category_type}名称在线源失败，使用 {source} 缓存")
            return data["category_name"].dropna().astype(str).unique().tolist()
        raise RuntimeError(f"{category_type}名称获取失败: {'; '.join(errors)}")

    @staticmethod
    def _ths_members_url(category_type: str, code: str, page: int = 1) -> str:
        path = "thshy" if category_type == "板块" else "gn"
        return f"http://q.10jqka.com.cn/{path}/detail/code/{code}/page/{page}/"

    def _ths_member_page(self, url: str) -> tuple[pd.DataFrame, int | None]:
        response = requests.get(url, headers=self._ths_headers, timeout=12)
        response.raise_for_status()
        response.encoding = response.apparent_encoding or "gbk"
        tables = pd.read_html(StringIO(response.text))
        table = next(
            (normalize_columns(item) for item in tables if {"代码", "名称"}.issubset(item.columns)),
            pd.DataFrame(),
        )
        page_match = re.search(r'class=["\']page_info["\'][^>]*>\s*\d+\s*/\s*(\d+)', response.text)
        return table, (int(page_match.group(1)) if page_match else None)

    def _ths_category_members(self, category_type: str, name: str) -> pd.DataFrame:
        source = self._ths_category_table(category_type)
        match = source[source["category_name"].astype(str) == name]
        if match.empty:
            raise KeyError(f"同花顺无此主题: {name}")
        code = str(match.iloc[0]["code"])
        first, total_pages = self._retry(
            lambda: self._ths_member_page(self._ths_members_url(category_type, code)), attempts=2
        )
        frames = [first] if not first.empty else []
        for page in range(2, (total_pages or 1) + 1):
            try:
                frame, _ = self._retry(
                    lambda page=page: self._ths_member_page(
                        self._ths_members_url(category_type, code, page)
                    ),
                    attempts=2,
                )
            except Exception as exc:
                print(f"同花顺成分页中止 {name} 第 {page} 页: {exc}")
                break
            if not frame.empty:
                frames.append(frame)
            time.sleep(max(self.settings.request_pause, 0.25))
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["code", "name"])

    def category_members(self, category_type: str, name: str) -> pd.DataFrame:
        source = self._category_source.get(category_type, "em")
        if source == "ths":
            data = self._retry(lambda: self._ths_category_members(category_type, name), attempts=2).copy()
        else:
            func = (
                ak.stock_board_industry_cons_em
                if category_type == "板块"
                else ak.stock_board_concept_cons_em
            )
            data = normalize_columns(self._retry(lambda: func(symbol=name))).copy()
        if not {"code", "name"}.issubset(data.columns):
            raise ValueError(f"{name} 成分股字段缺失: {list(data.columns)}")
        data["code"] = data["code"].astype(str).str.extract(r"(\d{6})", expand=False).fillna("")
        data = data[data["code"].str.startswith(("0", "3", "6"))]
        return data[["code", "name"]].drop_duplicates("code")

    def category_history(self, category_type: str, name: str) -> pd.DataFrame:
        end_date = datetime.now().strftime("%Y%m%d")
        source = self._category_source.get(category_type, "em")
        if source == "ths":
            func = (
                ak.stock_board_industry_index_ths
                if category_type == "板块"
                else ak.stock_board_concept_index_ths
            )
            call = lambda: func(symbol=name, start_date=self.history_start, end_date=end_date)
        elif category_type == "板块":
            call = lambda: ak.stock_board_industry_hist_em(
                symbol=name, start_date=self.history_start,
                end_date=end_date, period="日k", adjust="qfq"
            )
        else:
            call = lambda: ak.stock_board_concept_hist_em(
                symbol=name, start_date=self.history_start,
                end_date=end_date, period="daily", adjust="qfq"
            )
        data = normalize_columns(self._retry(call))
        if "close" not in data.columns:
            raise ValueError(f"{name} 历史数据缺少收盘价")
        return data

    @staticmethod
    def _market_code(code: str) -> str:
        return ("sh" if code.startswith("6") else "sz") + code

    def _public_stock_history(self, code: str, count: int = 320) -> pd.DataFrame:
        """腾讯前复权日线优先，新浪日线作为降级数据源。"""
        market_code = self._market_code(code)
        tx_url = (
            "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
            f"?param={market_code},day,,,{count},qfq"
        )
        response = requests.get(tx_url, timeout=12)
        response.raise_for_status()
        payload = response.json().get("data", {}).get(market_code, {})
        records = payload.get("qfqday") or payload.get("day")
        if records:
            frame = pd.DataFrame(
                [row[:6] for row in records],
                columns=["date", "open", "close", "high", "low", "volume"],
            )
            return frame

        sina_url = (
            "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            "CN_MarketData.getKLineData"
        )
        response = requests.get(
            sina_url,
            params={"symbol": market_code, "scale": 240, "ma": 5, "datalen": count},
            timeout=12,
        )
        response.raise_for_status()
        frame = pd.DataFrame(response.json())
        if "day" in frame.columns:
            frame = frame.rename(columns={"day": "date"})
        return frame

    def stock_history(self, code: str) -> pd.DataFrame:
        try:
            data = self._retry(lambda: self._public_stock_history(code), attempts=2)
            if not data.empty:
                return normalize_columns(data)
        except Exception as exc:
            print(f"腾讯/新浪行情失败 {code}，降级 AkShare: {exc}")
        data = self._retry(lambda: ak.stock_zh_a_hist(
            symbol=code, period="daily", start_date=self.history_start,
            end_date=datetime.now().strftime("%Y%m%d"), adjust="qfq"
        ))
        return normalize_columns(data)

    def stock_snapshot(self, code: str) -> dict:
        """从腾讯实时行情取得可验证价格及市场估值；缺失字段保持为空。"""
        market_code = self._market_code(code)
        response = requests.get(
            f"https://qt.gtimg.cn/q={market_code}",
            headers={"Referer": "https://finance.qq.com/"},
            timeout=12,
        )
        response.raise_for_status()
        response.encoding = "gbk"
        match = re.search(r'="(.*)";', response.text)
        fields = match.group(1).split("~") if match else []

        def number(index: int) -> float | None:
            if len(fields) <= index or fields[index] in ("", "--"):
                return None
            try:
                value = float(fields[index])
                return value if math.isfinite(value) else None
            except (TypeError, ValueError):
                return None

        raw_date = fields[30] if len(fields) > 30 else ""
        price_date = raw_date[:8] if re.fullmatch(r"\d{14}", raw_date) else None
        if price_date:
            price_date = datetime.strptime(price_date, "%Y%m%d").strftime("%Y-%m-%d")
        return {
            "current_price": number(3),
            "price_date": price_date,
            "pe_dynamic": number(39),
            "pb": number(46),
            "valuation_source": "腾讯行情",
        }


class CategoryScreener:
    def __init__(self, collector: MarketCollector, settings: Settings):
        self.collector = collector
        self.settings = settings

    def returns(self, history: pd.DataFrame) -> dict[str, float]:
        close = pd.to_numeric(history.get("close"), errors="coerce").dropna()
        result = {}
        for label, days in self.settings.periods:
            result[label] = (close.iloc[-1] / close.iloc[-days - 1] - 1) * 100 if len(close) > days else np.nan
        return result

    def scan(self, category_type: str, refresh: bool = False) -> pd.DataFrame:
        cache = self.settings.cache_dir / f"{category_type}_returns.csv"
        if cache.exists() and not refresh:
            return pd.read_csv(cache)
        rows = []
        for index, name in enumerate(self.collector.category_names(category_type), 1):
            try:
                rows.append({"category_type": category_type, "category_name": name,
                             **self.returns(self.collector.category_history(category_type, name))})
            except Exception as exc:
                print(f"跳过 {category_type} {name}: {exc}")
            if index % 20 == 0:
                print(f"{category_type}进度: {index}")
            time.sleep(self.settings.request_pause)
        frame = pd.DataFrame(rows)
        frame.to_csv(cache, index=False)
        return frame

    def extremes(self, frame: pd.DataFrame) -> pd.DataFrame:
        selected = []
        for label, _ in self.settings.periods:
            valid = frame.dropna(subset=[label])
            for direction, ascending in (("涨幅最大", False), ("跌幅最大", True)):
                part = valid.sort_values(label, ascending=ascending).head(self.settings.top_n)
                for rank, (_, row) in enumerate(part.iterrows(), 1):
                    selected.append({"category_type": row["category_type"],
                                     "category_name": row["category_name"], "period": label,
                                     "direction": direction, "rank": rank, "return_pct": row[label]})
        return pd.DataFrame(selected)


class StockAnalyzer:
    def __init__(self, collector: MarketCollector, settings: Settings):
        self.collector = collector
        self.settings = settings

    def candidates(self, selections: pd.DataFrame, universe: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for category_type, category_name in selections[["category_type", "category_name"]].drop_duplicates().itertuples(index=False):
            try:
                members = self.collector.category_members(category_type, category_name)
                for code, name in members.itertuples(index=False):
                    rows.append({"code": code, "name": name, "category_type": category_type,
                                 "category_name": category_name})
            except Exception as exc:
                print(f"成分股获取失败 {category_name}: {exc}")
            time.sleep(self.settings.request_pause)
        memberships = pd.DataFrame(rows)
        if memberships.empty:
            return pd.DataFrame(columns=["code", "name", "categories", "hit_count"])
        memberships = memberships[memberships["code"].isin(set(universe["code"]))]
        if memberships.empty:
            return pd.DataFrame(columns=["code", "name", "categories", "hit_count"])
        grouped = memberships.groupby(["code", "name"], as_index=False).agg(
            categories=("category_name", lambda x: "、".join(sorted(set(x)))),
            hit_count=("category_name", "nunique"),
        )
        return grouped.sort_values("hit_count", ascending=False)

    @staticmethod
    def features(history: pd.DataFrame) -> dict:
        close = pd.to_numeric(history.get("close"), errors="coerce").dropna()
        if len(close) < 22:
            return {}
        latest = close.iloc[-1]
        returns = {f"ret_{days}": (latest / close.iloc[-days - 1] - 1) * 100
                   for days in (5, 21, 63, 252) if len(close) > days}
        ma20, ma60 = close.tail(20).mean(), close.tail(60).mean()
        rolling_max = close.tail(min(252, len(close))).max()
        drawdown = (latest / rolling_max - 1) * 100
        daily = close.pct_change().dropna()
        rsi_delta = close.diff()
        gain = rsi_delta.clip(lower=0).tail(14).mean()
        loss = -rsi_delta.clip(upper=0).tail(14).mean()
        rsi = 100 if loss == 0 else 100 - 100 / (1 + gain / loss)
        oversold = max(0, min(100, -drawdown * 1.5 + max(0, 40 - rsi) * 1.5 + max(0, (ma60 / latest - 1) * 100)))
        return {**returns, "latest": latest, "ma20": ma20, "ma60": ma60,
                "drawdown_1y": drawdown, "rsi14": rsi,
                "volatility_annual": daily.tail(252).std() * math.sqrt(252) * 100,
                "oversold_score": oversold}

    def enrich(self, candidates: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for _, stock in candidates.head(self.settings.max_stocks).iterrows():
            try:
                feature = self.features(self.collector.stock_history(stock["code"]))
                snapshot = self.collector.stock_snapshot(stock["code"])
                if feature:
                    rows.append({**stock.to_dict(), **feature, **snapshot})
            except Exception as exc:
                print(f"行情计算失败 {stock['code']}: {exc}")
            time.sleep(self.settings.request_pause)
        result = pd.DataFrame(rows)
        if result.empty:
            return result
        result["attention_score"] = (result["oversold_score"] * 0.65 +
                                     result["hit_count"].clip(upper=5) / 5 * 35)
        return result.sort_values("attention_score", ascending=False)


class LLMResearcher:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base_prompt = settings.prompt_path.read_text(encoding="utf-8")

    def _client(self):
        from openai import OpenAI
        return OpenAI(api_key=self.settings.openai_api_key, base_url=self.settings.openai_base_url)

    def analyze(self, stock: dict) -> str:
        if not self.settings.openai_api_key:
            return "未配置大模型接口，仅完成量化筛选；请结合公告和财报人工复核。"
        compact_prompt = f"""{self.base_prompt}\n\n本次筛选上下文：{json.dumps(stock, ensure_ascii=False, default=str)}
请压缩为1200字以内，并明确列出当前市场数据以及 Bear/Base/Bull 三情景的估值指标、
估值倍数、目标价格、计算公式和关键假设。真实价格和当前估值只能采用上下文数据；
数据缺失须明确写未知，禁止编造。最后给出关注等级及理由。本内容仅供研究，不构成投资建议。"""
        response = self._client().chat.completions.create(
            model=self.settings.openai_model,
            messages=[{"role": "system", "content": "你是审慎的A股研究员，严格区分事实、推测与缺失数据。"},
                      {"role": "user", "content": compact_prompt}],
            temperature=0.2,
        )
        return response.choices[0].message.content or "无分析结果"


class ValuationSummarizer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.summary_prompt = settings.summary_prompt_path.read_text(encoding="utf-8")

    @staticmethod
    def _empty(stocks: list[dict], summary: str) -> dict:
        items = []
        for stock in stocks:
            metric, value = "UNKNOWN", None
            if stock.get("pe_dynamic") is not None:
                metric, value = "PE", stock.get("pe_dynamic")
            elif stock.get("pb") is not None:
                metric, value = "PB", stock.get("pb")
            items.append({
                "code": str(stock.get("code", "")), "name": stock.get("name"),
                "price_date": stock.get("price_date"), "current_price": stock.get("current_price"),
                "current_valuation_metric": metric, "current_valuation_value": value,
                "current_valuation_source": stock.get("valuation_source"),
                "bear_valuation_metric": None, "bear_valuation_value": None, "bear_target_price": None,
                "base_valuation_metric": None, "base_valuation_value": None, "base_target_price": None,
                "bull_valuation_metric": None, "bull_valuation_value": None, "bull_target_price": None,
                "valuation_basis": None, "valuation_summary": summary,
            })
        return {"summary": summary, "stocks": items}

    @staticmethod
    def _flatten(payload: dict, fallback: list[dict]) -> dict:
        by_code = {str(item.get("code", "")): item for item in payload.get("stocks", [])}
        rows = []
        for stock in fallback:
            code = str(stock.get("code", ""))
            item = by_code.get(code, {})
            current = item.get("current_valuation") or {}
            row = {
                "code": code, "name": stock.get("name"),
                "price_date": stock.get("price_date"), "current_price": stock.get("current_price"),
                "current_valuation_metric": current.get("metric"),
                "current_valuation_value": current.get("value"),
                "current_valuation_source": current.get("source"),
                "valuation_basis": item.get("valuation_basis"),
                "valuation_summary": payload.get("summary"),
            }
            for scenario in ("bear", "base", "bull"):
                values = item.get(scenario) or {}
                row[f"{scenario}_valuation_metric"] = values.get("valuation_metric")
                row[f"{scenario}_valuation_value"] = values.get("valuation_value")
                row[f"{scenario}_target_price"] = values.get("target_price")
            rows.append(row)
        return {"summary": payload.get("summary", ""), "stocks": rows}

    def summarize(self, stocks: list[dict], skip_llm: bool = False) -> dict:
        if skip_llm or not self.settings.openai_api_key:
            reason = "已跳过第二阶段汇总。" if skip_llm else "未配置大模型接口，三情景估值待补充。"
            return self._empty(stocks, reason)
        prompt = f"{self.summary_prompt}\n\n待汇总数据：{json.dumps(stocks, ensure_ascii=False, default=str)}"
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.settings.openai_api_key, base_url=self.settings.openai_base_url)
            response = client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[{"role": "system", "content": "你是估值数据审核员，只输出合法 JSON。"},
                          {"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            payload = json.loads(response.choices[0].message.content or "{}")
            return self._flatten(payload, stocks)
        except Exception as exc:
            return self._empty(stocks, f"第二阶段汇总失败：{exc}")


class ReportBuilder:
    def __init__(self, settings: Settings):
        self.settings = settings

    def render(self, selections: pd.DataFrame, stocks: pd.DataFrame, portfolio_summary: str = "") -> Path:
        env = Environment(loader=FileSystemLoader(self.settings.root), autoescape=select_autoescape())
        template = env.get_template("report_template.html")
        output = self.settings.output_dir / f"stock_report_{datetime.now():%Y%m%d_%H%M%S}.html"
        output.write_text(template.render(generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
                                          selections=selections.to_dict("records"),
                                          stocks=stocks.to_dict("records"),
                                          portfolio_summary=portfolio_summary), encoding="utf-8")
        return output


def run(refresh: bool = False, skip_llm: bool = False) -> Path:
    settings = Settings()
    settings.prepare()
    collector = MarketCollector(settings)
    universe = collector.stock_universe()
    screener = CategoryScreener(collector, settings)
    selections = pd.concat([screener.extremes(screener.scan(kind, refresh)) for kind in ("板块", "概念")])
    analyzer = StockAnalyzer(collector, settings)
    stocks = analyzer.enrich(analyzer.candidates(selections, universe))
    researcher = LLMResearcher(settings)
    portfolio_summary = ""
    if not stocks.empty:
        stocks["analysis"] = [researcher.analyze(row) if not skip_llm else "已跳过大模型分析。"
                              for row in stocks.to_dict("records")]
        summary = ValuationSummarizer(settings).summarize(stocks.to_dict("records"), skip_llm)
        summary_frame = pd.DataFrame(summary["stocks"])
        if not summary_frame.empty:
            summary_frame = summary_frame.drop(columns=["name"], errors="ignore")
            overlapping = [column for column in summary_frame.columns if column != "code" and column in stocks.columns]
            stocks = stocks.drop(columns=overlapping).merge(summary_frame, on="code", how="left")
        portfolio_summary = summary["summary"]
        summary_frame.to_csv(settings.output_dir / "valuation_summary.csv", index=False)
        (settings.output_dir / "valuation_summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )
    selections.to_csv(settings.output_dir / "category_selections.csv", index=False)
    stocks.to_csv(settings.output_dir / "stock_analysis.csv", index=False)
    return ReportBuilder(settings).render(selections, stocks, portfolio_summary)


def main() -> None:
    parser = argparse.ArgumentParser(description="A股板块/概念极值筛选与研究报告")
    parser.add_argument("--refresh", action="store_true", help="忽略缓存并重新拉取")
    parser.add_argument("--skip-llm", action="store_true", help="仅量化筛选，不请求大模型")
    args = parser.parse_args()
    print(f"报告已生成: {run(args.refresh, args.skip_llm)}")


if __name__ == "__main__":
    main()