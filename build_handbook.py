#!/usr/bin/env python3
"""
Build a JSON dataset of every Pokemon (National Dex #1-1025, through Paldea/Gen 9)
matching the "Pokemon Super Duper Extra Deluxe Essential Handbook":
types, abilities, base stats, weaknesses, evolutions, and facts.

Data source: PokeAPI (https://pokeapi.co). Includes Paldean Pokemon and forms.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://pokeapi.co/api/v2"
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pokemon.json")
MAX_ID = 1025          # Pecharunt is the last National Dex # in Gen 9
WORKERS = 12
os.makedirs(CACHE_DIR, exist_ok=True)

# Paradox Pokemon (Gen 9). PokeAPI has no flag for these, so we classify by name.
# "Ancient" = Past paradox forms; "Future" = Future paradox forms.
ANCIENT_PARADOX = {
    "great-tusk", "scream-tail", "brute-bonnet", "flutter-mane", "slither-wing",
    "sandy-shocks", "roaring-moon", "walking-wake", "gouging-fire", "raging-bolt",
}
FUTURE_PARADOX = {
    "iron-treads", "iron-bundle", "iron-hands", "iron-jugulis", "iron-moth",
    "iron-thorns", "iron-valiant", "iron-leaves", "iron-boulder", "iron-crown",
}


def fetch(url):
    """GET url as JSON, with on-disk caching + retries."""
    key = url.replace(BASE + "/", "").replace("/", "_").strip("_") + ".json"
    path = os.path.join(CACHE_DIR, key)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    last = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "handbook-builder/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            with open(path, "w") as f:
                json.dump(data, f)
            return data
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"failed {url}: {last}")


def en(entries, key):
    """Return English text from a *_text_entries list."""
    for e in entries:
        if e["language"]["name"] == "en":
            return e[key].replace("\n", " ").replace("\f", " ").strip()
    return None


def build_type_chart():
    """Map each defending type -> {attacking_type: multiplier} using the API."""
    types = fetch(f"{BASE}/type?limit=50")["results"]
    chart = {}
    for t in types:
        name = t["name"]
        if name in ("unknown", "shadow", "stellar"):
            continue
        rel = fetch(t["url"])["damage_relations"]
        mult = {}
        for x in rel["double_damage_from"]:
            mult[x["name"]] = 2.0
        for x in rel["half_damage_from"]:
            mult[x["name"]] = 0.5
        for x in rel["no_damage_from"]:
            mult[x["name"]] = 0.0
        chart[name] = mult
    return chart


def weaknesses_for(types, chart):
    """Given a defender's type list, return dict of attacking_type -> multiplier
    for anything > 1x (i.e. actual weaknesses, incl 4x)."""
    attacking = set(chart.keys())
    result = {}
    for atk in attacking:
        m = 1.0
        for dt in types:
            m *= chart.get(dt, {}).get(atk, 1.0)
        if m > 1.0:
            result[atk] = m
    # sort strongest first
    return dict(sorted(result.items(), key=lambda kv: (-kv[1], kv[0])))


def parse_evo_chain(chain):
    """Flatten an evolution chain into a readable nested structure."""
    def node(n):
        details = []
        for d in n["evolution_details"]:
            trigger = d["trigger"]["name"] if d.get("trigger") else None
            cond = {"trigger": trigger}
            if d.get("min_level"):
                cond["min_level"] = d["min_level"]
            if d.get("item"):
                cond["item"] = d["item"]["name"]
            if d.get("held_item"):
                cond["held_item"] = d["held_item"]["name"]
            if d.get("min_happiness"):
                cond["min_happiness"] = d["min_happiness"]
            if d.get("time_of_day"):
                cond["time_of_day"] = d["time_of_day"]
            if d.get("location"):
                cond["location"] = d["location"]["name"]
            if d.get("known_move"):
                cond["known_move"] = d["known_move"]["name"]
            if d.get("trade_species"):
                cond["trade_species"] = d["trade_species"]["name"]
            details.append(cond)
        return {
            "name": n["species"]["name"],
            "evolves_to": [node(c) for c in n["evolves_to"]],
            "conditions": details,
        }
    return node(chain)


def classify_form(variety_name, species_name):
    """Return a human label for a Mega/Primal/Gigantamax/regional form,
    or None for cosmetic/battle forms we don't want in the handbook."""
    suffix = variety_name[len(species_name):].strip("-")
    if not suffix:
        return None
    exact = {
        "mega": "Mega",
        "mega-x": "Mega X",
        "mega-y": "Mega Y",
        "primal": "Primal",
        "gmax": "Gigantamax",
        "eternamax": "Eternamax",
        "alola": "Alolan Form",
        "galar": "Galarian Form",
        "hisui": "Hisuian Form",
        "paldea": "Paldean Form",
        "paldea-combat-breed": "Paldean Form (Combat Breed)",
        "paldea-blaze-breed": "Paldean Form (Blaze Breed)",
        "paldea-aqua-breed": "Paldean Form (Aqua Breed)",
    }
    return exact.get(suffix)


