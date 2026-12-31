from __future__ import annotations

import difflib
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
EXCEL_CANDIDATES = [
    BASE_DIR / "data" / "BCG_GenAI_Financial_Data_Extraction_Example.xlsx",
    BASE_DIR / "BCG_GenAI_Financial_Data_Extraction_Example.xlsx",
]
CSV_FALLBACK = BASE_DIR / "data" / "financials.csv"

COMPANY_ALIASES: dict[str, tuple[str, ...]] = {
    "Microsoft": ("microsoft", "msft", "ms"),
    "Apple": ("apple", "aapl"),
    "Tesla": ("tesla", "tsla"),
}

METRIC_INFO: dict[str, dict[str, Any]] = {
    "revenue": {"label": "Total Revenue", "kind": "currency"},
    "net_income": {"label": "Net Income", "kind": "currency"},
    "assets": {"label": "Total Assets", "kind": "currency"},
    "liabilities": {"label": "Total Liabilities", "kind": "currency"},
    "equity": {"label": "Shareholders' Equity", "kind": "currency"},
    "operating_cf": {"label": "Operating Cash Flow", "kind": "currency"},
    "profit_margin": {"label": "Profit Margin", "kind": "percent"},
    "debt_ratio": {"label": "Liabilities-to-Assets Ratio", "kind": "percent"},
}

METRIC_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("operating_cf", ("operating cash flow", "cash flow from operating", "cash flow", "ocf")),
    ("profit_margin", ("profit margin", "net margin", "margin", "profitability")),
    ("debt_ratio", ("liabilities to assets", "liabilities-to-assets", "debt ratio", "debt-to-assets", "leverage", "solvency")),
    ("equity", ("shareholders' equity", "shareholders equity", "stockholders equity", "equity")),
    ("net_income", ("net income", "net profit", "earnings", "profit", "bottom line")),
    ("liabilities", ("total liabilities", "liabilities", "liability", "debt")),
    ("assets", ("total assets", "assets")),
    ("revenue", ("total revenue", "revenue", "sales", "top line")),
]

SAMPLE_QUERIES: list[str] = [
    "What is the total revenue?",
    "How has net income changed over the last year?",
    "What is Microsoft's revenue in 2025?",
    "What is Apple's profit margin in 2025?",
    "What is Tesla's operating cash flow in 2025?",
    "Compare Microsoft, Apple, and Tesla in 2025",
    "Which company had the highest revenue in 2025?",
    "What is Microsoft's revenue CAGR from 2023 to 2025?",
    "Microsoft financial summary",
    "Show Apple's balance sheet for 2024",
]

EXCLUDED_COL_TOKENS = (
    "growth", "yoy", "cagr", "margin", "ratio", "%", "pct",
    "change", "to assets", "to-assets", "interpretation", "note", "source",
)


def _to_float(value: Any) -> Optional[float]:
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(float(value)) else None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "n/a", "na", "-"}:
        return None
    negative = text.startswith("(") and text.endswith(")")
    cleaned = text.strip("()$€£ ,").replace(",", "")
    try:
        num = float(cleaned)
        return -num if negative else num
    except ValueError:
        return None


def _extract_year(value: Any) -> Optional[int]:
    if value is None or pd.isna(value):
        return None
    match = re.search(r"(20\d{2})", str(value))
    return int(match.group(1)) if match else None


def _normalize_company(value: Any) -> Optional[str]:
    if value is None or pd.isna(value):
        return None
    lowered = str(value).strip().lower()
    for canonical, aliases in COMPANY_ALIASES.items():
        if any(alias in lowered for alias in aliases):
            return canonical
    return str(value).strip() or None


def _find_excel_header_row(path: Path, sheet_name: str | int) -> int:
    preview = pd.read_excel(path, sheet_name=sheet_name, header=None, nrows=15)
    for idx, row in preview.iterrows():
        joined = " ".join(str(cell).lower() for cell in row.dropna())
        if "company" in joined and ("revenue" in joined or "year" in joined):
            return int(idx)
    return 0


