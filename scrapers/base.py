import re
import hashlib
import sqlite3
from dataclasses import dataclass, asdict
from typing import Optional

# Rolling 90-day benchmark medians (LKR) - auto-updated as DB grows
MARKET_BENCHMARKS = {
    "wagon r stingray": 7450000,
    "wagon r fz": 7100000,
    "vezel": 12400000,
    "aqua": 8400000,
    "axio": 10800000,
    "premio": 14600000,
    "allion": 13200000,
    "vitz": 7800000,
    "alto": 3950000,
    "civic": 13500000,
    "prius": 11500000,
    "raize": 13800000,
    "fit": 8200000,
}

DEALER_KEYWORDS = [
    "auto mart", "motors", "car sale", "enterprises", "trading",
    "leasing can be arranged", "exchange possible", "finance can be arranged",
    "showroom", "lanka auto", "imports"
]

@dataclass
class VehicleListing:
    source: str
    external_id: str
    title: str
    price_lkr: int
    market_est_lkr: int
    snipe_score: float
    year: Optional[int]
    mileage_km: Optional[int]
    location: str
    seller_name: str
    seller_phone: str
    is_dealer: bool
    url: str
    image_url: str
    fingerprint: str = ""

    def __post_init__(self):
        raw_fp = f"{self.year}_{self.mileage_km}_{self.price_lkr}_{self.seller_phone[-7:] if self.seller_phone else self.title[:15]}"
        self.fingerprint = hashlib.md5(raw_fp.lower().encode()).hexdigest()


def parse_lkr_price(raw_price: str) -> int:
    if not raw_price:
        return 0
    text = raw_price.lower().replace(",", "").replace("rs.", "").replace("rs", "").strip()
    if "negotiable" in text or "call" in text:
        return 0
    
    # Handle "95 lakhs" or "9.5m"
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac)", text)
    if lakh_match:
        return int(float(lakh_match.group(1)) * 100000)
        
    m_match = re.search(r"(\d+(?:\.\d+)?)\s*m\b", text)
    if m_match:
        return int(float(m_match.group(1)) * 1000000)

    digits = re.sub(r"[^\d]", "", text)
    val = int(digits) if digits else 0
    # Sanity filter for Sri Lankan car prices (500k to 150M LKR)
    return val if 500_000 <= val <= 150_000_000 else 0


def extract_year(text: str) -> Optional[int]:
    match = re.search(r"\b(199\d|20[0-2]\d)\b", text)
    return int(match.group(1)) if match else None


def extract_mileage(text: str) -> Optional[int]:
    match = re.search(r"(\d{1,3}(?:,\d{3})+|\d{4,6})\s*km", text.lower())
    if match:
        return int(match.group(1).replace(",", ""))
    return None


def estimate_market_value(title: str, year: Optional[int], listed_price: int) -> int:
    title_l = title.lower()
    base = 0
    for key, val in MARKET_BENCHMARKS.items():
        if key in title_l:
            base = val
            break
    if base == 0:
        return int(listed_price * 1.04) if listed_price > 0 else 0
    if year and year >= 2020:
        base = int(base * 1.15)
    elif year and year <= 2013:
        base = int(base * 0.82)
    return base


def calculate_snipe_score(listed_price: int, market_est: int) -> float:
    if listed_price <= 0 or market_est <= 0:
        return 0.0
    spread = ((market_est - listed_price) / market_est) * 100
    return round(spread, 1)


def detect_dealer(seller_name: str, description: str, is_member_badge: bool, db_conn: sqlite3.Connection, phone: str) -> bool:
    if is_member_badge:
        return True
    combined = f"{seller_name} {description}".lower()
    if any(kw in combined for kw in DEALER_KEYWORDS):
        return True
    if phone and len(phone) >= 9:
        cur = db_conn.cursor()
        cur.execute("SELECT COUNT(DISTINCT external_id) FROM listings WHERE seller_phone = ?", (phone,))
        count = cur.fetchone()[0]
        if count >= 2:  # Same phone posting multiple different cars = curbstoner/broker
            return True
    return False