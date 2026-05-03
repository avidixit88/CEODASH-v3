"""Iteration 3 orchestration: real data fetch + first-pass analytics."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from config.peer_channels import all_market_tickers, peer_metadata_by_ticker
from data.mock_market_data import (
    build_mock_insights,
    build_mock_kpi_cards,
    build_mock_peer_table,
    build_mock_performance,
    build_mock_technical_data,
)
from engines.market_data_engine import MarketDataBundle, add_technical_indicators, fetch_market_data
from engines.relative_performance_engine import (
    build_relative_index,
    build_return_table,
    classify_vs_benchmark,
)


@dataclass(frozen=True)
class AnalysisResults:
    performance: pd.DataFrame
    peer_table: pd.DataFrame
    technicals: dict[str, pd.DataFrame]
    kpis: list[dict[str, str]]
    insights: list[str]
    data_bundle: MarketDataBundle | None
    using_real_data: bool


def _format_delta(value: object) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    number = float(value)
    return f"{number:+.2f}%"


def _build_kpis(return_table: pd.DataFrame, failures: dict[str, str]) -> list[dict[str, str]]:
    def get(ticker: str, col: str) -> object:
        row = return_table.loc[return_table["Ticker"] == ticker]
        if row.empty:
            return None
        return row.iloc[0].get(col)

    nxtc_5d = get("NXTC", "5D %")
    xbi_5d = get("XBI", "5D %")
    qqq_5d = get("QQQ", "5D %")
    spread = None if nxtc_5d is None or xbi_5d is None or pd.isna(nxtc_5d) or pd.isna(xbi_5d) else float(nxtc_5d) - float(xbi_5d)
    stance = classify_vs_benchmark(float(nxtc_5d) if nxtc_5d is not None and not pd.isna(nxtc_5d) else None, float(xbi_5d) if xbi_5d is not None and not pd.isna(xbi_5d) else None)

    return [
        {"label": "NXTC 5D", "value": _format_delta(nxtc_5d), "caption": "Recent company movement"},
        {"label": "NXTC vs XBI", "value": _format_delta(spread), "caption": stance},
        {"label": "XBI 5D", "value": _format_delta(xbi_5d), "caption": "Biotech sector proxy"},
        {"label": "QQQ 5D", "value": _format_delta(qqq_5d), "caption": "Broader growth-market proxy"},
        {"label": "Data Gaps", "value": str(len(failures)), "caption": "Tickers safely skipped"},
    ]


def _build_peer_table(return_table: pd.DataFrame) -> pd.DataFrame:
    metadata = peer_metadata_by_ticker()
    rows: list[dict[str, object]] = []
    for _, row in return_table.iterrows():
        ticker = str(row["Ticker"])
        meta = metadata.get(ticker)
        if ticker in {"XBI", "QQQ"} or meta is None:
            continue
        rows.append({
            "Ticker": ticker,
            "Company": meta.company,
            "Channels": ", ".join(ch for ch in meta.channels if ch != "primary"),
            "Targets": ", ".join(meta.targets),
            "1D %": row.get("1D %"),
            "5D %": row.get("5D %"),
            "1M %": row.get("1M %"),
            "3M %": row.get("3M %"),
            "Read": meta.read_through,
        })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("5D %", ascending=False, na_position="last").reset_index(drop=True)


def _build_insights(return_table: pd.DataFrame, failures: dict[str, str]) -> list[str]:
    def get(ticker: str, col: str) -> float | None:
        row = return_table.loc[return_table["Ticker"] == ticker]
        if row.empty:
            return None
        value = row.iloc[0].get(col)
        if value is None or pd.isna(value):
            return None
        return float(value)

    nxtc_5d = get("NXTC", "5D %")
    xbi_5d = get("XBI", "5D %")
    qqq_5d = get("QQQ", "5D %")
    insights: list[str] = []

    if nxtc_5d is not None and xbi_5d is not None:
        spread = nxtc_5d - xbi_5d
        if spread > 3:
            insights.append(f"NXTC is outperforming XBI by {spread:+.2f}% over the last five trading days, which points to stock-specific strength rather than a purely sector-driven move.")
        elif spread < -3:
            insights.append(f"NXTC is underperforming XBI by {spread:+.2f}% over the last five trading days, suggesting the stock is not fully participating in biotech sector movement.")
        else:
            insights.append(f"NXTC is tracking XBI closely over the last five trading days ({spread:+.2f}% spread), so current movement appears more sector-aligned than stock-specific.")

    if xbi_5d is not None and qqq_5d is not None:
        spread = xbi_5d - qqq_5d
        if spread > 2:
            insights.append(f"XBI is ahead of QQQ by {spread:+.2f}% over five trading days, indicating a more supportive biotech tape relative to broader growth equities.")
        elif spread < -2:
            insights.append(f"XBI is lagging QQQ by {spread:+.2f}% over five trading days, which is a headwind for small biotech valuation even if broader growth is stable.")
        else:
            insights.append(f"XBI and QQQ are moving in a similar range over five trading days ({spread:+.2f}% spread), implying no strong biotech-specific risk-on signal yet.")

    if failures:
        insights.append(f"The data engine preserved partial success and skipped {len(failures)} unavailable ticker(s), so the dashboard remains usable instead of failing hard.")

    return insights or ["Real market data loaded, but benchmark comparison is limited by missing return history."]


def run_real_analysis() -> AnalysisResults:
    tickers = all_market_tickers()
    bundle = fetch_market_data(tickers, period="6mo", interval="1d", min_rows=30)

    # If the local environment cannot fetch data, preserve the prototype experience.
    required = {"NXTC", "XBI", "QQQ"}
    if not required.issubset(bundle.prices):
        return AnalysisResults(
            performance=build_mock_performance(),
            peer_table=build_mock_peer_table(),
            technicals=build_mock_technical_data(),
            kpis=build_mock_kpi_cards(),
            insights=[
                "Live market data was not available for all required benchmarks, so the app is showing prototype data while preserving the Iteration 3 engine wiring.",
                *build_mock_insights(),
            ],
            data_bundle=bundle,
            using_real_data=False,
        )

    technicals = {ticker: add_technical_indicators(df) for ticker, df in bundle.prices.items()}
    return_table = build_return_table(bundle.prices)
    performance = build_relative_index(bundle.prices, ["NXTC", "XBI", "QQQ"])
    peer_table = _build_peer_table(return_table)

    return AnalysisResults(
        performance=performance,
        peer_table=peer_table,
        technicals=technicals,
        kpis=_build_kpis(return_table, bundle.failures),
        insights=_build_insights(return_table, bundle.failures),
        data_bundle=bundle,
        using_real_data=True,
    )
