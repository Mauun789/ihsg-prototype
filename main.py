"""MCP Entry Point for IHSG Analyzer"""
import sys
import json
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from ihsg_analyzer import IHSGAnalyzer
from telegram_notify import TelegramNotifier

analyzer = IHSGAnalyzer()
notifier = TelegramNotifier()


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Missing command"}))
        sys.exit(1)

    command = sys.argv[1]

    if command == "analyze":
        ticker = sys.argv[2] if len(sys.argv) > 2 else "^JKSE"
        interval = sys.argv[3] if len(sys.argv) > 3 else "1d"
        result = analyzer.analyze(ticker, interval)
        print(json.dumps(result, indent=2))
        # Send to Telegram if enabled
        if notifier.enabled and 'error' not in result:
            notifier.send_ihsg_analysis(result)

    elif command == "multi":
        ticker = sys.argv[2] if len(sys.argv) > 2 else "^JKSE"
        result = analyzer.multi_timeframe(ticker)
        print(json.dumps(result, indent=2))

    elif command == "overview":
        result = analyzer.analyze()
        print(json.dumps(result, indent=2))

    else:
        print(json.dumps({"error": f"Unknown command: {command}"}))
        sys.exit(1)


if __name__ == "__main__":
    main()