def _map_columns(raw_df: pd.DataFrame) -> pd.DataFrame:
    col_map: dict[str, str] = {}
    for col in raw_df.columns:
        low = re.sub(r"\s+", " ", str(col).strip().lower())
        is_derived = any(tok in low for tok in EXCLUDED_COL_TOKENS)

        if "company" not in col_map and "company" in low:
            col_map["company"] = col
        elif "year" not in col_map and "year" in low:
            col_map["year"] = col
        elif "revenue" not in col_map and "total revenue" in low and not is_derived:
            col_map["revenue"] = col
        elif "net_income" not in col_map and "net income" in low and not is_derived:
            col_map["net_income"] = col
        elif "assets" not in col_map and "total assets" in low and not is_derived:
            col_map["assets"] = col
        elif "liabilities" not in col_map and "total liabilities" in low and not is_derived:
            col_map["liabilities"] = col
        elif "operating_cf" not in col_map and "operating" in low and ("cash" in low or "cf" in low) and not is_derived:
            col_map["operating_cf"] = col

    required = {"company", "year", "revenue", "net_income"}
    missing = required - set(col_map.keys())
    if missing:
        raise ValueError(
            f"Missing required columns {sorted(missing)}. Found columns: {list(raw_df.columns)}"
        )

    cleaned = pd.DataFrame()
    cleaned["company"] = raw_df[col_map["company"]].apply(_normalize_company)
    cleaned["year"] = raw_df[col_map["year"]].apply(_extract_year)

    for key in ("revenue", "net_income", "assets", "liabilities", "operating_cf"):
        if key in col_map:
            cleaned[key] = raw_df[col_map[key]].apply(_to_float)
        else:
            cleaned[key] = None

    cleaned = cleaned.dropna(subset=["company", "year"]).copy()
    cleaned["year"] = cleaned["year"].astype(int)
    cleaned = (
        cleaned.drop_duplicates(subset=["company", "year"], keep="last")
        .sort_values(["company", "year"])
        .reset_index(drop=True)
    )
    return cleaned


def load_financial_data(data_path: Optional[str | Path] = None) -> tuple[pd.DataFrame, str]:
    target: Optional[Path] = Path(data_path) if data_path else None
    if target is None:
        for candidate in EXCEL_CANDIDATES:
            if candidate.exists():
                target = candidate
                break
        if target is None:
            target = CSV_FALLBACK

    if not target.exists():
        raise FileNotFoundError(
            f"Financial dataset not found at '{target}'. Place financials.csv or "
            "BCG_GenAI_Financial_Data_Extraction_Example.xlsx in the data/ folder."
        )

    if target.suffix.lower() in {".xlsx", ".xls"}:
        try:
            excel = pd.ExcelFile(target)
        except ImportError as exc:
            raise ImportError(
                "Reading Excel files requires openpyxl. Install it with: pip install openpyxl"
            ) from exc
        sheet = "Extracted Data" if "Extracted Data" in excel.sheet_names else excel.sheet_names[0]
        header_row = _find_excel_header_row(target, sheet)
        raw_df = pd.read_excel(target, sheet_name=sheet, header=header_row)
        return _map_columns(raw_df), f"{target.name} (sheet: {sheet})"

    raw_df = pd.read_csv(target)
    return _map_columns(raw_df), target.name


def format_value(value: Optional[float], kind: str = "currency") -> str:
    if value is None or pd.isna(value):
        return "N/A (add Excel file to data/)"
    if kind == "percent":
        return f"{value:.2f}%"
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}M"


def format_delta(change: Optional[float], kind: str = "currency") -> str:
    if change is None or pd.isna(change):
        return "N/A"
    suffix = " pp" if kind == "percent" else "%"
    sign = "+" if change > 0 else ""
    return f"{sign}{change:.2f}{suffix}"


