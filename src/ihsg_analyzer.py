"""IHSG Analysis MCP Server - Yahoo Finance adapter"""
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Yahoo ticker mappings for IHSG
IHSG_TICKERS = {
    "^JKSE": "Indonesia Composite Index (IHSG)",
    "BBCA.JK": "Bank Central Asia",
    "TELK.JK": "Telkom Indonesia",
    "ADRO.JK": "Adaro Energy",
    "ASII.JK": "Astra International",
}


class IHSGAnalyzer:
    def __init__(self):
        self.cache = {}

    def get_ohlcv(self, ticker, interval="1d", period="1y"):
        """Fetch OHLCV data from Yahoo Finance"""
        try:
            df = yf.download(ticker, interval=interval, period=period, progress=False)
            if df.empty:
                return None
            return {
                "close": df['Close'].tolist(),
                "high": df['High'].tolist(),
                "low": df['Low'].tolist(),
                "open": df['Open'].tolist(),
                "volume": df['Volume'].tolist(),
                "dates": df.index.strftime('%Y-%m-%d').tolist()
            }
        except Exception as e:
            return {"error": str(e)}

    def calculate_ema(self, data, period):
        """Calculate Exponential Moving Average"""
        alpha = 2 / (period + 1)
        ema = [data[0]]
        for price in data[1:]:
            ema.append(alpha * price + (1 - alpha) * ema[-1])
        return ema

    def calculate_rsi(self, data, period=14):
        """Calculate Relative Strength Index"""
        deltas = [data[i+1] - data[i] for i in range(len(data)-1)]
        gains = [max(d, 0) for d in deltas]
        losses = [-min(d, 0) for d in deltas]

        # Simple average first
        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period

        rsi = [50]  # Start with 50
        for i in range(period, len(gains)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            if avg_loss == 0:
                rsi.append(100)
            else:
                rs = avg_gain / avg_loss
                rsi.append(100 - (100 / (1 + rs)))

        # Pad for early periods
        rsi = [50] * (period - 1) + rsi
        return rsi[:len(data)]

    def analyze(self, ticker="^JKSE", interval="1d"):
        """Full analysis for a ticker"""
        data = self.get_ohlcv(ticker, interval)
        if not data or 'error' in data:
            return {"error": data.get('error', 'No data')}

        closes = data['close']
        if len(closes) < 50:
            return {"error": f"Insufficient data: {len(closes)} points"}

        last_close = closes[-1]
        prev_close = closes[-2] if len(closes) > 1 else last_close
        change = last_close - prev_close
        pct_change = (change / prev_close) * 100

        # Technical indicators
        ema_20 = self.calculate_ema(closes, 20)
        ema_50 = self.calculate_ema(closes, 50)
        rsi = self.calculate_rsi(closes, 14)

        # Latest values
        last_ema20 = ema_20[-1]
        last_ema50 = ema_50[-1]
        last_rsi = rsi[-1]

        # Trend determination
        trend = "BULLISH" if last_ema20 > last_ema50 else "BEARISH"
        rsi_signal = "OVERBOUGHT" if last_rsi > 70 else ("OVERSOLD" if last_rsi < 30 else "NEUTRAL")

        # Support/Resistance (simplified: recent lows/highs)
        recent_low = min(closes[-30:])
        recent_high = max(closes[-30:])

        return {
            "ticker": ticker,
            "interval": interval,
            "price": round(last_close, 2),
            "change": round(change, 2),
            "pct_change": round(pct_change, 2),
            "trend": trend,
            "ema20": round(last_ema20, 2),
            "ema50": round(last_ema50, 2),
            "rsi": round(last_rsi, 2),
            "rsi_signal": rsi_signal,
            "support": round(recent_low, 2),
            "resistance": round(recent_high, 2),
            "analysis_time": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }

    def multi_timeframe(self, ticker="^JKSE"):
        """Analyze multiple timeframes"""
        intervals = ["1d", "1wk", "1mo"]
        results = {}
        for interval in intervals:
            results[interval] = self.analyze(ticker, interval)
        return results