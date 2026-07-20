#!/usr/bin/env python3
"""Generate a browsable Markdown handbook from pokemon.json.

Layout:
  handbook/README.md            - index (links to each generation + legend)
  handbook/gen-1-kanto.md ...   - one page per generation, one entry per Pokemon
Images are referenced from ../images (run download_images.py first).
"""
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "handbook")
os.makedirs(OUT_DIR, exist_ok=True)

GENERATIONS = [
    ("generation-i", "Gen 1 — Kanto", "gen-1-kanto.md"),
    ("generation-ii", "Gen 2 — Johto", "gen-2-johto.md"),
    ("generation-iii", "Gen 3 — Hoenn", "gen-3-hoenn.md"),
    ("generation-iv", "Gen 4 — Sinnoh", "gen-4-sinnoh.md"),
    ("generation-v", "Gen 5 — Unova", "gen-5-unova.md"),
    ("generation-vi", "Gen 6 — Kalos", "gen-6-kalos.md"),
    ("generation-vii", "Gen 7 — Alola", "gen-7-alola.md"),
    ("generation-viii", "Gen 8 — Galar", "gen-8-galar.md"),
    ("generation-ix", "Gen 9 — Paldea", "gen-9-paldea.md"),
]

TYPE_EMOJI = {
    "normal": "⚪", "fire": "🔥", "water": "💧", "electric": "⚡", "grass": "🌿",
    "ice": "❄️", "fighting": "🥊", "poison": "☠️", "ground": "⛰️", "flying": "🦅",
    "psychic": "🔮", "bug": "🐛", "rock": "🪨", "ghost": "👻", "dragon": "🐉",
    "dark": "🌑", "steel": "⚙️", "fairy": "✨",
}

STAT_LABELS = [
    ("hp", "HP"), ("attack", "Attack"), ("defense", "Defense"),
    ("special_attack", "Sp. Atk"), ("special_defense", "Sp. Def"),
    ("speed", "Speed"), ("total", "Total"),
]


def title(name):
    return name.replace("-", " ").title()


def type_badges(types):
    return " ".join(f"{TYPE_EMOJI.get(t,'')} {t.title()}" for t in types)


def fmt_weakness(w):
    if not w:
        return "None"
    parts = []
    for t, mult in w.items():
        m = f"{mult:g}×"
        parts.append(f"{TYPE_EMOJI.get(t,'')} {t.title()} ({m})")
    return ", ".join(parts)


def abilities_str(abilities):
    parts = []
    for a in abilities:
        label = title(a["name"])
        if a["hidden"]:
            label += " _(Hidden)_"
        parts.append(label)
    return ", ".join(parts) if parts else "—"


def img_rel(fname):
    return f"../images/{fname}"


def evo_lines(node, depth=0):
    """Render an evolution chain as an indented bullet list with conditions."""
    out = []
    conds = node.get("conditions") or []
    cond_txt = ""
    if conds and depth > 0:
        c = conds[0]
        bits = []
        if c.get("min_level"):
            bits.append(f"Lv {c['min_level']}")
        if c.get("item"):
            bits.append(f"use {title(c['item'])}")
        if c.get("trigger") == "trade" and not c.get("item"):
            bits.append("trade")
        if c.get("min_happiness"):
            bits.append("high friendship")
        if c.get("time_of_day"):
            bits.append(c["time_of_day"])
        if c.get("known_move"):
            bits.append(f"knowing {title(c['known_move'])}")
        if c.get("location"):
            bits.append(f"at {title(c['location'])}")
        if not bits and c.get("trigger"):
            bits.append(title(c["trigger"]))
        if bits:
            cond_txt = f" — _{', '.join(bits)}_"
    out.append("  " * depth + f"- **{title(node['name'])}**{cond_txt}")
    for child in node.get("evolves_to", []):
        out.extend(evo_lines(child, depth + 1))
    return out


def stat_table(stats):
    header = "| " + " | ".join(l for _, l in STAT_LABELS) + " |"
    sep = "|" + "|".join(["---"] * len(STAT_LABELS)) + "|"
    row = "| " + " | ".join(str(stats.get(k, "—")) for k, _ in STAT_LABELS) + " |"
    return "\n".join([header, sep, row])


