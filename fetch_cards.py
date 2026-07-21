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
PAGE_CACHE = os.path.join(ROOT, ".cache", "tcg")
API = "https://api.pokemontcg.io/v2/cards"
SELECT = "id,name,nationalPokedexNumbers,rarity,artist,set,images,tcgplayer,cardmarket"
PAGE_SIZE = 250
os.makedirs(PAGE_CACHE, exist_ok=True)


def get(url, cache_key=None):
    """GET JSON, optionally caching the raw page to disk (prices are stable
    enough for our purposes and this makes re-runs instant)."""
    if cache_key:
        cp = os.path.join(PAGE_CACHE, cache_key)
        if os.path.exists(cp):
            with open(cp) as f:
                return json.load(f)
    last = None
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "handbook-builder/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            if cache_key:
                with open(os.path.join(PAGE_CACHE, cache_key), "w") as f:
                    json.dump(data, f)
            return data
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            last = e
            time.sleep(3 * (attempt + 1))  # the API 500s intermittently; back off
    raise RuntimeError(f"failed {url}: {last}")


def normalize_tokens(text):
    """Lowercase, strip punctuation/possessives, split into alphanumeric tokens."""
    text = text.lower().replace("'s ", " ").replace("’s ", " ")
    tokens = []
    for raw in text.replace("-", " ").replace(":", " ").replace(".", " ").split():
        tok = "".join(ch for ch in raw if ch.isalnum())
        if tok:
            tokens.append(tok)
    return tokens


def build_species_index():
    """Map species -> dex, and return a matcher for card names.

    The priciest cards (ex/V/GX/VMAX/etc.) often have nationalPokedexNumbers=null,
    so we match them to a species by name. Species names are matched as a
    contiguous token run inside the card name; longest species name wins so
    'Mewtwo GX' maps to Mewtwo (not Mew) and 'Iron Crown ex' maps to Iron Crown.
    """
    data = json.load(open(os.path.join(ROOT, "pokemon.json")))
    species = []  # (tokens, dex)
    for m in data["pokemon"]:
        toks = tuple(normalize_tokens(m["name"]))
        if toks:
            species.append((toks, m["id"]))
    # try longest names first to avoid partial matches
    species.sort(key=lambda s: (-len(s[0]), -sum(len(t) for t in s[0])))

    def match(card_name):
        ctoks = normalize_tokens(card_name)
        n = len(ctoks)
        for toks, dex in species:
            k = len(toks)
            for i in range(n - k + 1):
                if tuple(ctoks[i:i + k]) == toks:
                    return dex
        return None

    return match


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
    match_name = build_species_index()
    best_by_dex = {}     # dex_num -> (price, card_record)
    page = 1
    total = None
    scanned = 0
    matched_by_name = 0
    failed_pages = []
    while True:
        url = f"{API}?pageSize={PAGE_SIZE}&page={page}&select={SELECT}"
        try:
            data = get(url, cache_key=f"page-{page}.json")
        except RuntimeError as e:
            # don't lose all progress over one flaky page; note it and move on
            print(f"  WARN page {page} failed, skipping: {e}", file=sys.stderr)
            failed_pages.append(page)
            page += 1
            if total is not None and page * PAGE_SIZE > total + PAGE_SIZE:
                break
            time.sleep(1)
            continue
        if total is None:
            total = data.get("totalCount", 0)
        cards = data.get("data", [])
        if not cards:
            break
        for c in cards:
            scanned += 1
            price, src = card_price(c)
            if price <= 0:
                continue
            dexes = c.get("nationalPokedexNumbers") or []
            if not dexes:
                # priciest cards (ex/V/GX/VMAX) often lack a dex number — match by name
                dn = match_name(c.get("name") or "")
                if dn is None:
                    continue
                dexes = [dn]
                matched_by_name += 1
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
        # page-based stop so skipped pages can't cause an infinite loop
        if total and page > -(-total // PAGE_SIZE):
            break
        if scanned >= total and not failed_pages:
            break
        time.sleep(0.3)  # be polite to the API

    out = {str(dn): rec for dn, (price, rec) in best_by_dex.items()}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(out)} priciest cards -> {OUT} "
          f"({matched_by_name} card-hits matched by name)", file=sys.stderr)
    if failed_pages:
        print(f"  NOTE: {len(failed_pages)} page(s) failed and were skipped: "
              f"{failed_pages} — re-run to fill them from cache/API.", file=sys.stderr)


if __name__ == "__main__":
    main()
