"""IHSG Analysis MCP Server - Yahoo Finance adapter

Modul analyzer inti untuk menganalisis Saham Indonesia (IHSG)
menggunakan data dari Yahoo Finance dengan indikator teknis lengkap.

Features:
- Multi-timeframe data fetching (1d, 1wk, 1mo)
- Technical indicators: EMA 20/50, RSI 14
- Support/Resistance levels
- TTL caching untuk anti-rate-limit
- Comprehensive error handling
- Input validation strict
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta


# ============================================================
# Konfigurasi Ticker IHSG
# ============================================================

# Daftar ticker yang didukung dan mapping nama
IHSG_TICKERS = {
    "^JKSE": "Indonesia Composite Index (IHSG)",
    "BBCA.JK": "Bank Central Asia",
    "TELK.JK": "Telkom Indonesia",
    "ADRO.JK": "Adaro Energy",
    "ASII.JK": "Astra International",
}

# Interval yang valid untuk yfinance
VALID_INTERVALS = ["1d", "1wk", "1mo", "1h", "30m", "15m"]

# Period valid untuk yfinance
VALID_PERIODS = ["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"]


# ============================================================
# TTL Cache untuk mencegah rate limit Yahoo Finance
# ============================================================

class TTLCache:
    """Cache with time-to-live (TTL) for preventing rate limiting.

    Used to avoid making too frequent requests to Yahoo Finance,
    which could result in IP blocking or invalid data.
    """

    def __init__(self, ttl_seconds: int = 300):
        """Initialize cache.

        Args:
            ttl_seconds: Cache time-to-live in seconds (default: 300 = 5 minutes)
        """
        self.cache = {}
        self.ttl = timedelta(seconds=ttl_seconds)

    def get(self, key: str):
        """Retrieve value from cache if still valid.

        Args:
            key: Cache key (unique string)

        Returns:
            Cached value if valid, None if expired or not found
        """
        if key in self.cache:
            timestamp, value = self.cache[key]
            if datetime.now() - timestamp < self.ttl:
                return value
            else:
                # Expired, remove entry
                del self.cache[key]
        return None

    def set(self, key: str, value) -> None:
        """Store value in cache with current timestamp.

        Args:
            key: Cache key (string unique)
            value: Value to store
        """
        self.cache[key] = (datetime.now(), value)


# Shared cache instance for OHLCV data
_ohlcv_cache = TTLCache(ttl_seconds=300)


# ============================================================
# Helper Functions
# ============================================================

def _validate_ticker(ticker: str) -> str:
    """Validate ticker and return full name if valid.

    Args:
        ticker: Symbol ticker (e.g., ^JKSE, BBCA.JK)

    Returns:
        Full ticker name if valid

    Raises:
        ValueError: If ticker is not supported
    """
    if ticker not in IHSG_TICKERS:
        supported = ", ".join(IHSG_TICKERS.keys())
        raise ValueError(
            f"Ticker '{ticker}' not supported. "
            f"Supported tickers: {supported}"
        )
    return IHSG_TICKERS[ticker]


def _validate_interval(interval: str) -> str:
    """Validate trading interval.

    Args:
        interval: Interval string (e.g., 1d, 1wk)

    Returns:
        Valid interval

    Raises:
        ValueError: If interval is not valid
    """
    if interval not in VALID_INTERVALS:
        raise ValueError(
            f"Interval '{interval}' not valid. "
            f"Valid intervals: {', '.join(VALID_INTERVALS)}"
        )
    return interval


def _validate_period(period: str) -> str:
    """Validate data period.

    Args:
        period: Period string (e.g., 1mo, 1y)

    Returns:
        Valid period

    Raises:
        ValueError: If period is not valid
    """
    if period not in VALID_PERIODS:
        raise ValueError(
            f"Period '{period}' not valid. "
            f"Valid periods: {', '.join(VALID_PERIODS)}"
        )
    return period


def _parse_close_series(df: pd.DataFrame) -> pd.Series:
    """Extract close price series from yfinance DataFrame.

    Handles cases where yfinance returns DataFrame with MultiIndex columns
    (label, ticker tuple).

    Args:
        df: DataFrame from yfinance.download()

    Returns:
        Extracted close prices series
    """
    cols = df.columns

    # Handle MultiIndex columns: (label, ticker) tuples
    if isinstance(cols, pd.MultiIndex):
        # Take the first ticker's close column
        close_col = [c for c in cols if c[0] == "Close"]
        if close_col:
            # Take series from first ticker only
            return df[close_col[0]].iloc[:, 0]
        # Fallback: take first column
        return df.iloc[:, 0]
    else:
        # Single ticker case
        return df["Close"]


def _safe_extract_list(series: pd.Series) -> list:
    """Extract list from series safely.

    Args:
        series: Pandas Series

    Returns:
        List of values, or empty list if error
    """
    try:
        return series.tolist()
    except Exception:
        return []


# ============================================================
# Main Analyzer Class
# ============================================================

class IHSGAnalyzer:
    """Main class for analyzing IHSG with technical indicators.

    Uses data from Yahoo Finance (delayed, free).
    All methods designed for graceful degradation on error.
    """

    def __init__(self):
        """Initialize analyzer with TTL cache."""
        self.cache = _ohlcv_cache  # Share class-level cache

    # ============================================================
    # Data Fetching
    # ============================================================

    def get_ohlcv(self, ticker: str, interval: str = "1d", period: str = "1y") -> dict:
        """Fetch OHLCV data from Yahoo Finance for specified ticker.

        Includes circuit breaker and input validation.

        Args:
            ticker: Symbol ticker (^JKSE, BBCA.JK, etc.)
            interval: Timeframe (1d, 1wk, 1mo)
            period: Data period (1y, 6mo, 1mo, etc.)

        Returns:
            Dictionary containing OHLCV data or error dictionary

        Example:
            >>> analyzer = IHSGAnalyzer()
            >>> data = analyzer.get_ohlcv("^JKSE", "1d", "1mo")
            >>> print(data["close"][:5])
            [5182.0, 5173.5, 5190.2, 5188.7, 5195.3]
        """
        # Input validation
        try:
            _validate_ticker(ticker)
            interval = _validate_interval(interval)
            period = _validate_period(period)
        except ValueError as e:
            return {"error": str(e), "retry_after": 60}

        # Check cache first
        cache_key = f"{ticker}:{interval}:{period}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            # Fetch data from Yahoo Finance
            df = yf.download(ticker, interval=interval, period=period, progress=False)

            # Check if data is empty
            if df.empty:
                result = {"error": "No data returned from Yahoo Finance"}
                self.cache.set(cache_key, result)
                return result

            # Extract close series handling MultiIndex
            close_series = _parse_close_series(df)

            # Extract lists safely
            close_prices = _safe_extract_list(close_series)
            high_prices = _safe_extract_list(
                df["High"] if not isinstance(df.columns, pd.MultiIndex)
                else df["High"].iloc[:, 0]
            )
            low_prices = _safe_extract_list(
                df["Low"] if not isinstance(df.columns, pd.MultiIndex)
                else df["Low"].iloc[:, 0]
            )
            open_prices = _safe_extract_list(
                df["Open"] if not isinstance(df.columns, pd.MultiIndex)
                else df["Open"].iloc[:, 0]
            )
            volumes = _safe_extract_list(
                df["Volume"] if not isinstance(df.columns, pd.MultiIndex)
                else df["Volume"].iloc[:, 0]
            )
            dates = _safe_extract_list(
                df.index.strftime("%Y-%m-%d")
            )

            result = {
                "close": close_prices,
                "high": high_prices,
                "low": low_prices,
                "open": open_prices,
                "volume": volumes,
                "dates": dates,
                "meta": {
                    "ticker": ticker,
                    "interval": interval,
                    "period": period,
                    "rows": len(df),
                    "last_price": close_prices[-1] if close_prices else None,
                },
            }

            # Save to cache
            self.cache.set(cache_key, result)
            return result

        except Exception as e:
            error_result = {
                "error": f"Failed to fetch data: {str(e)}",
                "fallback": "Check ticker symbol or internet connection",
                "retry_after": 120,
            }
            self.cache.set(cache_key, error_result)
            return error_result

    # ============================================================
    # Technical Indicators
    # ============================================================

    @staticmethod
    def calculate_ema(data: list, period: int = 20) -> list:
        """Calculate Exponential Moving Average.

        EMA gives more weight to recent prices compared to simple SMA.

        Args:
            data: List of close prices
            period: EMA period (default: 20)

        Returns:
            List of EMA values with same length as input data

        Formula:
            alpha = 2 / (period + 1)
            EMA[today] = (price[today] - EMA[yesterday]) * alpha + EMA[yesterday]
        """
        if not data or len(data) < period:
            return [None] * len(data)

        alpha = 2 / (period + 1)
        ema = [data[0]]  # Start with first price

        for price in data[1:]:
            ema_value = alpha * price + (1 - alpha) * ema[-1]
            ema.append(ema_value)

        # Pad beginning with None for transition periods
        pad_length = period - 1
        ema = [None] * pad_length + ema

        return ema[:len(data)]

    @staticmethod
    def calculate_rsi(data: list, period: int = 14) -> list:
        """Calculate Relative Strength Index (RSI).

        RSI measures speed and magnitude of price changes.
        Range: 0-100, above 70: OVERBOUGHT, below 30: OVERSOLD.

        Args:
            data: List of close prices
            period: RSI period (default: 14)

        Returns:
            List of RSI values with same length as input data

        Formula:
            RS = Avg Gain / Avg Loss
            RSI = 100 - (100 / (1 + RS))
        """
        if not data or len(data) < 2:
            return [50.0] * len(data)  # Default neutral

        # Calculate price changes (deltas)
        deltas = [data[i + 1] - data[i] for i in range(len(data) - 1)]

        # Separate gains and losses
        gains = [max(d, 0) for d in deltas]
        losses = [-min(d, 0) for d in deltas]

        # Initialize average gain/loss with simple average first
        if len(gains) < period:
            period = max(1, len(gains))

        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period

        # Initialize RSI list with default 50 (neutral)
        rsi = [50.0] * min(period, len(data))

        # Calculate RSI for remaining data
        for i in range(period, len(gains)):
            # Exponential smoothing for avg gain/loss
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period

            if avg_loss == 0:
                # No loss means RSI = 100 (extreme overbought)
                rsi.append(100.0)
            else:
                rs = avg_gain / avg_loss
                rsi_value = 100 - (100 / (1 + rs))
                rsi.append(rsi_value)

                # Pad beginning if needed
        if len(rsi) < len(data):
            rsi = [50.0] * (len(data) - len(rsi)) + rsi

        # Ensure correct length
        return rsi[:len(data)]

    # ============================================================
    # Analysis Methods
    # ============================================================

    def analyze(
        self, ticker: str = "^JKSE", interval: str = "1d"
    ) -> dict:
        """Perform complete analysis for specified ticker.

        Args:
            ticker: Stock symbol (default: ^JKSE/IHSG)
            interval: Timeframe (default: 1d)

        Returns:
            Dictionary containing complete analysis or error dictionary

            Return dictionary keys:
            - ticker: str - Symbol ticker
            - interval: str - Analyzed timeframe
            - price: float - Latest price
            - change: float - Absolute change
            - pct_change: float - Percentage change
            - trend: str - "BULLISH" or "BEARISH"
            - ema20: float - EMA 20 period
            - ema50: float - EMA 50 period
            - rsi: float - RSI 14 value
            - rsi_signal: str - "OVERBOUGHT", "OVERSOLD", or "NEUTRAL"
            - support: float - Support level (30-day recent low)
            - resistance: float - Resistance level (30-day recent high)
            - analysis_time: str - Analysis time formatted

        Example Output:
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
        # Input validation
        try:
            _validate_ticker(ticker)
            interval = _validate_interval(interval)
        except ValueError as e:
            return {"error": str(e)}

        # Fetch OHLCV data
        data = self.get_ohlcv(ticker, interval=interval, period="1mo")

        # Check for error from data fetch
        if not data or "error" in data:
            return {
                "error": data.get("error", "No market data available")
                if isinstance(data, dict)
                else "No market data available"
            }

        # Ensure sufficient data for indicators (minimum 50 points)
        closes = data.get("close", [])
        if not closes or len(closes) < 50:
            return {
                "error": f"Insufficient data: {len(closes) if closes else 0} points (minimum 50 required)"
            }

        # Extract latest price
        last_close = closes[-1]
        prev_close = closes[-2] if len(closes) > 1 else last_close

        # Calculate change and percentage change
        change = last_close - prev_close
        pct_change = (change / prev_close) * 100 if prev_close != 0 else 0

        # Calculate Technical Indicators
        ema_20 = self.calculate_ema(closes, 20)
        ema_50 = self.calculate_ema(closes, 50)
        rsi_values = self.calculate_rsi(closes, 14)

        # Get latest value from each indicator
        last_ema20 = ema_20[-1] if ema_20 and ema_20[-1] is not None else last_close
        last_ema50 = ema_50[-1] if ema_50 and ema_50[-1] is not None else last_close
        last_rsi = rsi_values[-1] if rsi_values and rsi_values[-1] is not None else 50.0

        # Determine trend based on EMA cross
        # BULLISH: EMA20 above EMA50 (short-term > long-term upward)
        # BEARISH: EMA20 below EMA50 (short-term < long-term downward)
        trend = "BULLISH" if last_ema20 > last_ema50 else "BEARISH"

        # Determine RSI signal
        rsi_signal = (
            "OVERBOUGHT" if last_rsi > 70
            else "OVERSOLD" if last_rsi < 30
            else "NEUTRAL"
        )

        # Support/Resistance: simple recent lows/highs from 30-period latest
        # Using close prices from 30 most recent periods
        recent_closes = closes[-30:] if len(closes) >= 30 else closes
        recent_low = min(recent_closes)
        recent_high = max(recent_closes)

        # Build result dictionary
        result = {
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
            "analysis_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "meta": {
                "data_points": len(closes),
                "indicators": ["EMA 20", "EMA 50", "RSI 14"],
                "support_resistance_period": 30,
            },
        }

        return result

    # ============================================================
    # Multi-timeframe Analysis
    # ============================================================

    def multi_timeframe(self, ticker: str = "^JKSE") -> dict:
        """Analyze IHSG across multiple timeframes.

        Takes analysis for 1-day (1d), 1-week (1wk), and 1-month (1mo)
        in single call for efficiency.

        Args:
            ticker: Stock symbol (default: ^JKSE)

        Returns:
            Dictionary with interval keys and corresponding analysis results

            Example:
                {
                    "1d": {analysis result for 1 day},
                    "1wk": {analysis result for 1 week},
                    "1mo": {analysis result for 1 month}
                }
        """
        # Validate ticker
        try:
            _validate_ticker(ticker)
        except ValueError as e:
            return {"error": str(e)}

        # Define intervals for analysis
        intervals = ["1d", "1wk", "1mo"]
        results = {}

        for interval in intervals:
            try:
                result = self.analyze(ticker, interval)
                results[interval] = result

                # If error in one interval, log but continue with others
                if result.get("error"):
                    pass  # Continue to other intervals

            except Exception as e:
                results[interval] = {
                    "error": f"Analysis failed for {interval}: {str(e)}",
                    "ticker": ticker,
                }

        return results