#!/usr/bin/env python3
"""Generate a single browsable index.html from pokemon.json.

References images from ./images (relative), so open it from the project root.
Includes live search + type/generation filters, all client-side.
"""
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "index.html")

TYPE_COLORS = {
    "normal": "#9099a1", "fire": "#ff9c54", "water": "#4d90d5", "electric": "#f3d23b",
    "grass": "#63bc5a", "ice": "#74cec0", "fighting": "#ce4066", "poison": "#ab6ac8",
    "ground": "#d97746", "flying": "#8fa8dd", "psychic": "#f97176", "bug": "#90c12c",
    "rock": "#c7b78b", "ghost": "#5269ac", "dragon": "#0a6dc4", "dark": "#5a5366",
    "steel": "#5a8ea1", "fairy": "#ec8fe6",
}

GEN_LABELS = {
    "generation-i": "Gen 1 · Kanto", "generation-ii": "Gen 2 · Johto",
    "generation-iii": "Gen 3 · Hoenn", "generation-iv": "Gen 4 · Sinnoh",
    "generation-v": "Gen 5 · Unova", "generation-vi": "Gen 6 · Kalos",
    "generation-vii": "Gen 7 · Alola", "generation-viii": "Gen 8 · Galar",
    "generation-ix": "Gen 9 · Paldea",
}
GEN_ORDER = list(GEN_LABELS.keys())


def img_exists(fname):
    return os.path.exists(os.path.join(ROOT, "images", fname))


def main():
    data = json.load(open(os.path.join(ROOT, "pokemon.json")))
    # priciest TCG card per dex number (optional; run fetch_cards.py first)
    cards_path = os.path.join(ROOT, "cards.json")
    cards = json.load(open(cards_path)) if os.path.exists(cards_path) else {}
    # attach image filenames + card data the client can use
    for m in data["pokemon"]:
        fn = f"{m['id']:04d}-{m['name']}.png"
        m["img"] = f"images/{fn}" if img_exists(fn) else None
        m["card"] = cards.get(str(m["id"]))
        for f in m.get("forms", []):
            ffn = f"{m['id']:04d}-{f['form_name']}.png"
            f["img"] = f"images/{ffn}" if img_exists(ffn) else None

    total_forms = sum(len(m.get("forms", [])) for m in data["pokemon"])
    payload = json.dumps({
        "pokemon": data["pokemon"],
        "count": data["count"],
        "forms": total_forms,
    }, ensure_ascii=False)

    type_colors_js = json.dumps(TYPE_COLORS)
    gen_labels_js = json.dumps(GEN_LABELS)
    gen_order_js = json.dumps(GEN_ORDER)

    html = HTML_TEMPLATE.replace("/*DATA*/", payload) \
        .replace("/*TYPE_COLORS*/", type_colors_js) \
        .replace("/*GEN_LABELS*/", gen_labels_js) \
        .replace("/*GEN_ORDER*/", gen_order_js)

    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    size = os.path.getsize(OUT) / 1024
    print(f"Wrote {OUT} ({size:.0f} KB) — {data['count']} Pokémon, {total_forms} forms")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pokémon Essential Handbook</title>
