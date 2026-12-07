import asyncio
import os
from playwright.async_api import async_playwright
from .base import (
    VehicleListing, parse_lkr_price, extract_year,
    extract_mileage, estimate_market_value, calculate_snipe_score, detect_dealer
)

SRI_LANKA_HUBS = ["colombo", "kandy", "kurunegala", "gampaha", "galle"]
PRICE_BRACKETS = [(1500000, 6000000), (6000001, 11000000), (11000001, 25000000)]

async def scrape_facebook_deep(db_conn, query: str = "", scroll_passes: int = 6) -> list[VehicleListing]:
    results = []
    seen_ids = set()
    profile_dir = os.path.expanduser("~/.carsniper_fb_profile")

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=True,
            viewport={"width": 1366, "height": 900},
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = await context.new_page()

        for city in SRI_LANKA_HUBS:
            for min_p, max_p in PRICE_BRACKETS:
                search_url = (
                    f"https://www.facebook.com/marketplace/{city}/vehicles?"
                    f"minPrice={min_p}&maxPrice={max_p}&sortBy=creation_time_descend&exact=false"
                )
                if query:
                    search_url += f"&query={query}"

                try:
                    await page.goto(search_url, wait_until="domcontentloaded", timeout=25000)
                    await page.wait_for_timeout(2500)

                    for _ in range(scroll_passes):
                        await page.evaluate("window.scrollBy(0, window.innerHeight * 2.5)")
                        await page.wait_for_timeout(1600)

                    cards = await page.query_selector_all("a[href*='/marketplace/item/']")
                    for card in cards:
                        href = await card.get_attribute("href")
                        if not href:
                            continue
                        item_id = href.split("/marketplace/item/")[1].split("/")[0].split("?")[0]
                        if item_id in seen_ids:
                            continue
                        seen_ids.add(item_id)

                        text_blob = await card.inner_text()
                        lines = [l.strip() for l in text_blob.split("\n") if l.strip()]
                        if len(lines) < 2:
                            continue

                        price_lkr = parse_lkr_price(lines[0])
                        title = lines[1]
                        location = lines[2] if len(lines) > 2 else city.title()
                        mileage = extract_mileage(text_blob)
                        year = extract_year(title)
                        mkt = estimate_market_value(title, year, price_lkr)
                        is_dlr = detect_dealer("", text_blob, False, db_conn, "")

                        img_el = await card.query_selector("img")
                        img_url = await img_el.get_attribute("src") if img_el else ""

                        results.append(VehicleListing(
                            source="FB Marketplace",
                            external_id=item_id,
                            title=title,
                            price_lkr=price_lkr,
                            market_est_lkr=mkt,
                            snipe_score=calculate_snipe_score(price_lkr, mkt),
                            year=year,
                            mileage_km=mileage,
                            location=location,
                            seller_name="FB Private Seller",
                            seller_phone="",
                            is_dealer=is_dlr,
                            url=f"https://www.facebook.com/marketplace/item/{item_id}",
                            image_url=img_url
                        ))
                except Exception as e:
                    print(f"[FB Marketplace] Error in {city} ({min_p}-{max_p}): {e}")

        await context.close()
    return results