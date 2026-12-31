from __future__ import annotations

import io
import unittest
from datetime import datetime, timezone
from pathlib import Path

from chatbot_engine import FinancialChatbot

DEMO_QUERIES = [
    "What is the total revenue?",
    "How has net income changed over the last year?",
    "What is Microsoft's revenue in 2025?",
    "What about net income?",
    "And in 2024?",
    "Compare Microsoft, Apple, and Tesla profit margin in 2025",
    "What is Tesla's revenue CAGR from 2023 to 2025?",
    "Show Apple's balance sheet for 2024",
    "Tell me a joke about cats",
]


def main() -> None:
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)

    bot = FinancialChatbot()
    lines = [
        "FinPulse Chatbot — Verification & Demo Transcript",
        f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}",
        f"Data source    : {bot.data.source_label}",
        "",
        "=" * 64,
        "1. AUTOMATED UNIT TEST RESULTS",
        "=" * 64,
        stream.getvalue().strip(),
        "",
        "=" * 64,
        "2. INTERACTIVE QUERY TRANSCRIPT (INCLUDES STATE MEMORY)",
        "=" * 64,
    ]

    for idx, query in enumerate(DEMO_QUERIES, start=1):
        lines.append(f"\n[{idx}] User: {query}")
        lines.append(f"Bot:\n{bot.ask(query)}")

    output_path = Path("test_results.txt")
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {output_path} ({'PASS' if result.wasSuccessful() else 'FAIL'}).")


if __name__ == "__main__":
    main()
