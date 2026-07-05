# ⚡ PROMETHEUS — Global Risk & Market Intelligence Terminal v3.1

Prometheus is an advanced, desktop-based global risk and market intelligence terminal. Built with Python and Tkinter, it integrates real-time market data, quantitative technical analysis, and AI-driven insights to monitor global financial risks.

## 🚀 Key Features

* **Live Market Dashboard:** Real-time tracking for major indices (S&P 500, NASDAQ), commodities (Gold, Oil, Copper), forex, and crypto (BTC, ETH) with intraday 15-minute and daily change metrics.
* **AI Market Analyst:** Powered by the Groq API (Llama 3.3 70B), the terminal generates urgent volatility alerts, deep macro reports, and translates live financial news into professional trading jargon.
* **The "Doom Clock" (Kıyamet Saati):** A VIX-based visual risk meter that evaluates global market fear, liquidity, and Volatility Risk Premium (VRP).
* **Quantitative Technical Engine:** Custom-built TA engine calculating RSI, MACD, Bollinger Bands, ATR, EMA, Realized Volatility, Z-Scores, Sharpe Ratio, Beta, and Hurst Exponents without heavy external trading dependencies.
* **Probability & Distribution:** Runs Monte Carlo simulations (500 paths, 5 days projected) for major assets and calculates VaR/CVaR statistics alongside Shannon Entropy.
* **Correlation Matrix:** Generates a 30-day rolling Pearson correlation heatmap for major asset classes.
* **Macro Calendar:** Tracks major global economic events (FOMC, NFP, CPI) with live countdowns and global market hours.

## 🛠️ Prerequisites

* Python 3.8+
* A valid [Groq API Key](https://console.groq.com)

## 📦 Installation
2. Install dependencies:
Bash

pip install numpy yfinance feedparser groq

(Linux Users: You may need to install python3-tkinter and libnotify via your package manager, e.g., sudo dnf install python3-tkinter libnotify)

3. Configure your API Key:
Export your Groq API key as an environment variable:
Bash

export GROQ_API_KEY="gsk_your_api_key_here"

🚀 Usage

Run the terminal via command line:
Bash

python3 prometheus_terminal.py

⚙️ Configuration

You can adjust system parameters directly in the CONFIG section of prometheus_terminal.py:

    UPDATE_INTRADAY: Refresh rate for main tickers (Default: 8 seconds)

    MC_SIMS / MC_DAYS: Monte Carlo simulation parameters (Default: 500 paths, 5 days)

    ALERT_THRESH_PCT: 15-minute price change threshold to trigger an AI alert (Default: 0.9%)

⚠️ Disclaimer

Prometheus is a quantitative analysis and intelligence tool designed for educational and informational purposes only. It does not provide financial advice. Always conduct your own due diligence before making any trading decisions.
**1. Clone the repository:**
```bash
git clone [https://github.com/yourusername/prometheus-terminal.git](https://github.com/yourusername/prometheus-terminal.git)
cd prometheus-terminal

2. Install dependencies:
Bash

pip install numpy yfinance feedparser groq

(Linux Users: You may need to install python3-tkinter and libnotify via your package manager, e.g., sudo dnf install python3-tkinter libnotify)

3. Configure your API Key:
Export your Groq API key as an environment variable:
Bash

export GROQ_API_KEY="gsk_your_api_key_here"

🚀 Usage

Run the terminal via command line:
Bash

python3 prometheus_terminal.py

⚙️ Configuration

You can adjust system parameters directly in the CONFIG section of prometheus_terminal.py:

    UPDATE_INTRADAY: Refresh rate for main tickers (Default: 8 seconds)

    MC_SIMS / MC_DAYS: Monte Carlo simulation parameters (Default: 500 paths, 5 days)

    ALERT_THRESH_PCT: 15-minute price change threshold to trigger an AI alert (Default: 0.9%)

⚠️ Disclaimer

Prometheus is a quantitative analysis and intelligence tool designed for educational and informational purposes only. It does not provide financial advice. Always conduct your own due diligence before making any trading decisions.
