"""
SMC PRO TERMINAL — 24/7 Free Lifetime Background Signal Scanner
Markets: Indian Stocks (NSE: Technical + Fundamental) & Forex (XAUUSD: Technical Only)
Execution: Signals Only | Auto Trading: DISABLED
Schedule: 9:00 AM IST Pre-Market + Running Market via GitHub Actions (100% Free)
"""

import os
import sys
import math
from datetime import datetime, timezone, timedelta
import requests
import numpy as np
import pandas as pd
import yfinance as yf

# ==============================================================================
# 1. CONFIGURATION (Customize via GitHub Secrets / Env Vars)
# ==============================================================================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_IDS = [
    cid.strip()
    for cid in [os.getenv("TELEGRAM_CHAT_ID_1", ""), os.getenv("TELEGRAM_CHAT_ID_2", "")]
    if cid.strip()
]

# Master ON/OFF & Strategy Settings
TELEGRAM_ENABLED = os.getenv("TELEGRAM_ENABLED", "true").lower() == "true"
MIN_CONFLUENCE = int(os.getenv("MIN_CONFLUENCE", "72"))   # 70-75% quality filter
RR_RATIO = float(os.getenv("RR_RATIO", "2.0"))            # 1:2 or 1:3
TRADING_STYLE = os.getenv("TRADING_STYLE", "INTRADAY").upper()  # SCALPING / INTRADAY / SWING
SCAN_MODE = os.getenv("SCAN_MODE", "ALL").upper()         # PREMARKET_9AM / INDIA / XAUUSD / ALL

IST = timezone(timedelta(hours=5, minutes=30))

INDIA_SYMBOLS = [
    ("HDFCBANK.NS", "HDFCBANK"),
    ("ICICIBANK.NS", "ICICIBANK"),
    ("RELIANCE.NS", "RELIANCE"),
    ("TCS.NS", "TCS"),
    ("SBIN.NS", "SBIN"),
    ("AXISBANK.NS", "AXISBANK"),
    ("INFY.NS", "INFY"),
    ("^NSEI", "NIFTY 50"),
    ("^NSEBANK", "BANK NIFTY"),
]

FOREX_SYMBOLS = [
    ("GC=F", "XAUUSD (Gold)"),  # Free COMEX Gold Futures proxy on Yahoo Finance
]

STYLE_ATR_MULT = {"SCALPING": 1.0, "INTRADAY": 1.5, "SWING": 2.1}


# ==============================================================================
# 2. TECHNICAL INDICATORS & SMC MODULES (All 13 Modules)
# ==============================================================================
def calc_ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def calc_rsi(closes: pd.Series, period: int = 14) -> float:
    if len(closes) < period + 2:
        return 50.0
    delta = closes.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    last_loss = float(loss.iloc[-1])
    if last_loss == 0:
        return 100.0
    rs = float(gain.iloc[-1]) / last_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 1)


