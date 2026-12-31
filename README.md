# FinPulse — 10-K Financial Analysis Chatbot

A modular, rule-based Python chatbot built for the **BCG GenAI Virtual Job Simulation (Forage)** that turns FY2023–FY2025 SEC 10-K filings for **Microsoft**, **Apple**, and **Tesla** into interactive financial insights via both a terminal CLI and a dark-mode Flask web interface.

## Features
- **Grounded data loading:** Reads `BCG_GenAI_Financial_Data_Extraction_Example.xlsx` (`Extracted Data` tab) automatically if placed in `data/`, with fallback to `data/financials.csv` (monetary values in USD millions).
- **Financial analytics engine:** Computes YoY growth, percentage-point margin shifts, FY2023–FY2025 CAGR, profit margin, shareholders' equity, and liabilities-to-assets ratios on demand.
- **Multi-turn context memory:** Tracks the active company, fiscal year, and metric so follow-ups like `"What about net income?"` or `"And in 2024?"` resolve naturally.
- **Resilient handling:** Catches unsupported years, missing cells, and out-of-scope questions with `difflib`-powered query suggestions.
- **Dual interface & test coverage:** Interactive CLI (`cli.py`), Flask web UI (`app.py`), and 10 automated `unittest` cases.

## Quick Start
```bash
pip install -r requirements.txt

# Run terminal chatbot
python cli.py

# Or run Flask web UI at [http://127.0.0.1:5000](http://127.0.0.1:5000)
python app.py

# Run tests, write test_results.txt, and build submission zip
python generate_report.py
python package_submission.py
