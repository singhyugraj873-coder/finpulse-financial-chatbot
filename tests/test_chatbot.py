from __future__ import annotations

import unittest

from chatbot_engine import FinancialChatbot


class TestFinancialChatbot(unittest.TestCase):
    def setUp(self) -> None:
        self.bot = FinancialChatbot()

    def test_dataset_coverage(self) -> None:
        self.assertEqual(self.bot.data.companies, ["Apple", "Microsoft", "Tesla"])
        self.assertEqual(self.bot.data.years, [2023, 2024, 2025])

    def test_forage_default_revenue_query(self) -> None:
        reply = self.bot.ask("What is the total revenue?")
        self.assertIn("$281,724M", reply)
        self.assertIn("$416,161M", reply)
        self.assertIn("$94,827M", reply)

    def test_forage_default_net_income_change(self) -> None:
        reply = self.bot.ask("How has net income changed over the last year?")
        self.assertIn("Net Income Change (FY2024 -> FY2025)", reply)
        self.assertIn("Microsoft", reply)
        self.assertIn("Tesla", reply)

    def test_cagr_accuracy(self) -> None:
        self.assertAlmostEqual(self.bot.data.cagr("Microsoft", "revenue"), 15.30, places=2)
        self.assertAlmostEqual(self.bot.data.cagr("Apple", "revenue"), 4.20, places=2)
        self.assertAlmostEqual(self.bot.data.cagr("Tesla", "revenue"), -1.01, places=2)

    def test_profit_margin_accuracy(self) -> None:
        self.assertAlmostEqual(self.bot.data.get_value("Microsoft", 2025, "profit_margin"), 36.15, places=2)
        self.assertAlmostEqual(self.bot.data.get_value("Apple", 2025, "profit_margin"), 26.92, places=2)
        self.assertAlmostEqual(self.bot.data.get_value("Tesla", 2025, "profit_margin"), 4.07, places=2)

    def test_multiturn_state_memory(self) -> None:
        first = self.bot.ask("What is Microsoft's revenue in 2025?")
        self.assertIn("$281,724M", first)
        follow_up = self.bot.ask("What about net income?")
        self.assertIn("Microsoft", follow_up)
        self.assertIn("$101,832M", follow_up)

    def test_year_followup_memory(self) -> None:
        self.bot.ask("What is Apple's net income in 2025?")
        follow_up = self.bot.ask("And in 2024?")
        self.assertIn("Apple", follow_up)
        self.assertIn("FY2024", follow_up)
        self.assertIn("$93,736M", follow_up)

    def test_comparison_ranking(self) -> None:
        reply = self.bot.ask("Which company had the highest revenue in 2025?")
        self.assertIn("1. Apple: $416,161M", reply)
        self.assertIn("2. Microsoft: $281,724M", reply)
        self.assertIn("3. Tesla: $94,827M", reply)

    def test_unsupported_year_and_fallback(self) -> None:
        self.assertIn("only have fiscal year data", self.bot.ask("What was Apple's revenue in 2020?"))
        self.assertIn("Sorry, I can only answer financial queries", self.bot.ask("Tell me a joke about cats"))

    def test_reset_context(self) -> None:
        self.bot.ask("What is Tesla's revenue in 2025?")
        self.assertEqual(self.bot.context.last_company, "Tesla")
        self.bot.ask("reset")
        self.assertIsNone(self.bot.context.last_company)


if __name__ == "__main__":
    unittest.main()
