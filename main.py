import os
import json
import sqlite3
import asyncio
import argparse
import requests
from dataclasses import asdict
from scrapers.ikman import scrape_ikman_deep
from scrapers.riyasewana import scrape_riyasewana_deep
from scrapers.facebook import scrape_facebook_deep

DB_PATH = "carsniper.db"
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT,
            external_id TEXT,
            fingerprint TEXT UNIQUE,
            title TEXT,
            price_lkr INTEGER,
            market_est_lkr INTEGER,
            snipe_score REAL,
            year INTEGER,
            mileage_km INTEGER,
            location TEXT,
            seller_name TEXT,
            seller_phone TEXT,
            is_dealer INTEGER,
            url TEXT,
            image_url TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn

def send_telegram_alert(deal):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    msg = (
        f"🎯 *HOT SNIPE DETECTED ({deal.snipe_score}% Below Market)*\n\n"
        f"🚗 *{deal.title}*\n"
        f"💰 Price: *Rs. {deal.price_lkr:,}*\n"
        f"📊 Est. Market: Rs. {deal.market_est_lkr:,}\n"
        f"📍 Location: {deal.location} ({deal.source})\n"
        f"🛣 Mileage: {deal.mileage_km or 'N/A'} km\n"
        f"🔗 [Open Listing]({deal.url})"
    )
    requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
        json={"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "Markdown"}
    )

async def run_deep_scan(pages: int = 8, query: str = "", include_fb: bool = False):
    conn = init_db()
    print(f"Starting Deep Scan across Sri Lankan marketplaces (Depth: {pages} pages)...")

    ikman_deals = scrape_ikman_deep(conn, max_pages=pages, query=query)
    riya_deals = scrape_riyasewana_deep(conn, max_pages=pages, query=query)
    fb_deals = await scrape_facebook_deep(conn, query=query) if include_fb else []

    all_deals = ikman_deals + riya_deals + fb_deals
    new_count = 0

    for deal in all_deals:
        if deal.price_lkr == 0:
            continue
        try:
            conn.execute("""
                INSERT INTO listings (
                    source, external_id, fingerprint, title, price_lkr, market_est_lkr,
                    snipe_score, year, mileage_km, location, seller_name, seller_phone,
                    is_dealer, url, image_url
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                deal.source, deal.external_id, deal.fingerprint, deal.title, deal.price_lkr,
                deal.market_est_lkr, deal.snipe_score, deal.year, deal.mileage_km,
                deal.location, deal.seller_name, deal.seller_phone, int(deal.is_dealer),
                deal.url, deal.image_url
            ))
            conn.commit()
            new_count += 1
            if deal.snipe_score >= 10.0 and not deal.is_dealer:
                send_telegram_alert(deal)
        except sqlite3.IntegrityError:
            # Already stored or cross-posted duplicate
            pass

    # Export top 200 deals to JSON for the web UI
    cur = conn.cursor()
    cur.execute("""
        SELECT source, external_id, title, price_lkr, market_est_lkr, snipe_score,
               year, mileage_km, location, seller_name, is_dealer, url, image_url, created_at
        FROM listings
        ORDER BY snipe_score DESC, created_at DESC
        LIMIT 250
    """)
    cols = [c[0] for c in cur.description]
    exported = [dict(zip(cols, row)) for row in cur.fetchall()]
    os.makedirs("web", exist_ok=True)
    with open("web/deals.json", "w", encoding="utf-8") as f:
        json.dump(exported, f, indent=2)

    print(f"Deep Scan Complete: Scanned {len(all_deals)} total ads | Saved {new_count} unique new deals.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=int, default=8, help="Pages deep per platform")
    parser.add_argument("--query", type=str, default="", help="Optional vehicle keyword")
    parser.add_argument("--fb", action="store_true", help="Enable Facebook Marketplace Playwright scan")
    args = parser.parse_args()
    asyncio.run(run_deep_scan(pages=args.pages, query=args.query, include_fb=args.fb))