<style>
  :root{
    --bg:#0f1116; --card:#1a1e27; --card2:#222836; --text:#e8eaed; --muted:#98a0ad;
    --accent:#ffcb05; --border:#2c3340;
  }
  *{box-sizing:border-box}
  body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    background:var(--bg);color:var(--text);}
  header{position:sticky;top:0;z-index:20;background:linear-gradient(#141821,#141821ee);
    backdrop-filter:blur(8px);border-bottom:1px solid var(--border);padding:14px 18px;}
  h1{margin:0 0 2px;font-size:20px;letter-spacing:.3px}
  h1 span{color:var(--accent)}
  .sub{color:var(--muted);font-size:12px;margin-bottom:10px}
  .controls{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
  input[type=search],select{background:var(--card2);color:var(--text);border:1px solid var(--border);
    border-radius:8px;padding:8px 10px;font-size:14px;outline:none}
  input[type=search]{min-width:240px;flex:1}
  input[type=search]:focus,select:focus{border-color:var(--accent)}
  .count{color:var(--muted);font-size:12px;white-space:nowrap}
  .types-filter{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}
  .tchip{cursor:pointer;border:1px solid var(--border);border-radius:999px;padding:3px 10px;
    font-size:11px;text-transform:capitalize;opacity:.55;user-select:none;color:#111;font-weight:600}
  .tchip.on{opacity:1;outline:2px solid #fff3}
  main{padding:16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px;max-width:1600px;margin:0 auto}
  .card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:12px;
    display:flex;flex-direction:column;cursor:pointer;transition:transform .08s,border-color .08s}
  .card:hover{transform:translateY(-2px);border-color:var(--accent)}
  .card img{width:100%;height:150px;object-fit:contain;background:radial-gradient(circle at 50% 40%,#2a3040,#1a1e27)}
  .dexno{color:var(--muted);font-size:12px;font-variant-numeric:tabular-nums}
  .pname{font-weight:700;font-size:15px;margin:2px 0 6px;text-transform:capitalize}
  .badges{display:flex;gap:5px;flex-wrap:wrap;margin-bottom:6px}
  .badge{font-size:10px;padding:2px 8px;border-radius:999px;color:#111;font-weight:700;text-transform:capitalize}
  .tag{font-size:10px;color:var(--accent);font-weight:600}
  .tag.ancient{color:#e8a24a}
  .tag.future{color:#57d5e0}
  .formcount{font-size:10px;color:var(--muted);margin-top:auto;padding-top:6px}
  /* modal */
  .overlay{position:fixed;inset:0;background:#000a;backdrop-filter:blur(3px);z-index:50;display:none;
    align-items:flex-start;justify-content:center;overflow:auto;padding:30px 14px}
  .overlay.open{display:flex}
  .modal{background:var(--card);border:1px solid var(--border);border-radius:16px;max-width:820px;width:100%;
    padding:22px;position:relative}
  .close{position:absolute;top:12px;right:14px;font-size:26px;color:var(--muted);cursor:pointer;line-height:1}
  .mhead{display:flex;gap:18px;flex-wrap:wrap;align-items:center}
  .mhead img{width:200px;height:200px;object-fit:contain;background:radial-gradient(circle at 50% 40%,#2a3040,#1a1e27);border-radius:12px}
  .mtitle{font-size:24px;font-weight:800;text-transform:capitalize;margin:0}
  .genus{color:var(--muted);font-size:13px;margin:2px 0 8px}
  table{border-collapse:collapse;width:100%;margin:8px 0;font-size:13px}
  th,td{border:1px solid var(--border);padding:5px 8px;text-align:center;font-variant-numeric:tabular-nums}
  th{background:var(--card2);color:var(--muted);font-weight:600}
  .statbar{height:6px;border-radius:3px;background:var(--accent);margin-top:3px}
  .sec{margin-top:16px}
  .sec h3{margin:0 0 6px;font-size:13px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted)}
  .weak{display:flex;gap:6px;flex-wrap:wrap}
  .fact{background:var(--card2);border-left:3px solid var(--accent);padding:6px 10px;border-radius:6px;
    font-size:13px;color:#cfd4dc;margin:5px 0}
  .evo{font-size:13px;line-height:1.7}
  .evo .arrow{color:var(--muted)}
  .form{background:var(--card2);border:1px solid var(--border);border-radius:12px;padding:12px;margin-top:10px}
  .form img{width:130px;height:130px;object-fit:contain;float:right}
  .tcgcard{display:flex;gap:16px;align-items:flex-start;background:var(--card2);
    border:1px solid var(--border);border-radius:12px;padding:14px}
  .tcgcard img{width:170px;border-radius:8px;box-shadow:0 4px 16px #0008;transition:transform .1s}
  .tcgcard img:hover{transform:scale(1.03)}
  .tcginfo{flex:1;min-width:160px}
  .tcgprice{font-size:26px;font-weight:800;color:#7ee081;margin-bottom:4px}
  .tcgsrc{font-size:11px;opacity:.7;margin-top:6px}
  .kv{color:var(--muted);font-size:13px;margin:3px 0}
  .kv b{color:var(--text)}
  @media (max-width:640px){.mhead img{width:150px;height:150px}}
</style>
</head>
<body>
<header>
  <h1><span>Pokémon</span> Essential Handbook</h1>
  <div class="sub" id="subtitle"></div>
  <div class="controls">
    <input type="search" id="q" placeholder="Search by name or #dex number…" autocomplete="off">
    <select id="gen"><option value="">All generations</option></select>
    <select id="sort">
      <option value="id">Sort: Dex #</option>
      <option value="name">Sort: Name</option>
      <option value="total">Sort: Stat total ↓</option>
    </select>
    <select id="rarity">
      <option value="">All rarities</option>
      <option value="legendary">Legendary</option>
      <option value="mythical">Mythical</option>
      <option value="legend_myth">Legendary + Mythical</option>
      <option value="ancient">Ancient Paradox</option>
      <option value="future">Future Paradox</option>
      <option value="paradox">Any Paradox</option>
    </select>
    <span class="count" id="count"></span>
  </div>
  <div class="types-filter" id="typesFilter"></div>
</header>
<main id="grid"></main>

<div class="overlay" id="overlay"><div class="modal" id="modal"></div></div>

<script>
const DATA = /*DATA*/;
const TYPE_COLORS = /*TYPE_COLORS*/;
const GEN_LABELS = /*GEN_LABELS*/;
const GEN_ORDER = /*GEN_ORDER*/;
const STAT_KEYS = [["hp","HP"],["attack","Atk"],["defense","Def"],["special_attack","SpA"],["special_defense","SpD"],["speed","Spe"]];
const cap = s => s.replace(/-/g," ").replace(/\b\w/g,c=>c.toUpperCase());
const tcolor = t => TYPE_COLORS[t]||"#888";
// rarity/paradox tags shown next to a Pokémon; returns array of {cls,label}
function tagsFor(p){
  const t=[];
  if(p.is_mythical) t.push({cls:"",label:"✦ Mythical"});
  else if(p.is_legendary) t.push({cls:"",label:"★ Legendary"});
  if(p.paradox==="ancient") t.push({cls:"ancient",label:"◆ Ancient Paradox"});
  else if(p.paradox==="future") t.push({cls:"future",label:"◆ Future Paradox"});
  return t;
}
const tagsHtml = p => tagsFor(p).map(t=>`<span class="tag ${t.cls}">${t.label}</span>`).join(" ");

document.getElementById("subtitle").textContent =
  `${DATA.count} Pokémon · ${DATA.forms} Mega / Gigantamax / regional forms · data from PokéAPI`;

// gen dropdown
const genSel=document.getElementById("gen");
GEN_ORDER.forEach(g=>{ if(DATA.pokemon.some(p=>p.generation===g)){
  const o=document.createElement("option");o.value=g;o.textContent=GEN_LABELS[g];genSel.appendChild(o);}});

// type filter chips
const activeTypes=new Set();
const tf=document.getElementById("typesFilter");
Object.keys(TYPE_COLORS).forEach(t=>{
  const c=document.createElement("span");c.className="tchip";c.textContent=t;
  c.style.background=tcolor(t);
  c.onclick=()=>{c.classList.toggle("on");activeTypes.has(t)?activeTypes.delete(t):activeTypes.add(t);render();};
  tf.appendChild(c);
});

const badge=t=>`<span class="badge" style="background:${tcolor(t)}">${t}</span>`;

function matches(p){
  const q=document.getElementById("q").value.trim().toLowerCase();
  if(q){
    const num=q.replace(/^#/,"");
    const hit = p.name.includes(q) || String(p.id)===num || String(p.id).padStart(4,"0").includes(num);
    if(!hit) return false;
  }
  const g=genSel.value; if(g && p.generation!==g) return false;
  const r=document.getElementById("rarity").value;
  if(r==="legendary" && !p.is_legendary) return false;
  if(r==="mythical" && !p.is_mythical) return false;
  if(r==="legend_myth" && !(p.is_legendary||p.is_mythical)) return false;
  if(r==="ancient" && p.paradox!=="ancient") return false;
  if(r==="future" && p.paradox!=="future") return false;
  if(r==="paradox" && !p.paradox) return false;
  if(activeTypes.size){ for(const t of activeTypes) if(!p.types.includes(t)) return false; }
  return true;
}

function render(){
  const sort=document.getElementById("sort").value;
  let list=DATA.pokemon.filter(matches);
  if(sort==="name") list.sort((a,b)=>a.name.localeCompare(b.name));
  else if(sort==="total") list.sort((a,b)=>b.stats.total-a.stats.total);
  else list.sort((a,b)=>a.id-b.id);

  document.getElementById("count").textContent=`${list.length} shown`;
  const grid=document.getElementById("grid");
  grid.innerHTML="";
  const frag=document.createDocumentFragment();
  for(const p of list){
    const c=document.createElement("div");c.className="card";c.onclick=()=>openModal(p.id);
    c.innerHTML=`
      <img loading="lazy" src="${p.img||''}" alt="${p.name}">
      <div class="dexno">#${String(p.id).padStart(4,"0")} ${tagsHtml(p)}</div>
      <div class="pname">${cap(p.name)}</div>
      <div class="badges">${p.types.map(badge).join("")}</div>
      ${p.forms&&p.forms.length?`<div class="formcount">+${p.forms.length} form${p.forms.length>1?"s":""}</div>`:""}
    `;
    frag.appendChild(c);
  }
  grid.appendChild(frag);
}

function statTable(stats){
  const max=200;
  let rows=STAT_KEYS.map(([k,l])=>{
    const v=stats[k]||0;
    return `<tr><th>${l}</th><td>${v}<div class="statbar" style="width:${Math.min(100,v/max*100)}%"></div></td></tr>`;
  }).join("");
  return `<table>${rows}<tr><th>Total</th><td><b>${stats.total}</b></td></tr></table>`;
}
function weakHtml(w){
  const keys=Object.keys(w);
  if(!keys.length) return '<span class="kv">None</span>';
  return `<div class="weak">${keys.map(t=>`<span class="badge" style="background:${tcolor(t)}">${t} ${w[t]}×</span>`).join("")}</div>`;
}
function abil(a){return a.map(x=>cap(x.name)+(x.hidden?" (Hidden)":"")).join(", ")||"—";}
function evoHtml(node){
  if(!node) return "";
  function walk(n){
    let s=`<b>${cap(n.name)}</b>`;
    if(n.evolves_to&&n.evolves_to.length){
      const kids=n.evolves_to.map(k=>{
        const c=(k.conditions&&k.conditions[0])||{};
        let cond=[];
        if(c.min_level)cond.push("Lv "+c.min_level);
        if(c.item)cond.push("use "+cap(c.item));
        if(c.trigger==="trade"&&!c.item)cond.push("trade");
        if(c.min_happiness)cond.push("friendship");
        if(c.known_move)cond.push("learn "+cap(c.known_move));
        const label=cond.length?` <span class="arrow">→(${cond.join(", ")})→</span> `:` <span class="arrow">→</span> `;
        return label+walk(k);
      }).join(" &nbsp; ");
      s+=" "+kids;
    }
    return s;
  }
  return `<div class="evo">${walk(node)}</div>`;
}
function formHtml(m,f){
  return `<div class="form">
    ${f.img?`<img src="${f.img}" alt="${f.form}">`:""}
    <div style="font-weight:700">${f.form} — ${cap(m.name)}</div>
    <div class="badges" style="margin:6px 0">${f.types.map(badge).join("")}</div>
    <div class="kv"><b>Abilities:</b> ${abil(f.abilities)}</div>
    <div class="kv"><b>Weaknesses:</b></div>${weakHtml(f.weaknesses)}
    <div class="kv"><b>Height:</b> ${f.height_m} m · <b>Weight:</b> ${f.weight_kg} kg</div>
    ${statTable(f.stats)}
    <div style="clear:both"></div>
  </div>`;
}

function cardHtml(c){
  if(!c) return "";
  const price = c.price_usd!=null ? "$"+Number(c.price_usd).toLocaleString(undefined,{maximumFractionDigits:0}) : "—";
  const meta=[c.set,c.release_date?("("+c.release_date.slice(0,4)+")"):"",c.rarity].filter(Boolean).join(" · ");
  return `<div class="tcgcard">
    ${c.image?`<a href="${c.image}" target="_blank" rel="noopener"><img src="${c.image}" alt="${c.card_name}" loading="lazy"></a>`:""}
    <div class="tcginfo">
      <div class="tcgprice">${price}</div>
      <div style="font-weight:700">${c.card_name||""}</div>
      <div class="kv">${meta}</div>
      ${c.artist?`<div class="kv">Illustrator: <b>${c.artist}</b></div>`:""}
      <div class="kv tcgsrc">${c.price_source||""}</div>
    </div>
  </div>`;
}

const byId=Object.fromEntries(DATA.pokemon.map(p=>[p.id,p]));
function openModal(id){
  const p=byId[id];
  const tags = tagsHtml(p);
  document.getElementById("modal").innerHTML=`
    <span class="close" onclick="closeModal()">×</span>
    <div class="mhead">
      <img src="${p.img||''}" alt="${p.name}">
      <div>
        <div class="dexno">#${String(p.id).padStart(4,"0")} · ${GEN_LABELS[p.generation]||""} ${tags?'· '+tags:''}</div>
        <h2 class="mtitle">${cap(p.name)}</h2>
        <div class="genus">${p.genus||""}</div>
        <div class="badges">${p.types.map(badge).join("")}</div>
        <div class="kv"><b>Abilities:</b> ${abil(p.abilities)}</div>
        <div class="kv"><b>Height:</b> ${p.height_m} m · <b>Weight:</b> ${p.weight_kg} kg</div>
      </div>
    </div>
    <div class="sec"><h3>Base Stats</h3>${statTable(p.stats)}</div>
    <div class="sec"><h3>Weaknesses</h3>${weakHtml(p.weaknesses)}</div>
    ${p.evolution_chain&&p.evolution_chain.evolves_to&&p.evolution_chain.evolves_to.length?`<div class="sec"><h3>Evolution</h3>${evoHtml(p.evolution_chain)}</div>`:""}
    ${p.facts&&p.facts.length?`<div class="sec"><h3>Pokédex Facts</h3>${p.facts.slice(0,4).map(f=>`<div class="fact">${f}</div>`).join("")}</div>`:""}
    ${p.card?`<div class="sec"><h3>Most Valuable Card</h3>${cardHtml(p.card)}</div>`:""}
    ${p.forms&&p.forms.length?`<div class="sec"><h3>Alternate Forms</h3>${p.forms.map(f=>formHtml(p,f)).join("")}</div>`:""}
  `;
  document.getElementById("overlay").classList.add("open");
}
function closeModal(){document.getElementById("overlay").classList.remove("open");}
document.getElementById("overlay").onclick=e=>{if(e.target.id==="overlay")closeModal();};
document.addEventListener("keydown",e=>{if(e.key==="Escape")closeModal();});

["q","gen","sort","rarity"].forEach(id=>{
  const el=document.getElementById(id);
  el.addEventListener(id==="q"?"input":"change",render);
});
render();
</script>
</body>
</html>"""


if __name__ == "__main__":
    main()
