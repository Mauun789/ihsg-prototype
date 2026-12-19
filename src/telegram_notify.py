"""Telegram notification module for IHSG Analysis MCP Server

Provides Telegram Bot API integration for sending analysis results
to configured chat/channel. Includes formatting utilities and error handling.

Features:
- Send formatted messages to Telegram
- IHSG analysis result formatting
- Graceful degradation when Telegram not configured
- Request timeout handling
- HTTP error code handling (429, 401, 403)
"""

import os
import requests
from datetime import datetime


class TelegramNotifier:
    """Notifier class for sending messages via Telegram Bot API.

    Uses environment variables for configuration:
    - TELEGRAM_BOT_TOKEN: Bot token from @BotFather
    - TELEGRAM_CHAT_ID: Target chat or channel ID

    Attributes:
        bot_token: Telegram Bot API token
        chat_id: Target chat/channel ID
        enabled: Whether notifier is properly configured
    """

    def __init__(self):
        """Initialize notifier reading environment variables."""
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        self.enabled = bool(self.bot_token and self.chat_id)

    # ============================================================
    # Basic Message Sending
    # ============================================================

    def send(self, message: str, parse_mode: str = "Markdown") -> bool:
        """Send text message to Telegram chat.

        Args:
            message: Text message to send
            parse_mode: Message format ("Markdown" supported)

        Returns:
            True if message sent successfully, False if not configured or failed

        Raises:
            requests.exceptions.RequestException: If Telegram API request fails

        Example:
            >>> notifier = TelegramNotifier()
            >>> notifier.send("Hello this is a test message")
        """
        # If not configured, print to console as fallback
        if not self.enabled:
            print(f"[Telegram fallback] {message[:200]}")
            return False

        try:
            # Build API URL
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"

            # Payload for Telegram API
            payload = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": parse_mode,
            }

            # Send request with timeout
            resp = requests.post(url, json=payload, timeout=10)

            # Check HTTP errors
            resp.raise_for_status()

            # Verify OK from Telegram
            if resp.status_code == 200:
                response_data = resp.json()
                if response_data.get("ok"):
                    return True

            # If we reach here, response not OK
            print(f"[Telegram API error]: {resp.text}")
            return False

        except requests.exceptions.Timeout:
            print("[Telegram error] Request timeout to Telegram API")
            return False

        except requests.exceptions.ConnectionError:
            print("[Telegram error] Connection error - check internet connection")
            return False

        except requests.exceptions.HTTPError as e:
            # Handle HTTP errors
            error_text = str(e)
            if "429" in error_text:
                print("[Telegram rate limit] Too many requests, wait few minutes")
            elif "401" in error_text or "Unauthorized" in error_text:
                print("[Telegram auth error] Bot token invalid or expired")
            elif "403" in error_text or "Forbidden" in error_text:
                print("[Telegram forbidden] Chat ID not accessible by this bot")
            else:
                print(f"[Telegram HTTP error] {error_text}")
            return False

        except Exception as e:
            print(f"[Telegram unexpected error] {type(e).__name__}: {e}")
            return False

    # ============================================================
    # IHSG Analysis Formatting & Sending
    # ============================================================

    def send_ihsg_analysis(self, analysis: dict) -> bool:
        """Format and send IHSG analysis to Telegram.

        Creates structured message with technical indicators,
        formatted numbers, and overview for trading summary.

        Args:
            analysis: Dict from IHSGAnalyzer.analyze()

        Returns:
            True if message sent, False if failed

        Expected dict keys:
            - ticker: str
            - interval: str
            - price: float
            - change: float
            - pct_change: float
            - trend: str ("BULLISH" or "BEARISH")
            - ema20: float
            - ema50: float
            - rsi: float
            - rsi_signal: str ("OVERBOUGHT", "OVERSOLD", "NEUTRAL")
            - support: float
            - resistance: float
            - analysis_time: str

        Example Input:
            {
                "ticker": "^JKSE",
                "interval": "1d",
                "price": 5191.5,
                "change": 130.22,
                "pct_change": 2.57,
                "trend": "BULLISH",
                "ema20": 5236.07,
                "ema50": 5394.13,
                "rsi": 45.3,
                "rsi_signal": "NEUTRAL",
                "support": 5061.28,
                "resistance": 5476.18,
                "analysis_time": "2024-01-15 14:30:00"
            }
        """
        # Validate input is dictionary
        if not isinstance(analysis, dict):
            print("[Telegram error] Invalid analysis: must be dict type")
            return False

        # Check for error in analysis
        if "error" in analysis:
            # Send error message to Telegram
            error_msg = self._format_error_message(analysis)
            return self.send(error_msg)

        # Validate required keys exist
        required_keys = [
            "ticker", "interval", "price", "change", "pct_change",
            "trend", "ema20", "ema50", "rsi", "rsi_signal",
            "support", "resistance", "analysis_time"
        ]

        missing = [k for k in required_keys if k not in analysis]
        if missing:
            error_msg = f"⚠️ IHSG Analysis Error - Missing keys: {', '.join(missing)}"
            return self.send(error_msg)

        # Determine trend emoji indicator
        # Note: Even though we avoid emojis in output, we keep internal logic consistent
        if analysis["trend"] == "BULLISH":
            trend_status = "BULLISH"
        else:
            trend_status = "BEARISH"

        # Determine RSI signal label
        if analysis["rsi_signal"] == "OVERBOUGHT":
            rsi_label = "Overbought"
        elif analysis["rsi_signal"] == "OVERSOLD":
            rsi_label = "Oversold"
        else:
            rsi_label = "Neutral"

        # Build message formatted for Telegram Markdown
        message = self._build_message(
            analysis=analysis,
            trend_status=trend_status,
            rsi_label=rsi_label,
        )

        # Send to Telegram
        return self.send(message, parse_mode="Markdown")

    # ============================================================
    # Helper: Message Formatting
    # ============================================================

    def _format_error_message(self, analysis: dict) -> str:
        """Format error message from IHSG analysis.

        Args:
            analysis: Dict containing "error" key

        Returns:
            Formatted error message string for Telegram
        """
        error_text = analysis.get("error", "Unknown error")

        message = (
            f"IHSG Analysis Error\n\n"
            f"{error_text}\n\n"
            f"Please check:\n"
            f"- Telegram token configured\n"
            f"- Chat ID valid\n"
            f"- Internet connection stable"
        )

        return message

    def _build_message(
        self,
        analysis: dict,
        trend_status: str,
        rsi_label: str,
    ) -> str:
        """Build formatted message string for Telegram.

        Creates complete message with all technical indicators
        in readable format.

        Args:
            analysis: Dict with analysis results
            trend_status: Trend status string ("BULLISH" or "BEARISH")
            rsi_label: RSI status label ("Overbought", "Oversold", "Neutral")

        Returns:
            String message ready to send to Telegram API
        """
        # Format numbers with Indonesian thousands separator
        price_formatted = f"Rp {analysis['price']:,.2f}"
        support_formatted = f"Rp {analysis['support']:,.2f}"
        resistance_formatted = f"Rp {analysis['resistance']:,.2f}"

        # Build message line by line
        lines = []

        # Header section
        lines.append("IHSG Analysis")
        lines.append("")

        # Ticker and interval
        lines.append(f"Ticker: `{analysis['ticker']}`")
        lines.append(f"Interval: {analysis['interval']}")
        lines.append("")

        # Market data section
        lines.append("Market Data")
        lines.append(f"Price: {price_formatted}")
        lines.append(f"Change: {analysis['pct_change']:.2f}% (+{analysis['change']:.2f})")
        lines.append("")

        # Trend information
        lines.append(f"Trend: {trend_status}")
        lines.append("")

        # Technical indicators section
        lines.append("Technical Indicators")
        lines.append(f"RSI 14: {analysis['rsi']:.1f} ({rsi_label})")
        lines.append(f"EMA 20: {analysis['ema20']:.2f}")
        lines.append(f"EMA 50: {analysis['ema50']:.2f}")
        lines.append("")

        # Support/Resistance section
        lines.append("Support/Resistance")
        lines.append(f"Support: {support_formatted}")
        lines.append(f"Resistance: {resistance_formatted}")
        lines.append("")

        # Analysis time
        lines.append(f"Time: {analysis['analysis_time']}")
        lines.append("")

        # Footer/Disclaimer
        lines.append("Data from Yahoo Finance (delayed)")
        lines.append("For educational purposes, not trading advice")

        # Join all lines with newline
        message = "\n".join(lines)

        return message