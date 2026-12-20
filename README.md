###############################################################################
#                          IHSG ANALYSIS MCP SERVER                           #
###############################################################################

# IHSG Analysis MCP

A technical analysis server for Indonesian Stock Index (IHSG) using Yahoo Finance data, with technical indicators and Telegram notification output.

## Overview

This project provides an MCP (Modular Computing Platform) server for analyzing the Indonesia Composite Index (IHSG) using freely available Yahoo Finance data. The system calculates technical indicators including EMA (Exponential Moving Average), RSI (Relative Strength Index), and support/resistance levels.

## Features

- Multi-timeframe analysis (daily, weekly, monthly)
- Technical indicator calculation (EMA, RSI)
- Support and resistance level detection
- JSON output format for MCP integration
- Telegram notification capability
- Input validation and error handling

## Installation

### Prerequisites

- Python 3.10 or higher
- Git (optional, for cloning)

### Quick Start

```bash
# Clone the repository
git clone https://github.com/username/ihsg-analysis.git
cd ihsg-analysis

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
# Copy .env.example to .env and fill in your Telegram credentials
cp .env.example .env

# Edit .env with your Telegram Bot Token and Chat ID
# - Get bot token from @BotFather in Telegram
# - Get chat ID by sending /start to your bot and using @userinfobot

# Run analysis
python main.py analyze ^JKSE 1d
```

## Configuration

### Environment Variables

Create a `.env` file with the following variables:

```
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
```

### Obtaining Telegram Credentials

1. **Bot Token**: Message @BotFather on Telegram and use `/newbot` command
2. **Chat ID**: Message @userinfobot on Telegram or use getUpdates API endpoint

## Usage Commands

### Single Analysis

```bash
python main.py analyze ^JKSE 1d
```

Parameters:
- `ticker`: Stock symbol (e.g., ^JKSE for IHSG, BBCA.JK for BBCA)
- `interval`: Timeframe (1d, 1wk, 1mo)

### Multi-timeframe Analysis

```bash
python main.py multi ^JKSE
```

### Quick Overview

```bash
python main.py overview
```

## Technical Details

### Indicator Calculations

**EMA (Exponential Moving Average)**
- EMA 20: Short-term trend indicator
- EMA 50: Medium-term trend indicator
- Trend is BULLISH when EMA20 > EMA50, BEARISH otherwise

**RSI (Relative Strength Index)**
- Period: 14 days
- Values above 70: OVERBOUGHT condition
- Values below 30: OVERSOLD condition
- Values between 30-70: NEUTRAL

**Support/Resistance**
- Calculated from recent 30-day low/high prices
- Used as price floor and ceiling levels

### Data Source

- Yahoo Finance (yfinance library)
- Data is delayed (typically 15-20 minutes)
- Free to use, no API key required

## Project Structure

```
ihsg-analysis/
├── .env.example       # Template environment configuration
├── LICENSE            # MIT License
├── pyproject.toml     # Python package configuration
├── README.md          # This documentation
├── requirements.txt   # Python dependencies
├── main.py            # CLI entry point
└── src/
    ├── __init__.py    # Package initialization
    ├── ihsg_analyzer.py  # Core analysis engine
    └── telegram_notify.py  # Telegram notification module
```

## Requirements

```
yfinance>=1.9.0
pandas>=2.0.0
numpy>=1.24.0
requests>=2.31.0
python-dotenv>=1.0.0
```

## License

MIT License - Open source software free for commercial and non-commercial use.

## Disclaimer

Data provided by Yahoo Finance is delayed and intended for informational and educational purposes only. This tool is not financial advice and should not be used for real trading execution without proper real-time data feeds and risk management.

---

Built with Python and open-source libraries for market analysis education.