def render_entry(m, index_paths):
    L = []
    tags = []
    if m["is_legendary"]:
        tags.append("★ Legendary")
    if m["is_mythical"]:
        tags.append("✦ Mythical")
    tag_str = f"  \n_{' · '.join(tags)}_" if tags else ""

    L.append(f'<a id="{m["name"]}"></a>')
    L.append(f"### #{m['id']:04d} — {title(m['name'])}")
    genus = f" · {m['genus']}" if m.get("genus") else ""
    L.append(f"**{type_badges(m['types'])}**{genus}{tag_str}\n")

    img = f"{m['id']:04d}-{m['name']}.png"
    if os.path.exists(os.path.join(ROOT, "images", img)):
        L.append(f'<img src="{img_rel(img)}" width="200" alt="{title(m["name"])}">\n')

    L.append(f"- **Abilities:** {abilities_str(m['abilities'])}")
    L.append(f"- **Weaknesses:** {fmt_weakness(m['weaknesses'])}")
    L.append(f"- **Height:** {m['height_m']} m · **Weight:** {m['weight_kg']} kg\n")

    L.append("**Base Stats**\n")
    L.append(stat_table(m["stats"]) + "\n")

    if m.get("evolution_chain") and m["evolution_chain"].get("evolves_to"):
        L.append("**Evolution**\n")
        L.extend(evo_lines(m["evolution_chain"]))
        L.append("")

    if m.get("facts"):
        L.append("**Pokédex Facts**\n")
        for fct in m["facts"][:3]:
            L.append(f"> {fct}")
        L.append("")

    if m.get("forms"):
        L.append("**Alternate Forms**\n")
        for f in m["forms"]:
            L.append(f"#### {f['form']} — {title(m['name'])}")
            L.append(f"**{type_badges(f['types'])}**\n")
            fimg = f"{m['id']:04d}-{f['form_name']}.png"
            if os.path.exists(os.path.join(ROOT, "images", fimg)):
                L.append(f'<img src="{img_rel(fimg)}" width="180" alt="{f["form"]}">\n')
            L.append(f"- **Abilities:** {abilities_str(f['abilities'])}")
            L.append(f"- **Weaknesses:** {fmt_weakness(f['weaknesses'])}")
            L.append(f"- **Height:** {f['height_m']} m · **Weight:** {f['weight_kg']} kg\n")
            L.append(stat_table(f["stats"]) + "\n")

    L.append("[↑ Back to top](#top)\n")
    L.append("---\n")
    return "\n".join(L)


def main():
    data = json.load(open(os.path.join(ROOT, "pokemon.json")))
    by_gen = {g: [] for g, _, _ in GENERATIONS}
    for m in data["pokemon"]:
        by_gen.setdefault(m["generation"], []).append(m)

    # per-generation pages
    for gen, label, fname in GENERATIONS:
        mons = sorted(by_gen.get(gen, []), key=lambda x: x["id"])
        if not mons:
            continue
        out = [f'<a id="top"></a>', f"# {label}", "",
               f"[← Handbook index](README.md) · {len(mons)} Pokémon", ""]
        # quick jump list
        jump = " · ".join(f"[{title(m['name'])}](#{m['name']})" for m in mons)
        out.append(f"**Jump to:** {jump}\n")
        out.append("---\n")
        for m in mons:
            out.append(render_entry(m, fname))
        with open(os.path.join(OUT_DIR, fname), "w") as f:
            f.write("\n".join(out))

    # index
    total_forms = sum(len(m.get("forms", [])) for m in data["pokemon"])
    idx = [
        "# Pokémon Super Duper Extra Deluxe Essential Handbook",
        "",
        f"A browsable handbook of **{data['count']} Pokémon** (National Dex "
        f"#{data['national_dex_range'][0]}–{data['national_dex_range'][1]}, "
        f"through Paldea/Gen 9) with **{total_forms} Mega, Gigantamax, and regional forms**.",
        "",
        "Each entry has its official artwork, types, abilities (hidden marked), "
        "base stats, computed weaknesses, evolutions, and Pokédex facts.",
        "",
        f"_Data: {data['source']}. Based on the {data['book']}._",
        "",
        "## Generations",
        "",
    ]
    for gen, label, fname in GENERATIONS:
        n = len(by_gen.get(gen, []))
        if n:
            idx.append(f"- **[{label}]({fname})** — {n} Pokémon")
    idx += [
        "",
        "## Type legend",
        "",
        " ".join(f"{e} {t.title()}" for t, e in TYPE_EMOJI.items()),
        "",
        "## Weaknesses",
        "",
        "Weaknesses are computed from each Pokémon's defending type(s) against all "
        "18 attacking types. `2×` = weak, `4×` = doubly weak. Types the Pokémon "
        "resists or is immune to are omitted.",
        "",
    ]
    with open(os.path.join(OUT_DIR, "README.md"), "w") as f:
        f.write("\n".join(idx))

    print(f"Wrote handbook -> {OUT_DIR}")


if __name__ == "__main__":
    main()