class FinancialDataset:
    def __init__(self, df: pd.DataFrame, source_label: str) -> None:
        self.df = df
        self.source_label = source_label
        self.companies: list[str] = sorted(df["company"].unique().tolist())
        self.years: list[int] = sorted(int(y) for y in df["year"].unique().tolist())
        self.latest_year: int = self.years[-1]
        self.earliest_year: int = self.years[0]

    def get_value(self, company: str, year: int, metric: str) -> Optional[float]:
        rows = self.df[(self.df["company"] == company) & (self.df["year"] == year)]
        if rows.empty:
            return None
        row = rows.iloc[0]

        if metric == "profit_margin":
            rev = _to_float(row.get("revenue"))
            ni = _to_float(row.get("net_income"))
            return (ni / rev) * 100 if rev not in (None, 0) and ni is not None else None
        if metric == "debt_ratio":
            liab = _to_float(row.get("liabilities"))
            assets = _to_float(row.get("assets"))
            return (liab / assets) * 100 if assets not in (None, 0) and liab is not None else None
        if metric == "equity":
            assets = _to_float(row.get("assets"))
            liab = _to_float(row.get("liabilities"))
            return (assets - liab) if assets is not None and liab is not None else None

        return _to_float(row.get(metric))

    def yoy_change(self, company: str, year: int, metric: str) -> dict[str, Optional[float]]:
        curr = self.get_value(company, year, metric)
        prev = self.get_value(company, year - 1, metric)
        if curr is None or prev is None:
            return {"prev": prev, "curr": curr, "abs_diff": None, "rel_change": None}
        diff = curr - prev
        kind = METRIC_INFO[metric]["kind"]
        if kind == "percent":
            rel = diff
        else:
            rel = (diff / abs(prev)) * 100 if prev != 0 else None
        return {"prev": prev, "curr": curr, "abs_diff": diff, "rel_change": rel}

    def cagr(
        self,
        company: str,
        metric: str,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
    ) -> Optional[float]:
        if METRIC_INFO[metric]["kind"] != "currency":
            return None
        s_year = start_year if start_year is not None else self.earliest_year
        e_year = end_year if end_year is not None else self.latest_year
        n = e_year - s_year
        if n <= 0:
            return None
        start = self.get_value(company, s_year, metric)
        end = self.get_value(company, e_year, metric)
        if start is None or end is None or start <= 0 or end <= 0:
            return None
        return ((end / start) ** (1.0 / n) - 1.0) * 100


@dataclass
class ChatContext:
    last_company: Optional[str] = None
    last_year: Optional[int] = None
    last_metric: Optional[str] = None
    history: list[dict[str, str]] = field(default_factory=list)

    def reset(self) -> None:
        self.last_company = None
        self.last_year = None
        self.last_metric = None
        self.history.clear()


