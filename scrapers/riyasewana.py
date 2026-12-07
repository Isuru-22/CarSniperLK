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

def scrape_riyasewana_deep(db_conn, max_pages: int = 8, query: str = "") -> list[VehicleListing]:
    results = []
    for page in range(1, max_pages + 1):
        base_url = f"https://riyasewana.com/search/cars?page={page}"
        if query:
            base_url = f"https://riyasewana.com/search/cars/{requests.utils.quote(query)}?page={page}"

        try:
            resp = requests.get(base_url, headers=HEADERS, timeout=15)
            if resp.status_code != 200:
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            items = soup.select("li.item.round")
            if not items:
                break

            for item in items:
                title_el = item.select_one("h2.more a")
                if not title_el:
                    continue
                title = title_el.get_text(strip=True)
                link = title_el.get("href", "")
                ext_id = link.split("-")[-1]

                box_text = item.select_one(".boxtext")
                raw_text = box_text.get_text(" | ", strip=True) if box_text else ""
                
                price_el = item.select_one(".boxintxt.b")
                price_lkr = parse_lkr_price(price_el.get_text(strip=True) if price_el else "")
                
                loc_el = item.select_one(".boxintxt")
                location = loc_el.get_text(strip=True) if loc_el else "Sri Lanka"
                
                img_el = item.select_one(".imgbox img")
                img_url = img_el.get("src", "") if img_el else ""
                if img_url.startswith("//"):
                    img_url = "https:" + img_url

                year = extract_year(title)
                mileage = extract_mileage(raw_text)
                mkt = estimate_market_value(title, year, price_lkr)
                is_dlr = detect_dealer("", raw_text, False, db_conn, "")

                results.append(VehicleListing(
                    source="Riyasewana",
                    external_id=ext_id,
                    title=title,
                    price_lkr=price_lkr,
                    market_est_lkr=mkt,
                    snipe_score=calculate_snipe_score(price_lkr, mkt),
                    year=year,
                    mileage_km=mileage,
                    location=location,
                    seller_name="Private Seller",
                    seller_phone="",
                    is_dealer=is_dlr,
                    url=link,
                    image_url=img_url
                ))
            time.sleep(1.2)
        except Exception as e:
            print(f"[Riyasewana] Error on page {page}: {e}")
            break
    return results