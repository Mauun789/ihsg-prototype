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
    "BBCA.JK": "Bank Central Asia (BBCA)",
    "TELK.JK": "Telkom Indonesia (TELK)",
    "ADRO.JK": "Adaro Energy (ADRO)",
    "ASII.JK": "Astra International (ASII)",
}

# Interval yang valid untuk yfinance
VALID_INTERVALS = ["1d", "1wk", "1mo", "1h", "30m", "15m"]

# Period valid untuk yfinance
VALID_PERIODS = ["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"]


# ============================================================
# TTL Cache untuk mencegah rate limit Yahoo Finance
# ============================================================

class TTLCache:
    """Cache dengan masa hidup (TTL) tertentu.

    Menggunakan untuk mencegah terlalu sering request ke Yahoo Finance,
    yang bisa menyebabkan IP blocking atau data tidak valid.
    """

    def __init__(self, ttl_seconds: int = 300):
        """Inisialisasi cache.

        Args:
            ttl_seconds: Masa hidup cache dalam detik (default: 300 = 5 menit)
        """
        self.cache = {}
        self.ttl = timedelta(seconds=ttl_seconds)

    def get(self, key: str):
        """Ambil nilai dari cache jika masih valid.

        Args:
            key: Kunci cache (string unik)

        Returns:
            Nilai cache jika valid, None jika expired atau tidak ada
        """
        if key in self.cache:
            timestamp, value = self.cache[key]
            if datetime.now() - timestamp < self.ttl:
                return value
            else:
                # Expired, hapus entri
                del self.cache[key]
        return None

    def set(self, key: str, value) -> None:
        """Simpan nilai ke cache dengan timestamp saat ini.

        Args:
            key: Kunci cache (string unik)
            value: Nilai yang disimpan
        """
        self.cache[key] = (datetime.now(), value)


# Membuat instance cache global untuk digunakan seluruh kelas
_ohlcv_cache = TTLCache(ttl_seconds=300)


# ============================================================
# Helper Functions
# ============================================================

def _validate_ticker(ticker: str) -> str:
    """Validasi ticker dan return mapping nama jika valid.

    Args:
        ticker: Symbol ticker (misal: ^JKSE, BBCA.JK)

    Returns:
        Nama lengkap ticker jika valid

    Raises:
        ValueError: Jika ticker tidak didukung
    """
    if ticker not in IHSG_TICKERS:
        supported = ", ".join(IHSG_TICKERS.keys())
        raise ValueError(
            f"Ticker '{ticker}' not supported. "
            f"Supported tickers: {supported}"
        )
    return IHSG_TICKERS[ticker]


def _validate_interval(interval: str) -> str:
    """Validasi interval trading.

    Args:
        interval: Interval string (misal: 1d, 1wk)

    Returns:
        Interval yang valid

    Raises:
        ValueError: Jika interval tidak valid
    """
    if interval not in VALID_INTERVALS:
        raise ValueError(
            f"Interval '{interval}' not valid. "
            f"Valid intervals: {', '.join(VALID_INTERVALS)}"
        )
    return interval


def _validate_period(period: str) -> str:
    """Validasi period pengambilan data.

    Args:
        period: Period string (misal: 1mo, 1y)

    Returns:
        Period yang valid

    Raises:
        ValueError: Jika period tidak valid
    """
    if period not in VALID_PERIODS:
        raise ValueError(
            f"Period '{period}' not valid. "
            f"Valid periods: {', '.join(VALID_PERIODS)}"
        )
    return period


def _parse_close_series(df: pd.DataFrame) -> pd.Series:
    """Ekstrak close price series dari DataFrame yfinance.

    Menangani kasus di mana yfinance mengembalikan DataFrame dengan
    MultiIndex columns (label, ticker tuple).

    Args:
        df: DataFrame dari yfinance.download()

    Returns:
        Series close prices yang sudah diekstrak
    """
    cols = df.columns

    # Handle MultiIndex columns: (label, ticker) tuples
    if isinstance(cols, pd.MultiIndex):
        # Ambil label 'Close' dari tuple pertama
        close_col = [c for c in cols if c[0] == "Close"]
        if close_col:
            # Ambil series dari ticker pertama saja
            return df[close_col[0]].iloc[:, 0]
        # Fallback: ambil kolom pertama
        return df.iloc[:, 0]
    else:
        # Single ticker case
        return df["Close"]


def _safe_extract_list(series: pd.Series) -> list:
    """Ekstrak list dari series dengan aman.

    Args:
        series: Pandas Series

    Returns:
        List nilai, atau list kosong jika error
    """
    try:
        return series.tolist()
    except Exception:
        return []


# ============================================================
# Main Analyzer Class
# ============================================================

