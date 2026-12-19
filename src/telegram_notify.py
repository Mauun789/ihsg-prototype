"""Telegram notification for IHSG MCP Server

Modul notifier untuk mengirim hasil analisis IHSG ke Telegram chat/channel.
Menggunakan Bot API Telegram dengan format Markdown yang rapi.

Features:
- Kirim analisis IHSG dengan format yang terstruktur
- Emoji indicator untuk trend dan RSI status
- Fallback ke console jika Telegram tidak dikonfigurasi
- Graceful degradation saat API error
- Support untuk parse_mode MarkdownV2 dan Markdown
"""

import os
import requests
from datetime import datetime


class TelegramNotifier:
    """Notifier untuk mengirim pesan ke Telegram chat.

    Menggunakan Bot Telegram API untuk mengirim notifikasi
    hasil analisis IHSG ke chat/channel yang telah ditetapkan.

    Attributes:
        bot_token: Token bot dari @BotFather
        chat_id: ID chat/channel penerima
        enabled: Apakah notifier sudah terkonfigurasi dengan benar
    """

    def __init__(self):
        """Inisialisasi notifier dengan membaca environment variables."""
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        self.enabled = bool(self.bot_token and self.chat_id)

        if not self.enabled:
            # Catatan: token dan chat_id belum di-set
            # Silakan set di environment atau Vercel Dashboard
            pass

    # ============================================================
    # Basic Message sending
    # ============================================================

    def send(self, message: str, parse_mode: str = "Markdown") -> bool:
        """Kirim pesan teks ke Telegram chat.

        Args:
            message: Pesan teks yang akan dikirim
            parse_mode: Format pesan ("Markdown" atau "MarkdownV2")

        Returns:
            True jika pesan terkirim sukses, False jika gagal atau tidak terkonfigurasi

        Raises:
            requests.exceptions.RequestException: Jika request ke Telegram API gagal

        Contoh:
            >>> notifier = TelegramNotifier()
            >>> notifier.send("Halo ini pesan test")
        """
        # Jika tidak terkonfigurasi, cetak ke console sebagai fallback
        if not self.enabled:
            print(f"[Telegram fallback] {message[:200]}")
            return False

        try:
            # Build API URL
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"

            # Payload untuk Telegram API
            payload = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": parse_mode,
            }

            # Kirim request dengan timeout
            resp = requests.post(url, json=payload, timeout=10)

            # Cek respons
            resp.raise_for_status()

            # Verify OK dari Telegram
            if resp.status_code == 200:
                response_data = resp.json()
                if response_data.get("ok"):
                    return True

            # Jika sampai sini, respons tidak OK
            print(f"[Telegram API error]: {resp.text}")
            return False

        except requests.exceptions.Timeout:
            print("[Telegram error] Request timeout ke Telegram API")
            return False

        except requests.exceptions.ConnectionError:
            print("[Telegram error] Connection error - pastikan internet tersambung")
            return False

        except requests.exceptions.HTTPError as e:
            # Handle HTTP errors (429 rate limit, 401 invalid token, dll)
            error_text = str(e)
            if "429" in error_text:
                print("[Telegram rate limit] Terlalu banyak request, tunggu beberapa menit")
            elif "401" in error_text or "Unauthorized" in error_text:
                print("[Telegram auth error] Token bot invalid atau expired")
            elif "403" in error_text or "Forbidden" in error_text:
                print("[Telegram forbidden] Chat ID tidak boleh diakses bot ini")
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
        """Format dan kirim analisis IHSG ke Telegram.

        Membuat pesan yang terstruktur dengan emoji indicator,
        format angka yang rapi, dan info lengkap untuk trading overview.

        Args:
            analysis: Dict hasil dari IHSGAnalyzer.analyze()

        Returns:
            True jika pesan terkirim, False jika gagal

            Dict expected keys:
            - ticker: str
            - interval: str
            - price: float
            - change: float
            - pct_change: float
            - trend: str ("BULLISH" atau "BEARISH")
            - ema20: float
            - ema50: float
            - rsi: float
            - rsi_signal: str ("OVERBOUGHT", "OVERSOLD", "NEUTRAL")
            - support: float
            - resistance: float
            - analysis_time: str

        Contoh Input:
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
        # Validasi input
        if not isinstance(analysis, dict):
            print("[Telegram error] Invalid analysis dict: must be dict type")
            return False

        # Cek error dalam analysis
        if "error" in analysis:
            # Kirim pesan error ke Telegram
            error_msg = self._format_error_message(analysis)
            return self.send(error_msg)

        # Validasi kunci yang wajib ada
        required_keys = [
            "ticker", "interval", "price", "change", "pct_change",
            "trend", "ema20", "ema50", "rsi", "rsi_signal",
            "support", "resistance", "analysis_time"
        ]

        missing = [k for k in required_keys if k not in analysis]
        if missing:
            error_msg = f"⚠️ *IHSG Analysis Error*\n\nMissing keys: {', '.join(missing)}"
            return self.send(error_msg)

        # Determine emoji berdasarkan trend dan RSI status
        trend_emoji = "🟢" if analysis["trend"] == "BULLISH" else "🔴"

        if analysis["rsi_signal"] == "OVERBOUGHT":
            rsi_emoji = "🔥"
        elif analysis["rsi_signal"] == "OVERSOLD":
            rsi_emoji = "🧊"
        else:
            rsi_emoji = "⚪"

        # Format pesan Markdown yang rapi
        message = self._build_message(
            analysis=analysis,
            trend_emoji=trend_emoji,
            rsi_emoji=rsi_emoji,
        )

        # Kirim ke Telegram
        return self.send(message, parse_mode="Markdown")

    # ============================================================
    # Helper: Message Formatting
    # ============================================================

    def _format_error_message(self, analysis: dict) -> str:
        """Format pesan error dari analisis IHSG.

        Args:
            analysis: Dict yang berisi kunci "error"

        Returns:
            Pesan error yang sudah diformat untuk Telegram
        """
        error_text = analysis.get("error", "Unknown error")

        message = (
            f"⚠️ *IHSG Analysis Error*\n\n"
            f"`{error_text}`\n\n"
            f"_Pastikan:\n"
            f"- Token Telegram terkonfigurasi\n"
            f"- Chat ID valid\n"
            f"- Koneksi internet stabil_"
        )

        return message

    def _build_message(
        self,
        analysis: dict,
        trend_emoji: str,
        rsi_emoji: str,
    ) -> str:
        """Build formatted message string untuk Telegram.

        Membuat pesan lengkap dengan semua indikator teknis
        dalam format Markdown yang rapi dan mudah dibaca.

        Args:
            analysis: Dict hasil analyze
            trend_emoji: Emoji untuk status trend (🟢/BULLISH atau 🔴/BEARISH)
            rsi_emoji: Emoji untuk status RSI (🔥/OVERBOUGHT, 🧊/OVERSOLD, ⚪/NEUTRAL)

        Returns:
            String pesan yang siap dikirim ke Telegram API
        """
        # Format harga dengan pemisah ribuan (Indonesiah format)
        price_formatted = f"Rp {analysis['price']:,.2f}"
        support_formatted = f"Rp {analysis['support']:,.2f}"
        resistance_formatted = f"Rp {analysis['resistance']:,.2f}"

        # RSI status label
        rsi_signal = analysis["rsi_signal"]
        if rsi_signal == "OVERBOUGHT":
            signal_label = "Overbought"
        elif rsi_signal == "OVERSOLD":
            signal_label = "Oversold"
        else:
            signal_label = "Neutral"

        # Build message piece by piece
        lines = []

        # Header
        lines.append("_*IHSG Analysis*_")
        lines.append("")

        # Ticker & Interval
        lines.append(f"*Ticker:* `{analysis['ticker']}`")
        lines.append(f"*Interval:* {analysis['interval']}")
        lines.append("")

        # Harga & Change
        lines.append("_*Market Data*_")
        lines.append(f"*Harga:* {price_formatted}")
        lines.append(f"Change: *{analysis['pct_change']:.2f}%* (+{analysis['change']:.2f})")
        lines.append("")

        # Trend Information
        lines.append(f"*Tren:* {trend_emoji} {analysis['trend']}")
        lines.append("")

        # Technical Indicators
        lines.append("_*Technical Indicators*_")
        lines.append(f"*RSI 14:* {rsi_emoji} {analysis['rsi']:.1f} ({signal_label})")
        lines.append(f"*EMA 20:* {analysis['ema20']:.2f}")
        lines.append(f"*EMA 50:* {analysis['ema50']:.2f}")
        lines.append("")

        # Support & Resistance
        lines.append("_*Support/Resistance*_")
        lines.append(f"Support: {support_formatted}")
        lines.append(f"Resistance: {resistance_formatted}")
        lines.append("")

        # Waktu Analisis
        lines.append(f"*Waktu:* {analysis['analysis_time']}")
        lines.append("")

        # Footer/Disclaimer
        lines.append("_*Data dari Yahoo Finance (delayed)*_")
        lines.append("_*Untuk edukasi, bukan saran trading_")

        # Gabungkan semua line dengan newline
        message = "\n".join(lines)

        return message