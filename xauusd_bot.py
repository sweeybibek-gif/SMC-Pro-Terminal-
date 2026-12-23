"""
XAUUSD TECHNICAL-ONLY 24/7 TELEGRAM BOT (Web-Closed Background Alerts)
- Exact Live XAUUSD Spot: https://api.gold-api.com/price/XAU (Free, Keyless)
- Real Live Candles: Public PAXGUSDT 15m/1h/4h anchored to exact XAUUSD Spot (Zero yfinance errors!)
- Remote ON/OFF Switch right from Telegram: send /off to pause, /on to resume, /status for instant report
- Signals Only | Auto Trading: DISABLED
"""

import os
from datetime import datetime, timezone, timedelta
import requests

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_IDS = [
    c.strip()
    for c in [os.getenv("TELEGRAM_CHAT_ID_1", ""), os.getenv("TELEGRAM_CHAT_ID_2", "")]
    if c.strip()
]
MIN_CONFLUENCE = int(os.getenv("MIN_CONFLUENCE", "72"))
RR_RATIO = float(os.getenv("RR_RATIO", "2.0"))
STYLE = os.getenv("TRADING_STYLE", "INTRADAY").upper()  # SCALPING / INTRADAY / SWING
EVENT_NAME = os.getenv("GITHUB_EVENT_NAME", "manual").lower()

IST = timezone(timedelta(hours=5, minutes=30))
ATR_MULT = {"SCALPING": 1.0, "INTRADAY": 1.5, "SWING": 2.1}.get(STYLE, 1.5)


def tg_send(text: str):
    if not BOT_TOKEN or not CHAT_IDS:
        print("[ERROR] Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID_1 in GitHub Secrets!")
        print(text)
        return
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for cid in CHAT_IDS:
        try:
            r = requests.post(url, json={"chat_id": cid, "text": text, "parse_mode": "HTML"}, timeout=15)
            print(f"[TG {cid}] status={r.status_code}")
        except Exception as e:
            print(f"[TG ERR] {e}")


def check_telegram_remote_switch() -> tuple[bool, bool]:
    """Check recent Telegram messages for /off, /on, or /status commands."""
    enabled = os.getenv("TELEGRAM_ENABLED", "true").lower() == "true"
    status_requested = False
    if not BOT_TOKEN:
        return enabled, status_requested
    try:
        r = requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates", params={"limit": 20}, timeout=10)
        if not r.ok:
            return enabled, status_requested
        updates = r.json().get("result", [])
        for upd in updates:
            msg = upd.get("message") or {}
            txt = (msg.get("text") or "").strip().lower()
            cid = str((msg.get("chat") or {}).get("id", ""))
            if CHAT_IDS and cid not in CHAT_IDS:
                continue
            if txt in ("/off", "off", "stop"):
                enabled = False
            elif txt in ("/on", "on", "start"):
                enabled = True
            elif txt in ("/status", "status", "/xauusd"):
                status_requested = True
    except Exception as e:
        print(f"[WARN] getUpdates check skipped: {e}")
    return enabled, status_requested


def get_live_xauusd_spot() -> float:
    r = requests.get("https://api.gold-api.com/price/XAU", timeout=12)
    r.raise_for_status()
    price = float(r.json()["price"])
    return round(price, 2)


def fetch_gold_candles(interval: str, limit: int, spot_price: float) -> list[dict]:
    """Fetch keyless live Gold-pegged OHLC candles and anchor close to exact XAUUSD Spot."""
    urls = [
        ("https://data-api.binance.vision/api/v3/klines", {"symbol": "PAXGUSDT", "interval": interval, "limit": limit}),
        ("https://api.binance.com/api/v3/klines", {"symbol": "PAXGUSDT", "interval": interval, "limit": limit}),
    ]
    raw = None
    for url, params in urls:
        try:
            r = requests.get(url, params=params, timeout=12)
            if r.ok and isinstance(r.json(), list) and len(r.json()) >= 30:
                raw = r.json()
                break
        except Exception:
            continue
    if not raw:
        raise RuntimeError("Could not fetch live Gold candles")

    candles = [{"o": float(k[1]), "h": float(k[2]), "l": float(k[3]), "c": float(k[4])} for k in raw]
    basis = spot_price - candles[-1]["c"]
    for c in candles:
        c["o"] = round(c["o"] + basis, 2)
        c["h"] = round(c["h"] + basis, 2)
        c["l"] = round(c["l"] + basis, 2)
        c["c"] = round(c["c"] + basis, 2)
    return candles


