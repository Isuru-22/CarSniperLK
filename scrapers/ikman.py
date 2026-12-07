import json
import re
import time
import requests
from bs4 import BeautifulSoup
from .base import (
    VehicleListing, parse_lkr_price, extract_year,
    extract_mileage, estimate_market_value, calculate_snipe_score, detect_dealer
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}

def scrape_ikman_deep(db_conn, max_pages: int = 8, query: str = "") -> list[VehicleListing]:
    results = []
    for page in range(1, max_pages + 1):
        url = f"https://ikman.lk/en/ads/sri-lanka/cars?sort=date&order=desc&page={page}"
        if query:
            url += f"&query={requests.utils.quote(query)}"
        
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            if resp.status_code != 200:
                break

            # Extract structured window.initialData JSON for fast, high-accuracy parsing
            match = re.search(r"window\.initialData\s*=\s*(\{.*?\});\s*</script>", resp.text, re.DOTALL)
            ads_data = []
            if match:
                data = json.loads(match.group(1))
                ads_data = data.get("serp", {}).get("ads", {}).get("data", {}).get("ads", [])
            
            if not ads_data:
                # Fallback HTML parse
                soup = BeautifulSoup(resp.text, "html.parser")
                cards = soup.select("li.normal--2QYVk, a.gtm-ad-item")
                if not cards:
                    break
                for card in cards:
                    title = card.find("h2").get_text(strip=True) if card.find("h2") else ""
                    price_raw = card.select_one(".price--3SnqI")
                    price_lkr = parse_lkr_price(price_raw.get_text() if price_raw else "")
                    link = "https://ikman.lk" + card.get("href", "")
                    ext_id = link.split("-")[-1]
                    is_member = bool(card.select_one(".member-badge, .verified-badge"))
                    year = extract_year(title)
                    mileage = extract_mileage(card.get_text(" "))
                    mkt = estimate_market_value(title, year, price_lkr)
                    results.append(VehicleListing(
                        source="ikman.lk",
                        external_id=ext_id,
                        title=title,
                        price_lkr=price_lkr,
                        market_est_lkr=mkt,
                        snipe_score=calculate_snipe_score(price_lkr, mkt),
                        year=year,
                        mileage_km=mileage,
                        location="Sri Lanka",
                        seller_name="Private" if not is_member else "Member Dealer",
                        seller_phone="",
                        is_dealer=is_member,
                        url=link,
                        image_url=""
                    ))
            else:
                for ad in ads_data:
                    title = ad.get("title", "")
                    price_lkr = parse_lkr_price(str(ad.get("price", "")))
                    slug = ad.get("slug", "")
                    link = f"https://ikman.lk/en/ad/{slug}"
                    ext_id = str(ad.get("id", slug))
                    is_member = bool(ad.get("isMember", False) or ad.get("shopName"))
                    loc = ad.get("location", "Sri Lanka")
                    desc = ad.get("description", "")
                    year = extract_year(f"{title} {desc}")
                    mileage = extract_mileage(f"{title} {desc}")
                    mkt = estimate_market_value(title, year, price_lkr)
                    is_dlr = detect_dealer(ad.get("shopName", ""), desc, is_member, db_conn, "")
                    
                    results.append(VehicleListing(
                        source="ikman.lk",
                        external_id=ext_id,
                        title=title,
                        price_lkr=price_lkr,
                        market_est_lkr=mkt,
                        snipe_score=calculate_snipe_score(price_lkr, mkt),
                        year=year,
                        mileage_km=mileage,
                        location=loc,
                        seller_name=ad.get("shopName") or "Private Seller",
                        seller_phone="",
                        is_dealer=is_dlr,
                        url=link,
                        image_url=ad.get("imgUrl", "")
                    ))
            time.sleep(1.2)  # Polite rate limit
        except Exception as e:
            print(f"[ikman] Error on page {page}: {e}")
            break
    return results