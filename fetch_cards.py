#!/usr/bin/env python3
"""Fetch the most valuable TCG card for each National Dex number.

Pages through the entire Pokemon TCG API card database once, computes a market
price per card (max across TCGplayer + Cardmarket price points), and keeps the
single priciest card per dex number. Writes cards.json { "6": {...}, ... }.

Note: prices are current market data (TCGplayer / Cardmarket). One-off auction
promos like Pikachu Illustrator are NOT in this dataset, so this reflects the
most expensive *buyable* card, not historical record sales.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "cards.json")
API = "https://api.pokemontcg.io/v2/cards"
SELECT = "id,name,nationalPokedexNumbers,rarity,artist,set,images,tcgplayer,cardmarket"
PAGE_SIZE = 250


def get(url):
    last = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "handbook-builder/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"failed {url}: {last}")


def card_price(card):
    """Return (usd_price, source) — best MARKET (actual-sale) value.

    We use only sale-based prices: TCGplayer `market` and Cardmarket
    `averageSellPrice`/`trendPrice`. We deliberately ignore `high`/`mid`/`low`
    (asking prices), since a single absurd listing (e.g. a common card at
    $200k) would otherwise dominate and make results meaningless.
    """
    best = 0.0
    src = None
    tp = (card.get("tcgplayer") or {}).get("prices") or {}
    for variant, pts in tp.items():
        if not isinstance(pts, dict):
            continue
        v = pts.get("market")
        if v and v > best:
            best, src = v, f"TCGplayer {variant} market"
    # Cardmarket is in EUR; approximate to USD so it's comparable.
    cm = (card.get("cardmarket") or {}).get("prices") or {}
    for key in ("averageSellPrice", "trendPrice"):
        v = cm.get(key)
        if v:
            usd = v * 1.08
            if usd > best:
                best, src = usd, f"Cardmarket {key} (~USD)"
    return best, src


def main():
    best_by_dex = {}     # dex_num -> (price, card_record)
    page = 1
    total = None
    scanned = 0
    while True:
        url = f"{API}?pageSize={PAGE_SIZE}&page={page}&select={SELECT}"
        data = get(url)
        if total is None:
            total = data.get("totalCount", 0)
        cards = data.get("data", [])
        if not cards:
            break
        for c in cards:
            scanned += 1
            dexes = c.get("nationalPokedexNumbers") or []
            if not dexes:
                continue
            price, src = card_price(c)
            if price <= 0:
                continue
            for dn in dexes:
                cur = best_by_dex.get(dn)
                if cur is None or price > cur[0]:
                    best_by_dex[dn] = (price, {
                        "card_name": c.get("name"),
                        "card_id": c.get("id"),
                        "set": (c.get("set") or {}).get("name"),
                        "release_date": (c.get("set") or {}).get("releaseDate"),
                        "rarity": c.get("rarity"),
                        "artist": c.get("artist"),
                        "price_usd": round(price, 2),
                        "price_source": src,
                        "image": (c.get("images") or {}).get("large")
                                 or (c.get("images") or {}).get("small"),
                    })
        print(f"  page {page}/{-(-total//PAGE_SIZE)} — scanned {scanned}/{total}, "
              f"{len(best_by_dex)} dex nums priced", file=sys.stderr)
        page += 1
        if scanned >= total:
            break
        time.sleep(0.3)  # be polite to the API

    out = {str(dn): rec for dn, (price, rec) in best_by_dex.items()}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(out)} priciest cards -> {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
