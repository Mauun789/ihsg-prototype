"""Telegram notification for MCP"""
import os
import requests
from datetime import datetime


class TelegramNotifier:
    def __init__(self):
        self.bot_token = os.getenv('TELEGRAM_BOT_TOKEN')
        self.chat_id = os.getenv('TELEGRAM_CHAT_ID')
        self.enabled = bool(self.bot_token and self.chat_id)

    def send(self, message, parse_mode='Markdown'):
        """Send message to Telegram chat"""
        if not self.enabled:
            print(f"[Telegram disabled] {message[:100]}")
            return False

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": parse_mode
        }

        try:
            resp = requests.post(url, json=payload, timeout=10)
            resp.raise_for_status()
            return True
        except Exception as e:
            print(f"[Telegram error] {e}")
            return False

    def send_ihsg_analysis(self, analysis):
        """Format and send IHSG analysis to Telegram"""
        if not self.enabled:
            return False

        trend_emoji = "🟢" if analysis['trend'] == 'BULLISH' else "🔴"
        rsi_emoji = "🔥" if analysis['rsi_signal'] == 'OVERBOUGHT' else ("🧊" if analysis['rsi_signal'] == 'OVERSOLD' else "⚪")

        message = f"*IHSG Analysis*\n"
        message += f"Ticker: `{analysis['ticker']}`\n"
        message += f"Interval: {analysis['interval']}\n"
        message += f"Harga: *Rp {analysis['price']:,}*\n"
        message += f"Change: *{analysis['pct_change']:.2f}%*\n"
        message += f"Tren: {trend_emoji} {analysis['trend']}\n"
        message += f"RSI: {rsi_emoji} {analysis['rsi']} ({analysis['rsi_signal']})\n"
        message += f"Support: *Rp {analysis['support']:,}*\n"
        message += f"Resistance: *Rp {analysis['resistance']:,}*\n"
        message += f"Waktu: {analysis['analysis_time']}\n"

        return self.send(message)