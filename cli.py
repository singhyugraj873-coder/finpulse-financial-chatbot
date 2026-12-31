from __future__ import annotations

from chatbot_engine import FinancialChatbot


def main() -> None:
    bot = FinancialChatbot()
    print("=" * 64)
    print("FinPulse — BCG GenAI Financial Analysis Chatbot (CLI)")
    print(f"Data source : {bot.data.source_label}")
    print(f"Companies   : {', '.join(bot.data.companies)}")
    print(f"Years       : FY{bot.data.earliest_year} - FY{bot.data.latest_year}")
    print("Type 'help' for sample questions, 'reset' to clear memory, or 'exit'.")
    print("=" * 64)

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBot: Session ended. Goodbye!")
            break

        if user_input.lower() in {"exit", "quit", "q", "bye"}:
            print("Bot: Thanks for using FinPulse. Goodbye!")
            break

        reply = bot.ask(user_input)
        print(f"\nBot:\n{reply}")


if __name__ == "__main__":
    main()