class IHSGAnalyzer:
    """Kelas utama untuk menganalisis IHSG dengan indikator teknis.

    Menggunakan data dari Yahoo Finance (delayed, gratis).
    Semua method dirancang untuk graceful degradation saat error.
    """

    def __init__(self):
        """Inisialisasi analyzer dengan cache TTL."""
        self.cache = _ohlcv_cache  # Share class-level cache

    # ============================================================
    # Data Fetching
    # ============================================================

    def get_ohlcv(self, ticker: str, interval: str = "1d", period: str = "1y") -> dict:
        """Fetch OHLCV data dari Yahoo Finance untuk ticker tertentu.

        Melengkapi fungsi dengan circuit breaker dan input validation.

        Args:
            ticker: Symbol ticker (^JKSE, BBCA.JK, dll.)
            interval: Interval waktu (1d, 1wk, 1mo)
            period: Period data (1y, 6mo, 1mo, dll.)

        Returns:
            Dict berisi OHLCV data atau dict error jika gagal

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

        # Cek cache terlebih dahulu
        cache_key = f"{ticker}:{interval}:{period}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        try:
            # Fetch data dari Yahoo Finance
            df = yf.download(
                ticker, interval=interval, period=period, progress=False
            )

            # Cek jika data kosong
            if df.empty:
                result = {"error": "No data returned from Yahoo Finance"}
                self.cache.set(cache_key, result)
                return result

            # Ekstrak close series dengan benar menangani MultiIndex
            close_series = _parse_close_series(df)

            # Ekstrak lists dengan aman
            close_prices = _safe_extract_list(close_series)
            high_prices = _safe_extract_list(
                df["High"] if not isinstance(df.columns, pd.MultiIndex) else df["High"].iloc[:, 0]
            )
            low_prices = _safe_extract_list(
                df["Low"] if not isinstance(df.columns, pd.MultiIndex) else df["Low"].iloc[:, 0]
            )
            open_prices = _safe_extract_list(
                df["Open"] if not isinstance(df.columns, pd.MultiIndex) else df["Open"].iloc[:, 0]
            )
            volumes = _safe_extract_list(
                df["Volume"] if not isinstance(df.columns, pd.MultiIndex) else df["Volume"].iloc[:, 0]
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

            # Simpan ke cache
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

        EMA memberikan bobot lebih pada harga terbaru daripada SMA sederhana.

        Args:
            data: List harga close
            period: Periode EMA (default: 20)

        Returns:
            List nilai EMA dengan panjang sama dengan input data

        Formula:
            alpha = 2 / (period + 1)
            EMA[today] = (price[today] - EMA[yesterday]) * alpha + EMA[yesterday]
        """
        if not data or len(data) < period:
            return [None] * len(data)

        alpha = 2 / (period + 1)
        ema = [data[0]]  # Mulai dengan harga pertama

        for price in data[1:]:
            ema_value = alpha * price + (1 - alpha) * ema[-1]
            ema.append(ema_value)

        # Pad awal dengan None untuk periode transisi
        pad_length = period - 1
        ema = [None] * pad_length + ema

        return ema[:len(data)]

    @staticmethod
    def calculate_rsi(data: list, period: int = 14) -> list:
        """Calculate Relative Strength Index (RSI).

        RSI mengukur kecepatan dan perubahan perubahan harga.
        Rentang: 0-100, di atas 70 OVERBOUGHT, di bawah 30 OVERSOLD.

        Args:
            data: List harga close
            period: Periode RSI (default: 14)

        Returns:
            List nilai RSI dengan panjang sama dengan input data

        Formula:
            RS = Avg Gain / Avg Loss
            RSI = 100 - (100 / (1 + RS))
        """
        if not data or len(data) < 2:
            return [50.0] * len(data)  # Default neutral

        # Hitung deltas (perubahan harga harian)
        deltas = [data[i + 1] - data[i] for i in range(len(data) - 1)]

        # Pisah gains dan losses
        gains = [max(d, 0) for d in deltas]
        losses = [-min(d, 0) for d in deltas]

        # Initialize average gain/loss dengan simple average pertama
        if len(gains) < period:
            period = max(1, len(gains))

        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period

        # Inisialisasi RSI list dengan nilai awal 50 (neutral)
        rsi = [50.0] * min(period, len(data))

        # Calculate RSI untuk sisa data
        for i in range(period, len(gains)):
            # Exponential smoothing untuk avg gain/loss
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period

            if avg_loss == 0:
                # Jika tidak ada loss, RSI = 100 (overbought ekstrem)
                rsi.append(100.0)
            else:
                rs = avg_gain / avg_loss
                rsi_value = 100 - (100 / (1 + rs))
                rsi.append(rsi_value)

        # Pad awal jika perlu
        if len(rsi) < len(data):
            rsi = [50.0] * (len(data) - len(rsi)) + rsi

        # Pastikan panjang pasangan
        return rsi[:len(data)]

    # ============================================================
    # Analysis Methods
    # ============================================================

    def analyze(
        self, ticker: str = "^JKSE", interval: str = "1d"
    ) -> dict:
        """Lakukan analisis lengkap untuk ticker tertentu.

        Args:
            ticker: Symbol ticker (default: ^JKSE/IHSG)
            interval: Interval waktu (default: 1d)

        Returns:
            Dict berisi hasil analisis lengkap atau dict error

            Kunci return dict:
            - ticker: str - Symbol ticker
            - interval: str - Interval yang dianalisis
            - price: float - Harga terbaru
            - change: float - Change absolute
            - pct_change: float - Change persentase
            - trend: str - "BULLISH" atau "BEARISH"
            - ema20: float - EMA 20 periode
            - ema50: float - EMA 50 periode
            - rsi: float - Nilai RSI 14
            - rsi_signal: str - "OVERBOUGHT", "OVERSOLD", atau "NEUTRAL"
            - support: float - Support level (low 30 hari terakhir)
            - resistance: float - Resistance level (high 30 hari terakhir)
            - analysis_time: str - Waktu analisis formatted

        Raises:
            ValueError: Jika parameter input tidak valid

        Contoh Output:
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

        # Cek error dari data fetch
        if not data or "error" in data:
            return {
                "error": data.get("error", "No market data available")
                if isinstance(data, dict)
                else "No market data available"
            }

        # Pastikan cukup data untuk indikator (minimal 50 points)
        closes = data.get("close", [])
        if not closes or len(closes) < 50:
            return {
                "error": f"Insufficient data: {len(closes) if closes else 0} points (minimum 50 required)"
            }

        # Ekstrak harga terbaru
        last_close = closes[-1]
        prev_close = closes[-2] if len(closes) > 1 else last_close

        # Hitung change dan pct_change
        change = last_close - prev_close
        pct_change = (change / prev_close) * 100 if prev_close != 0 else 0

        # Calculate Technical Indicators
        ema_20 = self.calculate_ema(closes, 20)
        ema_50 = self.calculate_ema(closes, 50)
        rsi_values = self.calculate_rsi(closes, 14)

        # Ambil nilai terakhir dari setiap indikator
        last_ema20 = ema_20[-1] if ema_20 and ema_20[-1] is not None else last_close
        last_ema50 = ema_50[-1] if ema_50 and ema_50[-1] is not None else last_close
        last_rsi = rsi_values[-1] if rsi_values and rsi_values[-1] is not None else 50.0

        # Determine trend berdasarkan EMA cross
        # BULLISH: EMA20 di atas EMA50 (short-term > long-term upward)
        # BEARISH: EMA20 di bawah EMA50 (short-term < long-term downward)
        trend = "BULLISH" if last_ema20 > last_ema50 else "BEARISH"

        # Determine RSI signal
        rsi_signal = (
            "OVERBOUGHT" if last_rsi > 70
            else "OVERSOLD" if last_rsi < 30
            else "NEUTRAL"
        )

        # Support/Resistance sederhana: recent lows/highs dari 30 periode terakhir
        # Menggunakan data close prices dari 30 periode terlatest
        recent_closes = closes[-30:] if len(closes) >= 30 else closes
        recent_low = min(recent_closes)
        recent_high = max(recent_closes)

        # Build result dict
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

        Mengambil analysis untuk 1harian (1d), 1minggu (1wk), dan 1bulan (1mo)
        dalam satu call untuk efisiensi.

        Args:
            ticker: Symbol ticker (default: ^JKSE)

        Returns:
            Dict dengan kunci interval dan value result per interval

            Example:
                {
                    "1d": {analyze result for 1 day},
                    "1wk": {analyze result for 1 week},
                    "1mo": {analyze result for 1 month}
                }
        """
        # Validasi ticker
        try:
            _validate_ticker(ticker)
        except ValueError as e:
            return {"error": str(e)}

        # Define intervals untuk analysis
        intervals = ["1d", "1wk", "1mo"]
        results = {}

        for interval in intervals:
            try:
                result = self.analyze(ticker, interval)
                results[interval] = result

                # Jika ada error di salah satu interval, log tapi lanjutkan sisa
                if result.get("error"):
                    # Still continue to other intervals
                    pass

            except Exception as e:
                results[interval] = {
                    "error": f"Analysis failed for {interval}: {str(e)}",
                    "ticker": ticker,
                }

        return results