def artwork(pk):
    """Prefer official artwork; fall back to default sprite."""
    other = pk.get("sprites", {}).get("other", {})
    art = other.get("official-artwork", {}).get("front_default")
    return art or pk.get("sprites", {}).get("front_default")


def variety_data(pk, chart):
    """Extract types/abilities/stats/weaknesses/art from one /pokemon variety."""
    types = [t["type"]["name"] for t in sorted(pk["types"], key=lambda x: x["slot"])]
    abilities = [
        {"name": a["ability"]["name"], "hidden": a["is_hidden"]}
        for a in sorted(pk["abilities"], key=lambda x: x["slot"])
    ]
    stats = {s["stat"]["name"]: s["base_stat"] for s in pk["stats"]}
    return {
        "types": types,
        "abilities": abilities,
        "stats": {
            "hp": stats.get("hp"),
            "attack": stats.get("attack"),
            "defense": stats.get("defense"),
            "special_attack": stats.get("special-attack"),
            "special_defense": stats.get("special-defense"),
            "speed": stats.get("speed"),
            "total": sum(stats.values()),
        },
        "weaknesses": weaknesses_for(types, chart),
        "height_m": pk["height"] / 10.0,
        "weight_kg": pk["weight"] / 10.0,
        "image_url": artwork(pk),
    }


def build_one(species_id, chart, evo_cache):
    sp = fetch(f"{BASE}/pokemon-species/{species_id}")
    # default (base) variety
    default_name = None
    for v in sp["varieties"]:
        if v["is_default"]:
            default_name = v["pokemon"]["name"]
            break
    if not default_name:
        default_name = sp["varieties"][0]["pokemon"]["name"]
    pk = fetch(f"{BASE}/pokemon/{default_name}")

    # alternate forms: Mega / Primal / Gigantamax / regional variants
    forms = []
    for v in sp["varieties"]:
        if v["is_default"]:
            continue
        label = classify_form(v["pokemon"]["name"], sp["name"])
        if not label:
            continue
        fpk = fetch(v["pokemon"]["url"])
        fd = variety_data(fpk, chart)
        fd["form"] = label
        fd["form_name"] = v["pokemon"]["name"]
        forms.append(fd)

    # evolution chain (cached by chain id)
    evo = None
    if sp.get("evolution_chain"):
        chain_url = sp["evolution_chain"]["url"]
        if chain_url not in evo_cache:
            evo_cache[chain_url] = parse_evo_chain(fetch(chain_url)["chain"])
        evo = evo_cache[chain_url]

    facts = [en_ for en_ in
             [en([e], "flavor_text") for e in sp["flavor_text_entries"]
              if e["language"]["name"] == "en"]]
    # dedupe facts, keep order
    seen, uniq = set(), []
    for f in facts:
        if f and f not in seen:
            seen.add(f)
            uniq.append(f)

    entry = {
        "id": sp["id"],
        "name": sp["name"],
        "genus": en(sp["genera"], "genus"),
        "generation": sp["generation"]["name"],
        "is_legendary": sp["is_legendary"],
        "is_mythical": sp["is_mythical"],
        "paradox": ("ancient" if sp["name"] in ANCIENT_PARADOX
                    else "future" if sp["name"] in FUTURE_PARADOX else None),
        "evolution_chain": evo,
        "facts": uniq[:6],
    }
    entry.update(variety_data(pk, chart))
    entry["forms"] = forms
    return entry


def main():
    print("Building type-effectiveness chart...", file=sys.stderr)
    chart = build_type_chart()

    evo_cache = {}
    results = {}
    ids = list(range(1, MAX_ID + 1))

    print(f"Fetching {len(ids)} Pokemon with {WORKERS} workers...", file=sys.stderr)
    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(build_one, i, chart, evo_cache): i for i in ids}
        for fut in as_completed(futs):
            i = futs[fut]
            try:
                results[i] = fut.result()
            except Exception as e:
                print(f"  ERROR #{i}: {e}", file=sys.stderr)
            done += 1
            if done % 50 == 0:
                print(f"  {done}/{len(ids)}", file=sys.stderr)

    ordered = [results[i] for i in ids if i in results]
    payload = {
        "source": "PokeAPI (https://pokeapi.co)",
        "book": "Pokemon Super Duper Extra Deluxe Essential Handbook (Scholastic)",
        "national_dex_range": [1, MAX_ID],
        "count": len(ordered),
        "type_chart": chart,
        "pokemon": ordered,
    }
    with open(OUT, "w") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(ordered)} Pokemon -> {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
