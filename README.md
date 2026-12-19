# IHSG Analysis MCP

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Yahoo Finance](https://img.shields.io/badge/Data-Yahoo%20Finance-orange.svg)](https://finance.yahoo.com/)
[![Telegram](https://img.shields.io/badge/Notifier-Telegram-blue.svg)](https://telegram.org)
[![GitHub repo](https://img.shields.io/badge/GitHub-Mauun789%2Fihsg--prototype-green.svg)](https://github.com/Mauun789/ihsg-prototype)
[![Vercel Deploy](https://img.shields.io/badge/Vercel-Deploy-000.svg)](https://vercel.com)

## 📊 Analisis Teknikal IHSG (Indonesia Composite Index)

MCP server untuk menganalisis indeks saham Indonesia (IHSG) menggunakan data Yahoo Finance dengan indikator teknis lengkap.

### Fitur

| Fitur | Deskripsi |
|-------|-----------|
| **Multi-timeframe** | Analisis 1harian (1d), 1minggu (1wk), 1bulan (1mo) |
| **Indikator Teknis** | EMA 20 & EMA 50, RSI 14, Support/Resistance |
| **Output JSON** | Format terstruktur untuk integrasi MCP |
| **Telegram Notification** | Kirim hasil analisis ke grup/channel |
| **Market Overview** | Quick overview snapshot |
| **Cache TTL** | Proteksi rate limit Yahoo Finance |

### Command Line

```bash
# Analisis satuan waktu
mhsg-analyst analyze ^JKSE 1d

# Multi-timeframe analysis
mhsg-analyst multi ^JKSE

# Quick overview
mhsg-analyst overview
```

### Output Contoh

```json
{
  "ticker": "^JKSE",
  "interval": "1d",
  "price": 5191.5,
  "change": +130.22,
  "pct_change": +2.57,
  "trend": "BULLISH",
  "ema20": 5236.07,
  "ema50": 5394.13,
  "rsi": 45.3,
  "rsi_signal": "NEUTRAL",
  "support": 5061.28,
  "resistance": 5476.18,
  "analysis_time": "2024-01-15 14:30:00"
}
```

### Struktur Proyek

```
ihsg-prototype/
├── .env.example       # Konfigurasi environment (token Telegram)
├── main.py            # Entry point MCP CLI
├── requirements.txt   # Dependensi Python
├── README.md          # Dokumentasi ini
└── src/
    ├── __init__.py    # Package init
    ├── ihsg_analyzer.py  # Core analyzer class
    └── telegram_notify.py  # Telegram notifier
```

### Deploy ke Vercel

1. **Import dari GitHub**: Buka [vercel.com](https://vercel.com) → "Add New Project" → Import GitHub → `Mauun789/ihsg-prototype`
2. **Setting**: Framework Python, Root Directory: `.`, Build Command: `pip install -r requirements.txt`
3. **Environment Variables**: Tambahkan di Dashboard Vercel:
   - `TELEGRAM_BOT_TOKEN` - Token bot Telegram dari @BotFather
   - `TELEGRAM_CHAT_ID` - Chat ID grup/channel Anda
4. **Deploy** → Dapatkan URL live

### Lisensi

Proyek ini dilisensikan under **MIT License**. Bebas digunakan untuk tujuan komersial dan non-komersial dengan mencantumkan copyright asli.

---

Dibuat dengan ❤️ untuk komunitas trading Indonesia.