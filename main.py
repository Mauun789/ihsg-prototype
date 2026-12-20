#!/usr/bin/env python3
###############################################################################
#                          IHSG ANALYSIS MCP SERVER                           #
###############################################################################



"""
IHSG Analysis MCP Entry Point

Command-line interface for Hermes MCP integration.
Analyzes IHSG (Indonesia Composite Index) using Yahoo Finance data.

Usage:
    python main.py analyze <ticker> <interval>
    python main.py multi <ticker>
    python main.py overview

Examples:
    python main.py analyze ^JKSE 1d
    python main.py multi ^JKSE
    python main.py overview
"""

import sys
import json
import os
import traceback

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from ihsg_analyzer import IHSGAnalyzer
from telegram_notify import TelegramNotifier


def setup_project():
    """Initialize analyzer and notifier instances."""
    analyzer = IHSGAnalyzer()
    notifier = TelegramNotifier()
    return analyzer, notifier


def cmd_analyze(args, analyzer, notifier):
    """Handle the 'analyze' command.

    Args:
        args: List of command arguments [ticker, interval]
        analyzer: IHSGAnalyzer instance
        notifier: TelegramNotifier instance
    """
    # Parse arguments with defaults
    ticker = args[2] if len(args) > 2 else "^JKSE"
    interval = args[3] if len(args) > 3 else "1d"

    # Validate interval
    valid_intervals = ["1d", "1wk", "1mo"]
    if interval not in valid_intervals:
        result = {
            "error": f"Interval invalid: {interval}",
            "valid_intervals": valid_intervals,
            "command": "analyze",
            "ticker": ticker,
        }
        print(json.dumps(result, indent=2))
        return

    # Validate ticker exists in supported list
    supported_tickers = ["^JKSE", "BBCA.JK", "TELK.JK", "ADRO.JK", "ASII.JK"]
    if ticker not in supported_tickers:
        result = {
            "error": f"Ticker not in supported list: {ticker}",
            "supported": supported_tickers,
            "command": "analyze",
            "ticker": ticker,
        }
        print(json.dumps(result, indent=2))
        return

    try:
        result = analyzer.analyze(ticker, interval)

        # Send to Telegram if enabled and no error
        if notifier.enabled and "error" not in result:
            try:
                notifier.send_ihsg_analysis(result)
            except Exception as e:
                print(f"[Telegram send error: {e}]", file=sys.stderr)

        print(json.dumps(result, indent=2))

    except Exception as e:
        error_result = {
            "error": str(e),
            "command": "analyze",
            "ticker": ticker,
            "interval": interval,
            "traceback": traceback.format_exc(),
        }
        print(json.dumps(error_result, indent=2))


def cmd_multi(args, analyzer, notifier):
    """Handle the 'multi' command for multi-timeframe analysis."""
    ticker = args[2] if len(args) > 2 else "^JKSE"

    # Validate ticker
    supported_tickers = ["^JKSE", "BBCA.JK", "TELK.JK", "ADRO.JK", "ASII.JK"]
    if ticker not in supported_tickers:
        result = {
            "error": f"Ticker not supported: {ticker}",
            "supported": supported_tickers,
            "command": "multi",
            "ticker": ticker,
        }
        print(json.dumps(result, indent=2))
        return

    try:
        result = analyzer.multi_timeframe(ticker)

        # Send to Telegram if enabled
        if notifier.enabled and "error" not in result:
            try:
                notifier.send_ihsg_analysis(result)
            except Exception as e:
                print(f"[Telegram send error: {e}]", file=sys.stderr)

        print(json.dumps(result, indent=2))

    except Exception as e:
        error_result = {
            "error": str(e),
            "command": "multi",
            "ticker": ticker,
            "traceback": traceback.format_exc(),
        }
        print(json.dumps(error_result, indent=2))


def cmd_overview(args, analyzer, notifier):
    """Handle the 'overview' command for quick market overview."""
    ticker = args[2] if len(args) > 2 else "^JKSE"

    # Validate ticker
    supported_tickers = ["^JKSE", "BBCA.JK", "TELK.JK", "ADRO.JK", "ASII.JK"]
    if ticker not in supported_tickers:
        result = {
            "error": f"Ticker not supported: {ticker}",
            "supported": supported_tickers,
            "command": "overview",
            "ticker": ticker,
        }
        print(json.dumps(result, indent=2))
        return

    try:
        result = analyzer.analyze(ticker, "1d")

        # Send to Telegram if enabled
        if notifier.enabled and "error" not in result:
            try:
                notifier.send_ihsg_analysis(result)
            except Exception as e:
                print(f"[Telegram send error: {e}]", file=sys.stderr)

        print(json.dumps(result, indent=2))

    except Exception as e:
        error_result = {
            "error": str(e),
            "command": "overview",
            "ticker": ticker,
            "traceback": traceback.format_exc(),
        }
        print(json.dumps(error_result, indent=2))


def main():
    """Main entry point for the MCP CLI."""
    if len(sys.argv) < 2:
        error_result = {
            "error": "Missing command",
            "valid_commands": ["analyze", "multi", "overview"],
            "usage": "python main.py <command> [ticker] [interval]",
        }
        print(json.dumps(error_result, indent=2))
        sys.exit(1)

    command = sys.argv[1]

    # Setup components
    analyzer, notifier = setup_project()

    # Route to appropriate command handler
    try:
        if command == "analyze":
            cmd_analyze(sys.argv, analyzer, notifier)
        elif command == "multi":
            cmd_multi(sys.argv, analyzer, notifier)
        elif command == "overview":
            cmd_overview(sys.argv, analyzer, notifier)
        else:
            error_result = {
                "error": f"Unknown command: {command}",
                "valid_commands": ["analyze", "multi", "overview"],
            }
            print(json.dumps(error_result, indent=2))
            sys.exit(1)

    except KeyboardInterrupt:
        print("\nOperation cancelled by user", file=sys.stderr)
        sys.exit(0)

    except Exception as e:
        error_result = {
            "error": f"Unexpected error: {str(e)}",
            "traceback": traceback.format_exc(),
        }
        print(json.dumps(error_result, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()