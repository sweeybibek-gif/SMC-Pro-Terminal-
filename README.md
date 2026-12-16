# SMC PRO TERMINAL — Free Lifetime Web Link + 24/7 Alerts Setup Guide (Hinglish)

Is package mein aapko **dono cheezein ek saath** milti hain:
1. **`index.html`** — Mobile + Laptop responsive Web Dashboard (Window 1: Indian Stocks Tech + Fundamental, Window 2: Forex XAUUSD Technical, 2-Year Backtesting Lab).
2. **`scanner.py` + `.github/workflows/trading_alerts.yml`** — Free lifetime 24/7 background scanner jo **web band hone par bhi** roz subah **9:00 AM IST** aur **running market** mein **72%+ (70–75%) confluence** wale signals aapke **Telegram** par bhejta hai.

---

## 5 Easy Steps — 100% Free Lifetime Setup

### Step 1: Free Telegram Bot Banayein (2 Minute)
1. Telegram par **`@BotFather`** search karein aur `/newbot` bhejein.
2. Bot ka naam rakhein — aapko ek **Bot Token** milega (jaise `123456:AAH...`).
3. Apne naye bot par jakar **Start** dabayein.
4. Apna **Chat ID** jaanne ke liye Telegram par **`@userinfobot`** ko `/start` bhejein (number note kar lein).

### Step 2: Free GitHub Repository Banayein
1. [github.com](https://github.com) par free account banayein aur **New Repository** create karein (naam rakhein `smc-pro-terminal`, **Public** rakhein taaki GitHub Pages & Actions free rahein).
2. Is zip folder ki saari files (`index.html`, `scanner.py`, `requirements.txt`, `README.md`, aur `.github/workflows/trading_alerts.yml`) repository mein upload kar dein.

### Step 3: Free Lifetime Web Link ON Karein (Mobile + Laptop ke liye)
1. Repository ke **Settings → Pages** mein jayein.
2. Source mein **Deploy from a branch** → **main** → **/ (root)** select karke **Save** dabayein.
3. 1 minute mein aapko aapka permanent free link mil jayega:
   `https://<your-username>.github.io/smc-pro-terminal/`
   Is link ko apne **Mobile** aur **Laptop** dono mein bookmark kar lein!

### Step 4: 9:00 AM IST & Running Market Alerts ke liye Telegram Keys Add Karein
1. Repository ke **Settings → Secrets and variables → Actions → New repository secret** mein jayein.
2. Yeh 2 secrets add karein:
   - `TELEGRAM_BOT_TOKEN` = Step 1 wala Bot Token
   - `TELEGRAM_CHAT_ID_1` = Aapka Telegram Chat ID
   - *(Optional)* `TELEGRAM_CHAT_ID_2` = Doosra Telegram ID (agar 2 phones par alert chahiye)

### Step 5: Test Karein!
1. Repository ke **Actions** tab mein jayein → **SMC Pro 24x7 Free Alerts** par click karein → **Run workflow** dabayein.
2. Kuch hi seconds mein aapke Telegram par live scan chalega aur 72%+ strong setup milte hi notification aa jayega!
3. Iske baad **web band ho ya phone locked**, har weekday **9:00 AM IST** aur running market mein alerts automatically milte rahenge.

> **Disclaimer:** Yeh tool sirf **Technical & Fundamental Signals (Educational/Research)** ke liye hai. **Auto Trading permanently DISABLED** hai. Real paisa lagane se pehle apna risk management aur SEBI-registered advisor ki salah zaroor lein.
