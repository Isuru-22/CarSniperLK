# CarSniper LK 🎯🚗

Automated multi-platform vehicle deal-sourcing, valuation, and flipper dashboard built for the Sri Lankan used car market (**ikman.lk**, **Riyasewana**, **Patpat.lk**, and **Facebook Marketplace**).

## Features
- **Deep Multi-Page Ingestion:** Paginates through newest listings across platforms and normalizes Sri Lankan price formats (`95 Lakhs`, `9.5M`, `Rs. 9,500,000`).
- **Snipe Score Engine:** Compares asking prices against rolling 90-day local market medians and flags deals **10%+ below market**.
- **Dealer & Curbstoner Filter:** Strips out `MEMBER` badges, showroom keywords, and repeat seller phone numbers.
- **Instant Telegram Alerts:** Pushes Hot Snipes directly to Telegram via GitHub Actions cron jobs.
- **Tactical Flipper Dashboard:** Includes live filtering, a Snipe Score calculator, an LKR Flip Profit & ROI calculator, and a WhatsApp Singlish/English message generator.

---

## Setup Guide

### 1. Configure GitHub Actions Permissions
1. Go to **Settings → Actions → General** in your repository.
2. Under **Workflow permissions**, select **Read and write permissions** and click **Save** (this lets the bot commit updated `carsniper.db` and `web/deals.json` files).

### 2. Add Telegram Alert Secrets
1. Message `@BotFather` on Telegram to create a bot and copy the **Bot Token**.
2. Message `@userinfobot` on Telegram to get your **Chat ID**.
3. Go to **Settings → Secrets and variables → Actions** and add:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`

### 3. Host the Live Dashboard on GitHub Pages
1. Go to **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to `Deploy from a branch`.
3. Select branch `main` and folder `/web`, then click **Save**.
4. Your live dashboard will load at `https://isuru-22.github.io/CarSnipeLK/`.

### 4. Run Locally (Optional)
```bash
pip install -r requirements.txt
python main.py --pages 10