def ema(vals: list[float], period: int) -> list[float]:
    k = 2 / (period + 1)
    out = [vals[0]]
    for v in vals[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def rsi(closes: list[float], period: int = 14) -> float:
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    ag = sum(gains[:period]) / period
    al = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        ag = (ag * (period - 1) + gains[i]) / period
        al = (al * (period - 1) + losses[i]) / period
    return 100.0 if al == 0 else round(100.0 - 100.0 / (1.0 + ag / al), 1)


def atr(candles: list[dict], period: int = 14) -> float:
    trs = []
    for i in range(1, len(candles)):
        c, p = candles[i], candles[i - 1]
        trs.append(max(c["h"] - c["l"], abs(c["h"] - p["c"]), abs(c["l"] - p["c"])))
    return max(sum(trs[-period:]) / period, 2.0)


def analyze(candles: list[dict]) -> dict:
    closes = [c["c"] for c in candles]
    last = candles[-1]
    e10, e20, e50 = ema(closes, 10)[-1], ema(closes, 20)[-1], ema(closes, 50)[-1]
    ema_bias = "BULLISH" if (e10 > e20 > e50 and last["c"] > e50) else "BEARISH" if (e10 < e20 < e50 and last["c"] < e50) else "NEUTRAL"

    rsi_v = rsi(closes, 14)
    rsi_bias = "BULLISH" if (55 <= rsi_v <= 72 or rsi_v < 28) else "BEARISH" if (28 <= rsi_v <= 45 or rsi_v > 72) else "NEUTRAL"
    atr_v = atr(candles, 14)

    # Swings (HH/HL/LH/LL) & BOS/CHoCH
    highs, lows = [], []
    for i in range(3, len(candles) - 3):
        if all(candles[i]["h"] > candles[i - j]["h"] and candles[i]["h"] >= candles[i + j]["h"] for j in range(1, 4)):
            highs.append(candles[i]["h"])
        if all(candles[i]["l"] < candles[i - j]["l"] and candles[i]["l"] <= candles[i + j]["l"] for j in range(1, 4)):
            lows.append(candles[i]["l"])

    h_tag = "HH" if (len(highs) >= 2 and highs[-1] > highs[-2]) else "LH"
    l_tag = "HL" if (len(lows) >= 2 and lows[-1] > lows[-2]) else "LL"
    struct_bias = "BULLISH" if (h_tag == "HH" and l_tag == "HL") else "BEARISH" if (h_tag == "LH" and l_tag == "LL") else ("BULLISH" if last["c"] > e50 else "BEARISH")

    bos_type, bos_bias = "BOS", struct_bias
    if highs and last["c"] > highs[-1]:
        bos_type = "CHoCH" if (len(highs) >= 2 and highs[-1] < highs[-2]) else "BOS"
        bos_bias = "BULLISH"
    elif lows and last["c"] < lows[-1]:
        bos_type = "CHoCH" if (len(lows) >= 2 and lows[-1] > lows[-2]) else "BOS"
        bos_bias = "BEARISH"

    # FVG
    fvg_bias = "NEUTRAL"
    for i in range(len(candles) - 1, max(2, len(candles) - 25), -1):
        if candles[i - 2]["h"] < candles[i]["l"]:
            fvg_bias = "BULLISH"
            break
        if candles[i - 2]["l"] > candles[i]["h"]:
            fvg_bias = "BEARISH"
            break

    # Liquidity Sweep
    box = candles[-25:-5]
    eq_h, eq_l = max(c["h"] for c in box), min(c["l"] for c in box)
    liq_bias, liq_lbl = "NEUTRAL", "Inside Range"
    for c in reversed(candles[-6:]):
        if c["l"] < eq_l and c["c"] > eq_l:
            liq_bias, liq_lbl = "BULLISH", "SSL Sweep"
            break
        if c["h"] > eq_h and c["c"] < eq_h:
            liq_bias, liq_lbl = "BEARISH", "BSL Sweep"
            break

    sup = min(c["l"] for c in candles[-30:])
    res = max(c["h"] for c in candles[-30:])
    near_dem = abs(last["c"] - sup) < abs(res - last["c"])

    bull, bear = 0, 0
    for b, w in [(struct_bias, 18), (bos_bias, 18), (ema_bias, 16), (fvg_bias, 12), (liq_bias, 12), (rsi_bias, 12), ("BULLISH" if near_dem else "BEARISH", 12)]:
        if b == "BULLISH":
            bull += w
        elif b == "BEARISH":
            bear += w

    action = "BUY" if (bull >= 60 and bull > bear + 10) else "SELL" if (bear >= 60 and bear > bull + 10) else "WAIT"
    conf = min(96, max(bull, bear))
    sl_d = atr_v * ATR_MULT
    tp_d = sl_d * RR_RATIO
    sl = round(last["c"] + sl_d if action == "SELL" else last["c"] - sl_d, 2)
    tp = round(last["c"] - tp_d if action == "SELL" else last["c"] + tp_d, 2)

    return {
        "ltp": last["c"], "action": action, "conf": int(conf),
        "entry": last["c"], "sl": sl, "tp": tp, "sl_d": round(sl_d, 2),
        "rsi": rsi_v, "atr": round(atr_v, 2), "ema": ema_bias,
        "struct": f"{h_tag}/{l_tag}", "bos": f"{bos_type} ({bos_bias})",
        "fvg": fvg_bias, "liq": liq_lbl, "sup": sup, "res": res,
    }


def main():
    enabled, status_req = check_telegram_remote_switch()
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    if not enabled and EVENT_NAME != "workflow_dispatch":
        print("[PAUSED] Telegram alerts are OFF via /off command.")
        return

    spot = get_live_xauusd_spot()
    tf_map = {"SCALPING": "5m", "INTRADAY": "15m", "SWING": "4h"}
    primary_tf = tf_map.get(STYLE, "15m")

    c_primary = fetch_gold_candles(primary_tf, 90, spot)
    c_h1 = fetch_gold_candles("1h", 90, spot)
    c_h4 = fetch_gold_candles("4h", 90, spot)

    sig = analyze(c_primary)
    s_h1 = analyze(c_h1)
    s_h4 = analyze(c_h4)

    # MTF alignment boost
    if s_h1["action"] == sig["action"] and s_h4["action"] == sig["action"] and sig["action"] != "WAIT":
        sig["conf"] = min(96, sig["conf"] + 6)

    print(f"XAUUSD Spot=${spot} | {primary_tf} {sig['action']} ({sig['conf']}%) | H1={s_h1['action']} | H4={s_h4['action']}")

    should_send = (sig["action"] in ("BUY", "SELL") and sig["conf"] >= MIN_CONFLUENCE) or EVENT_NAME == "workflow_dispatch" or status_req
    if should_send:
        icon = "🟢 <b>BUY XAUUSD</b>" if sig["action"] == "BUY" else "🔴 <b>SELL XAUUSD</b>" if sig["action"] == "SELL" else "🟡 <b>XAUUSD WAIT</b>"
        msg = (
            f"{icon} | <b>${spot:,.2f}</b> ({primary_tf.upper()})\n"
            f"🕒 {now_ist} | Style: {STYLE} | R:R 1:{RR_RATIO:g}\n"
            f"📊 <b>Confluence: {sig['conf']}%</b> (Filter >= {MIN_CONFLUENCE}%)\n"
            f"──────────────────\n"
            f"🎯 <b>Exact Entry:</b> ${sig['entry']:,.2f}\n"
            f"🛑 <b>Stop Loss (ATR):</b> ${sig['sl']:,.2f} (${sig['sl_d']})\n"
            f"✅ <b>Target (1:{RR_RATIO:g}):</b> ${sig['tp']:,.2f}\n"
            f"──────────────────\n"
            f"Structure: {sig['struct']} | {sig['bos']}\n"
            f"EMA: {sig['ema']} | RSI: {sig['rsi']} | FVG: {sig['fvg']} | Liq: {sig['liq']}\n"
            f"MTF: H1 {s_h1['action']} | H4 {s_h4['action']}\n"
            f"<i>Technical Only • Signals Only • Auto Trade OFF</i>\n"
            f"<i>Tip: Alerts band karne ke liye /off aur chalu karne ke liye /on bhejein</i>"
        )
        tg_send(msg)


if __name__ == "__main__":
    main()