class FinancialChatbot:
    """Rule-based financial analysis chatbot with multi-turn state tracking."""

    def __init__(self, data_path: Optional[str | Path] = None) -> None:
        df, source_label = load_financial_data(data_path)
        self.data = FinancialDataset(df, source_label)
        self.context = ChatContext()

    def _detect_companies(self, lowered: str) -> list[str]:
        found: list[tuple[int, str]] = []
        seen: set[str] = set()
        for company in self.data.companies:
            aliases = COMPANY_ALIASES.get(company, (company.lower(),))
            for alias in aliases:
                match = re.search(rf"\b{re.escape(alias)}\b", lowered)
                if match and company not in seen:
                    found.append((match.start(), company))
                    seen.add(company)
                    break
        found.sort(key=lambda item: item[0])
        return [company for _, company in found]

    def _detect_years(self, lowered: str) -> list[int]:
        raw = [int(y) for y in re.findall(r"\b(20\d{2})\b", lowered)]
        seen: set[int] = set()
        ordered: list[int] = []
        for year in raw:
            if year not in seen:
                ordered.append(year)
                seen.add(year)
        return ordered

    @staticmethod
    def _detect_metric(lowered: str) -> Optional[str]:
        for metric, phrases in METRIC_PATTERNS:
            for phrase in phrases:
                if re.search(rf"\b{re.escape(phrase)}\b", lowered):
                    return metric
        return None

    def _is_greeting(self, lowered: str) -> bool:
        return bool(re.match(r"^(hi|hello|hey|good morning|good afternoon|good evening)\b", lowered))

    def _has_any(self, lowered: str, keywords: tuple[str, ...]) -> bool:
        return any(re.search(rf"\b{re.escape(kw)}\b", lowered) for kw in keywords)

    def _reply_help(self) -> str:
        examples = "\n".join(f"  - {q}" for q in SAMPLE_QUERIES[:6])
        return (
            "I answer grounded 10-K financial questions for "
            f"{', '.join(self.data.companies)} ({self.data.earliest_year}-{self.data.latest_year}).\n"
            "Metrics: Total Revenue, Net Income, Profit Margin, Total Assets, "
            "Total Liabilities, Shareholders' Equity, Liabilities-to-Assets Ratio, Operating Cash Flow.\n"
            "Features: Single-metric lookups, YoY growth, CAGR, multi-company comparisons, "
            "balance sheets, financial summaries, and follow-up context memory.\n\n"
            f"Try asking:\n{examples}\n\n"
            "Commands: 'history', 'companies', 'reset', 'help', 'exit'."
        )

    def _reply_companies(self) -> str:
        year_list = ", ".join(f"FY{y}" for y in self.data.years)
        return (
            f"Loaded source: {self.data.source_label}\n"
            f"Companies: {', '.join(self.data.companies)}\n"
            f"Fiscal years: {year_list}\n"
            "Monetary unit: USD millions ($M)."
        )

    def _reply_history(self) -> str:
        if not self.context.history:
            return "No conversation history yet. Ask a financial question to get started."
        lines = ["Recent turns:"]
        for i, item in enumerate(self.context.history[-5:], start=1):
            lines.append(f"  {i}. You: {item['user']} [{item['intent']}]")
        return "\n".join(lines)

    def _reply_metric(self, companies: list[str], year: int, metric: str) -> str:
        info = METRIC_INFO[metric]
        lines = [f"{info['label']} (FY{year}):"]
        for company in companies:
            val = self.data.get_value(company, year, metric)
            lines.append(f"  - {company}: {format_value(val, info['kind'])}")
        if len(companies) == 1 and year > self.data.earliest_year:
            stats = self.data.yoy_change(companies[0], year, metric)
            if stats["rel_change"] is not None:
                lines.append(f"  YoY vs FY{year - 1}: {format_delta(stats['rel_change'], info['kind'])}")
        return "\n".join(lines)

    def _reply_yoy(self, companies: list[str], year: int, metric: str) -> str:
        if year <= self.data.earliest_year:
            year = self.data.earliest_year + 1
        info = METRIC_INFO[metric]
        lines = [f"{info['label']} Change (FY{year - 1} -> FY{year}):"]
        for company in companies:
            stats = self.data.yoy_change(company, year, metric)
            prev_s = format_value(stats["prev"], info["kind"])
            curr_s = format_value(stats["curr"], info["kind"])
            if stats["rel_change"] is None:
                lines.append(f"  - {company}: {prev_s} -> {curr_s} (YoY change unavailable)")
                continue
            direction = "increased" if stats["abs_diff"] > 0 else ("decreased" if stats["abs_diff"] < 0 else "remained flat")
            delta_s = format_delta(stats["rel_change"], info["kind"])
            abs_s = (
                f"{abs(stats['abs_diff']):,.0f}M"
                if info["kind"] == "currency"
                else f"{abs(stats['abs_diff']):.2f} pp"
            )
            prefix = "$" if info["kind"] == "currency" else ""
            lines.append(
                f"  - {company}: {direction} by {delta_s} ({prefix}{abs_s}), from {prev_s} to {curr_s}."
            )
        return "\n".join(lines)

    def _reply_cagr(
        self,
        companies: list[str],
        metric: str,
        start_year: int,
        end_year: int,
    ) -> str:
        info = METRIC_INFO[metric]
        if info["kind"] != "currency":
            metric = "revenue"
            info = METRIC_INFO[metric]
        lines = [f"{info['label']} CAGR (FY{start_year}-FY{end_year}):"]
        for company in companies:
            rate = self.data.cagr(company, metric, start_year, end_year)
            start_v = format_value(self.data.get_value(company, start_year, metric), "currency")
            end_v = format_value(self.data.get_value(company, end_year, metric), "currency")
            rate_s = format_delta(rate, "percent") if rate is not None else "N/A"
            lines.append(f"  - {company}: {rate_s} ({start_v} -> {end_v})")
        return "\n".join(lines)

    def _reply_compare(
        self,
        companies: list[str],
        year: int,
        metric: Optional[str],
        prefer_low: bool = False,
    ) -> str:
        if metric is None:
            lines = [f"Side-by-Side Comparison (FY{year} & FY{self.data.earliest_year}-FY{self.data.latest_year} CAGR):"]
            for company in companies:
                rev = format_value(self.data.get_value(company, year, "revenue"))
                ni = format_value(self.data.get_value(company, year, "net_income"))
                pm = format_value(self.data.get_value(company, year, "profit_margin"), "percent")
                rcagr = self.data.cagr(company, "revenue")
                lines.append(
                    f"  - {company}: Revenue {rev} | Net Income {ni} | Margin {pm} | "
                    f"Rev CAGR {format_delta(rcagr, 'percent')}"
                )
            return "\n".join(lines)

        info = METRIC_INFO[metric]
        scored = [(c, self.data.get_value(c, year, metric)) for c in companies]
        valid = [(c, v) for c, v in scored if v is not None]
        missing = [c for c, v in scored if v is None]
        valid.sort(key=lambda pair: pair[1], reverse=not prefer_low)

        order_label = "lowest to highest" if prefer_low else "highest to lowest"
        lines = [f"{info['label']} Comparison (FY{year}, {order_label}):"]
        for rank, (company, val) in enumerate(valid, start=1):
            lines.append(f"  {rank}. {company}: {format_value(val, info['kind'])}")
        for company in missing:
            lines.append(f"  - {company}: N/A (add Excel file to data/)")
        return "\n".join(lines)

    def _reply_balance_sheet(self, companies: list[str], year: int) -> str:
        lines = [f"Balance Sheet Snapshot (FY{year}):"]
        for company in companies:
            assets = format_value(self.data.get_value(company, year, "assets"))
            liab = format_value(self.data.get_value(company, year, "liabilities"))
            eq = format_value(self.data.get_value(company, year, "equity"))
            ratio = format_value(self.data.get_value(company, year, "debt_ratio"), "percent")
            lines.append(
                f"  - {company}: Assets {assets} | Liabilities {liab} | "
                f"Equity {eq} | Liabilities/Assets {ratio}"
            )
        return "\n".join(lines)

    def _reply_summary(self, company: str, year: int) -> str:
        rev = format_value(self.data.get_value(company, year, "revenue"))
        ni = format_value(self.data.get_value(company, year, "net_income"))
        pm = format_value(self.data.get_value(company, year, "profit_margin"), "percent")
        ocf = format_value(self.data.get_value(company, year, "operating_cf"))
        assets = format_value(self.data.get_value(company, year, "assets"))
        liab = format_value(self.data.get_value(company, year, "liabilities"))
        ratio = format_value(self.data.get_value(company, year, "debt_ratio"), "percent")
        rev_cagr = format_delta(self.data.cagr(company, "revenue"), "percent")
        ni_cagr = format_delta(self.data.cagr(company, "net_income"), "percent")
        return (
            f"{company} Financial Summary (FY{year}):\n"
            f"  - Total Revenue: {rev} (FY{self.data.earliest_year}-FY{self.data.latest_year} CAGR: {rev_cagr})\n"
            f"  - Net Income: {ni} (FY{self.data.earliest_year}-FY{self.data.latest_year} CAGR: {ni_cagr})\n"
            f"  - Profit Margin: {pm}\n"
            f"  - Operating Cash Flow: {ocf}\n"
            f"  - Total Assets: {assets}\n"
            f"  - Total Liabilities: {liab} (Liabilities/Assets: {ratio})"
        )

    def _reply_fallback(self, query: str) -> str:
        suggestion = difflib.get_close_matches(query, SAMPLE_QUERIES, n=1, cutoff=0.35)
        hint = f"\nDid you mean: \"{suggestion[0]}\"?" if suggestion else ""
        return (
            "Sorry, I can only answer financial queries grounded in the loaded 10-K dataset "
            f"for {', '.join(self.data.companies)} ({self.data.earliest_year}-{self.data.latest_year})."
            f"{hint}\nType 'help' to see supported questions."
        )

    def ask(self, user_query: str) -> str:
        query = (user_query or "").strip()
        if not query:
            return "Please enter a financial question, or type 'help' for examples."

        lowered = re.sub(r"\s+", " ", query.lower())
        intent = "fallback"

        if self._has_any(lowered, ("reset", "clear context", "start over", "forget")):
            self.context.reset()
            return "Conversation context cleared. Ask a fresh question anytime."

        if self._has_any(lowered, ("history", "recent turns", "previous questions")):
            return self._reply_history()

        if self._has_any(lowered, ("help", "commands", "menu", "what can you do", "examples")):
            response = self._reply_help()
            intent = "help"
        elif self._has_any(lowered, ("which companies", "what companies", "available data", "companies", "data source", "sources")):
            response = self._reply_companies()
            intent = "companies"
        else:
            explicit_companies = self._detect_companies(lowered)
            explicit_years = self._detect_years(lowered)
            explicit_metric = self._detect_metric(lowered)

            unsupported_years = [y for y in explicit_years if y not in self.data.years]
            if unsupported_years:
                response = (
                    f"I only have fiscal year data for {', '.join(f'FY{y}' for y in self.data.years)} "
                    f"(not FY{unsupported_years[0]})."
                )
                intent = "out_of_range_year"
            elif self._is_greeting(lowered) and not (explicit_companies or explicit_metric or explicit_years):
                response = (
                    "Hello! I'm FinPulse, your rule-based 10-K financial assistant for "
                    f"{', '.join(self.data.companies)} (FY{self.data.earliest_year}-FY{self.data.latest_year}). "
                    "Ask a question or type 'help' for examples."
                )
                intent = "greeting"
            else:
                wants_cagr = (
                    self._has_any(lowered, ("cagr", "compound", "3-year", "three-year", "overall growth"))
                    or len(explicit_years) == 2
                )
                wants_compare = (
                    self._has_any(
                        lowered,
                        ("compare", "comparison", "vs", "versus", "highest", "lowest",
                         "best", "worst", "largest", "smallest", "rank", "top", "most profitable"),
                    )
                    or len(explicit_companies) >= 2
                )
                wants_low = self._has_any(lowered, ("lowest", "worst", "smallest", "least"))
                wants_balance_sheet = "balance sheet" in lowered and explicit_metric is None
                wants_summary = self._has_any(
                    lowered, ("summary", "overview", "snapshot", "health", "financial health", "profile", "all metrics", "tell me about")
                )
                wants_yoy = self._has_any(
                    lowered,
                    ("growth", "change", "changed", "yoy", "year over year", "year-over-year",
                     "increase", "increased", "decrease", "decreased", "trend", "last year", "percent"),
                ) or "%" in lowered

                if explicit_companies:
                    target_companies = explicit_companies
                    if len(explicit_companies) == 1:
                        self.context.last_company = explicit_companies[0]
                elif wants_compare:
                    target_companies = self.data.companies
                elif self.context.last_company and (explicit_metric or explicit_years or wants_yoy or wants_summary or wants_balance_sheet or wants_cagr):
                    target_companies = [self.context.last_company]
                else:
                    target_companies = self.data.companies

                year = explicit_years[-1] if explicit_years else (self.context.last_year or self.data.latest_year)
                if explicit_years:
                    self.context.last_year = explicit_years[-1]

                metric = explicit_metric or (
                    self.context.last_metric if (explicit_years or (len(explicit_companies) == 1 and not wants_summary and not wants_balance_sheet and not wants_compare)) else None
                )
                if explicit_metric:
                    self.context.last_metric = explicit_metric

                if wants_cagr:
                    s_year, e_year = (min(explicit_years), max(explicit_years)) if len(explicit_years) == 2 else (self.data.earliest_year, self.data.latest_year)
                    response = self._reply_cagr(target_companies, metric or "revenue", s_year, e_year)
                    intent = "cagr"
                elif wants_compare:
                    response = self._reply_compare(target_companies, year, explicit_metric, prefer_low=wants_low)
                    intent = "compare"
                elif wants_balance_sheet:
                    response = self._reply_balance_sheet(target_companies, year)
                    intent = "balance_sheet"
                elif wants_summary:
                    if len(target_companies) == 1:
                        response = self._reply_summary(target_companies[0], year)
                    else:
                        response = self._reply_compare(target_companies, year, metric=None)
                    intent = "summary"
                elif wants_yoy and (metric or "net income" in lowered or "revenue" in lowered):
                    response = self._reply_yoy(target_companies, year, metric or "revenue")
                    intent = "yoy_growth"
                elif metric and (explicit_metric or explicit_companies or explicit_years):
                    response = self._reply_metric(target_companies, year, metric)
                    intent = "metric_lookup"
                elif len(explicit_companies) == 1:
                    response = self._reply_summary(explicit_companies[0], year)
                    intent = "summary"
                else:
                    response = self._reply_fallback(query)
                    intent = "fallback"

        self.context.history.append({"user": query, "bot": response, "intent": intent})
        return response