def calc_atr(df: pd.DataFrame, period: int = 14) -> float:
    if len(df) < 3:
        return float(df["Close"].iloc[-1]) * 0.005
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [
            df["High"] - df["Low"],
            (df["High"] - prev_close).abs(),
            (df["Low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr = float(tr.tail(period).mean())
    return max(atr, float(df["Close"].iloc[-1]) * 0.0008)


def detect_swings(df: pd.DataFrame, lookback: int = 3):
    highs, lows = [], []
    h_vals = df["High"].values
    l_vals = df["Low"].values
    for i in range(lookback, len(df) - lookback):
        if all(h_vals[i] > h_vals[i - j] and h_vals[i] >= h_vals[i + j] for j in range(1, lookback + 1)):
            highs.append((i, float(h_vals[i])))
        if all(l_vals[i] < l_vals[i - j] and l_vals[i] <= l_vals[i + j] for j in range(1, lookback + 1)):
            lows.append((i, float(l_vals[i])))
    return highs, lows


def get_indian_fundamentals(ticker_str: str) -> dict:
    """Fetch live fundamental snapshot for Indian stocks via yfinance."""
    if ticker_str.startswith("^"):
        return {"score": 75, "grade": "Benchmark Index", "summary": "Index Benchmark"}
    try:
        info = yf.Ticker(ticker_str).info or {}
        pe = info.get("trailingPE")
        roe = info.get("returnOnEquity")
        rev_growth = info.get("revenueGrowth")
        mkt_cap = info.get("marketCap")

        score = 65
        if pe and 8 <= pe <= 28:
            score += 10
        elif pe and pe > 50:
            score -= 8
        if roe and roe >= 0.14:
            score += 10
        if rev_growth and rev_growth >= 0.08:
            score += 8

        score = max(40, min(95, score))
        grade = "Strong" if score >= 78 else "Moderate" if score >= 65 else "Caution"
        pe_txt = f"{pe:.1f}x" if pe else "N/A"
        roe_txt = f"{roe * 100:.1f}%" if roe else "N/A"
        cap_cr = f"₹{mkt_cap / 1e7:,.0f} Cr" if mkt_cap else "N/A"
        return {
            "score": score,
            "grade": grade,
            "summary": f"Grade: {grade} ({score}/100) | P/E: {pe_txt} | ROE: {roe_txt} | MktCap: {cap_cr}",
        }
    except Exception:
        return {"score": 70, "grade": "Moderate", "summary": "Fundamental data temporarily unavailable"}


def analyze_dataframe(df: pd.DataFrame, is_india: bool, funda: dict | None):
    if df is None or len(df) < 35:
        return None
    df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    if len(df) < 35:
        return None

    closes = df["Close"]
    last_close = float(closes.iloc[-1])

    # Module 9: EMA 10, 20, 50, 200
    ema10 = float(calc_ema(closes, 10).iloc[-1])
    ema20 = float(calc_ema(closes, 20).iloc[-1])
    ema50 = float(calc_ema(closes, 50).iloc[-1])
    ema200 = float(calc_ema(closes, min(200, len(df))).iloc[-1])
    if ema10 > ema20 > ema50 and last_close > ema50:
        ema_bias = "BULLISH"
    elif ema10 < ema20 < ema50 and last_close < ema50:
        ema_bias = "BEARISH"
    else:
        ema_bias = "NEUTRAL"

    # Module 10 & 11: RSI(14) & ATR(14)
    rsi = calc_rsi(closes, 14)
    rsi_bias = "BULLISH" if (55 <= rsi <= 72 or rsi < 28) else "BEARISH" if (28 <= rsi <= 45 or rsi > 72) else "NEUTRAL"
    atr = calc_atr(df, 14)

    # Module 1 & 3: Market Structure (HH/HL/LH/LL) + BOS/CHoCH
    highs, lows = detect_swings(df, 3)
    high_tag = "HH" if (len(highs) >= 2 and highs[-1][1] > highs[-2][1]) else "LH"
    low_tag = "HL" if (len(lows) >= 2 and lows[-1][1] > lows[-2][1]) else "LL"
    struct_bias = "BULLISH" if (high_tag == "HH" and low_tag == "HL") else "BEARISH" if (high_tag == "LH" and low_tag == "LL") else ("BULLISH" if last_close > ema50 else "BEARISH")

    bos_type, bos_bias = "BOS", struct_bias
    if len(highs) >= 2 and last_close > highs[-1][1]:
        bos_type = "CHoCH" if highs[-1][1] < highs[-2][1] else "BOS"
        bos_bias = "BULLISH"
    elif len(lows) >= 2 and last_close < lows[-1][1]:
        bos_type = "CHoCH" if lows[-1][1] > lows[-2][1] else "BOS"
        bos_bias = "BEARISH"

    # Module 5: Fair Value Gap (FVG)
    fvg_bias = "NEUTRAL"
    h_arr, l_arr = df["High"].values, df["Low"].values
    for i in range(len(df) - 1, max(2, len(df) - 25), -1):
        if h_arr[i - 2] < l_arr[i]:
            fvg_bias = "BULLISH"
            break
        if l_arr[i - 2] > h_arr[i]:
            fvg_bias = "BEARISH"
            break

    # Module 6: Liquidity Sweep
    recent_box = df.iloc[-25:-5]
    eq_high = float(recent_box["High"].max())
    eq_low = float(recent_box["Low"].min())
    liq_bias, liq_label = "NEUTRAL", "Inside Range"
    for i in range(len(df) - 1, max(0, len(df) - 6), -1):
        if float(df["Low"].iloc[i]) < eq_low and float(df["Close"].iloc[i]) > eq_low:
            liq_bias, liq_label = "BULLISH", "SSL Sweep"
            break
        if float(df["High"].iloc[i]) > eq_high and float(df["Close"].iloc[i]) < eq_high:
            liq_bias, liq_label = "BEARISH", "BSL Sweep"
            break

    # Module 7 & 8: Support / Resistance & Demand / Supply proximity
    support = float(df["Low"].tail(30).min())
    resistance = float(df["High"].tail(30).max())
    near_demand = abs(last_close - support) < abs(resistance - last_close)

    # Module 2: SMC Composite & Module 13: Confluence Entry Engine
    bull_score, bear_score = 0, 0
    for bias, weight in [
        (struct_bias, 18),
        (bos_bias, 18),
        (ema_bias, 16),
        (fvg_bias, 12),
        (liq_bias, 12),
        (rsi_bias, 12),
        ("BULLISH" if near_demand else "BEARISH", 12),
    ]:
        if bias == "BULLISH":
            bull_score += weight
        elif bias == "BEARISH":
            bear_score += weight

    if is_india and funda:
        if funda["score"] >= 78:
            bull_score += 5
        elif funda["score"] < 60:
            bear_score += 4

    action = "WAIT"
    if bull_score >= 60 and bull_score > bear_score + 10:
        action = "BUY"
    elif bear_score >= 60 and bear_score > bull_score + 10:
        action = "SELL"

    confidence = min(96, max(bull_score, bear_score))
    sl_dist = atr * STYLE_ATR_MULT.get(TRADING_STYLE, 1.5)
    tp_dist = sl_dist * RR_RATIO
    sl = last_close + sl_dist if action == "SELL" else last_close - sl_dist
    tp = last_close - tp_dist if action == "SELL" else last_close + tp_dist

    return {
        "ltp": last_close,
        "action": action,
        "confidence": int(confidence),
        "entry": last_close,
        "sl": sl,
        "tp": tp,
        "rsi": rsi,
        "atr": atr,
        "ema_bias": ema_bias,
        "structure": f"{high_tag}/{low_tag}",
        "bos": f"{bos_type} ({bos_bias})",
        "fvg": fvg_bias,
        "liq": liq_label,
        "support": support,
        "resistance": resistance,
    }


def fetch_mtf_signal(yf_ticker: str, display_name: str, is_india: bool):
    """Fetch Multi-Timeframe (D1, H1, M15) data from Yahoo Finance and compute aligned setup."""
    interval = "1d" if TRADING_STYLE == "SWING" else "5m" if TRADING_STYLE == "SCALPING" else "15m"
    period = "1y" if interval == "1d" else "5d" if interval == "5m" else "1mo"

    try:
        df_primary = yf.download(yf_ticker, period=period, interval=interval, progress=False, auto_adjust=False)
        df_daily = yf.download(yf_ticker, period="6mo", interval="1d", progress=False, auto_adjust=False)
        if isinstance(df_primary.columns, pd.MultiIndex):
            df_primary.columns = df_primary.columns.get_level_values(0)
        if isinstance(df_daily.columns, pd.MultiIndex):
            df_daily.columns = df_daily.columns.get_level_values(0)
    except Exception as exc:
        print(f"[WARN] Download failed for {display_name}: {exc}")
        return None

    funda = get_indian_fundamentals(yf_ticker) if is_india else None
    sig_primary = analyze_dataframe(df_primary, is_india, funda)
    sig_daily = analyze_dataframe(df_daily, is_india, funda)
    if not sig_primary:
        return None

    # MTF Alignment boost when D1 agrees with primary timeframe
    if sig_daily and sig_daily["action"] == sig_primary["action"] and sig_primary["action"] != "WAIT":
        sig_primary["confidence"] = min(96, sig_primary["confidence"] + 6)
    elif sig_daily and sig_daily["action"] != "WAIT" and sig_daily["action"] != sig_primary["action"]:
        sig_primary["confidence"] = max(45, sig_primary["confidence"] - 8)

    sig_primary["symbol"] = display_name
    sig_primary["tf"] = interval.upper()
    sig_primary["currency"] = "₹" if is_india else "$"
    sig_primary["window"] = "Indian Stocks (Tech + Funda)" if is_india else "Forex — XAUUSD (Technical)"
    sig_primary["funda"] = funda
    return sig_primary


# ==============================================================================
# 3. TELEGRAM NOTIFICATION SENDER (100% Free Lifetime)
# ==============================================================================
def send_telegram(text: str):
    if not TELEGRAM_ENABLED:
        print("[INFO] TELEGRAM_ENABLED is false — skipping push.")
        return
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_IDS:
        print("[PREVIEW MODE — Set TELEGRAM_BOT_TOKEN & TELEGRAM_CHAT_ID_1 in GitHub Secrets]")
        print(text)
        print("-" * 55)
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    for chat_id in TELEGRAM_CHAT_IDS:
        try:
            resp = requests.post(
                url,
                json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
                timeout=15,
            )
            if resp.ok:
                print(f"[OK] Sent alert to Telegram chat {chat_id}")
            else:
                print(f"[ERR] Telegram failed ({resp.status_code}): {resp.text}")
        except Exception as exc:
            print(f"[ERR] Telegram request error: {exc}")


def format_alert_message(sig: dict, is_premarket: bool) -> str:
    cur = sig["currency"]
    icon = "🟢 <b>BUY SIGNAL</b>" if sig["action"] == "BUY" else "🔴 <b>SELL SIGNAL</b>"
    tag = "🕘 9:00 AM IST Pre-Market Scan" if is_premarket else "⚡ Live Market Signal"
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    funda_line = f"\n🏛 <b>Fundamental:</b> {sig['funda']['summary']}" if sig["funda"] else ""

    return (
        f"{icon} | <b>{sig['symbol']}</b> ({sig['tf']})\n"
        f"{tag} | {now_ist}\n"
        f"Window: {sig['window']}\n"
        f"Style: {TRADING_STYLE} | R:R 1:{RR_RATIO:g} | <b>Confluence: {sig['confidence']}%</b>"
        f"{funda_line}\n"
        f"──────────────────\n"
        f"🎯 <b>Exact Entry:</b> {cur}{sig['entry']:,.2f}\n"
        f"🛑 <b>Stop Loss (ATR):</b> {cur}{sig['sl']:,.2f}\n"
        f"✅ <b>Target (1:{RR_RATIO:g}):</b> {cur}{sig['tp']:,.2f}\n"
        f"──────────────────\n"
        f"Structure: {sig['structure']} | {sig['bos']}\n"
        f"EMA: {sig['ema_bias']} | RSI(14): {sig['rsi']} | FVG: {sig['fvg']} | Liq: {sig['liq']}\n"
        f"⚠️ <i>Signals Only — Auto Trading DISABLED</i>"
    )


def main():
    now_ist = datetime.now(IST)
    is_premarket = SCAN_MODE == "PREMARKET_9AM" or (now_ist.hour == 9 and now_ist.minute < 15)
    print(f"=== SMC PRO SCANNER | {now_ist.strftime('%Y-%m-%d %H:%M IST')} | Mode={SCAN_MODE} | Filter>={MIN_CONFLUENCE}% ===")

    targets = []
    if SCAN_MODE in ("ALL", "INDIA", "PREMARKET_9AM"):
        targets.extend([(t, n, True) for t, n in INDIA_SYMBOLS])
    if SCAN_MODE in ("ALL", "XAUUSD"):
        targets.extend([(t, n, False) for t, n in FOREX_SYMBOLS])

    triggered = 0
    for ticker, name, is_india in targets:
        sig = fetch_mtf_signal(ticker, name, is_india)
        if not sig:
            continue
        print(f"  {name:14s} | LTP={sig['currency']}{sig['ltp']:,.2f} | {sig['action']:4s} | Conf={sig['confidence']}%")
        if sig["action"] in ("BUY", "SELL") and sig["confidence"] >= MIN_CONFLUENCE:
            send_telegram(format_alert_message(sig, is_premarket))
            triggered += 1

    print(f"=== Scan complete. High-confidence (>= {MIN_CONFLUENCE}%) alerts sent: {triggered} ===")


if __name__ == "__main__":
    main()
