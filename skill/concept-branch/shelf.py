#!/usr/bin/env python3
"""Write the shelf page, "Learning tiles": one tile per concept map in a folder.

    python3 shelf.py MAPS_DIR

build.py calls this after every build, so you rarely need to run it yourself.
Each tile shows the source's title, author, year and its central idea (the root), and opens
to the fundamentals (the root's parts). The page also searches every idea in every map and
links straight to it, filters by theme, and shows how much of each map the reader has opened
(read from the same localStorage the map pages write).

Optional top-level fields in map.json that the shelf uses:
  "year": "1989"                                   shown under the title
  "themes": ["Mind and consciousness", ...]         first one is the main theme
"""
import html, json, re, sys
from pathlib import Path

THEMES = [  # name, colour (light), colour (dark)
    ("Mind and consciousness", "#7a4f9a", "#b391d1"),
    ("Psychedelics and plants", "#2f8a83", "#66c2b9"),
    ("Learning and memory", "#2f6f9f", "#6aa7d6"),
    ("Science and thinking", "#3d5a80", "#8fa9cf"),
    ("Design and products", "#c0582c", "#e8875a"),
    ("Work and building companies", "#8a6a1f", "#d9b04a"),
    ("Story, art and craft", "#b5476b", "#e07e9c"),
    ("Love, desire and persuasion", "#a33b3b", "#e07a72"),
    ("Body and health", "#4f7a3a", "#93c47d"),
    ("Technology and society", "#5b554b", "#b7ad9e"),
]
OTHER = ("Other", "#8c8478", "#857c6f")


def walk_ids(tree):
    """Yield (node, id, depth) with the same ids the map page gives each idea (its #link)."""
    used = set()

    def rec(node, depth):
        s = re.sub(r"[^a-z0-9]+", "-", node.get("t", "").lower()).strip("-")[:48]
        i, n = s, 2
        while i in used:
            i, n = f"{s}-{n}", n + 1
        used.add(i)
        yield node, i, depth
        for ch in node.get("c", []) or []:
            yield from rec(ch, depth + 1)
        if node.get("backstory"):
            yield from rec(node["backstory"], depth + 1)

    yield from rec(tree, 0)


def byline(m):
    if m.get("author"):
        return m["author"]
    return "; ".join(s.get("label", "") for s in m.get("sources", []) if s.get("label"))


def entry(slug, m):
    tree = m["tree"]
    ideas = list(walk_ids(tree))
    parts = [c for c in tree.get("c", []) if c.get("k") != "context"]
    themes = [t for t in (m.get("themes") or []) if any(t == x[0] for x in THEMES)] or [OTHER[0]]
    return {
        "s": slug, "t": m["title"], "a": byline(m), "y": str(m.get("year", "") or ""),
        "th": themes, "k": m.get("kind", "book"),
        "r": tree["t"], "rl": tree.get("l", ""),
        "p": [[c["t"], 1 if c.get("k") == "join" else 0] for c in parts],
        "n": len(ideas), "d": max(d for _, _, d in ideas),
    }


def search_rows(m):
    """[id, title, line, depth] for every idea: the shelf's search.json, loaded only when someone searches."""
    return [[i, n.get("t", ""), n.get("l", ""), d] for n, i, d in walk_ids(m["tree"])]


def write_shelf(root):
    root = Path(root)
    maps, index = [], {}
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        f = d / "map.json" if (d / "map.json").exists() else d / "book.json"
        if f.exists() and (d / "index.html").exists():
            try:
                m = json.loads(f.read_text())
                maps.append(entry(d.name, m))
                index[d.name] = search_rows(m)
            except (ValueError, KeyError):
                continue  # a map being written right now; the next build picks it up
    data = json.dumps(maps, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    themes = json.dumps([list(t) for t in THEMES + [OTHER]], ensure_ascii=False)
    page = PAGE.replace("/*__MAPS__*/[]", data, 1).replace("/*__THEMES__*/[]", themes, 1)
    st = root / ".search.json.tmp"
    st.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    st.replace(root / "search.json")
    tmp = root / ".index.html.tmp"
    tmp.write_text(page)
    tmp.replace(root / "index.html")  # atomic, so a half-written shelf is never served
    return len(maps)


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Learning tiles</title>
<meta name="description" content="Books as zoomable maps of ideas. Start from one central idea and zoom into its fundamentals.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400;1,6..72,500&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{--paper:#f6f1e7;--sheet:#fffdf8;--ink:#22201c;--ink-2:#5b554b;--ink-3:#8c8478;--rule:#e3dacb;--accent:#b4532a;
  --shadow:0 1px 2px rgba(60,40,10,.06),0 8px 28px rgba(60,40,10,.07);--lift:0 2px 4px rgba(60,40,10,.06),0 18px 44px rgba(60,40,10,.13);
  --serif:"Newsreader",Georgia,serif;--sans:"Inter",system-ui,-apple-system,sans-serif;--dark:0}
@media (prefers-color-scheme: dark){:root{--paper:#191714;--sheet:#221f1b;--ink:#ede6da;--ink-2:#b7ad9e;--ink-3:#857c6f;--rule:#36312a;--accent:#e08a5f;
  --shadow:0 1px 2px rgba(0,0,0,.3),0 8px 28px rgba(0,0,0,.28);--lift:0 2px 4px rgba(0,0,0,.3),0 18px 44px rgba(0,0,0,.45);--dark:1}}
*{box-sizing:border-box}
html,body{margin:0}
body{background:var(--paper);color:var(--ink);font-family:var(--sans);font-size:16px;line-height:1.5;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit;cursor:pointer}
.wrap{max-width:1240px;margin:0 auto;padding:0 24px}

/* hero */
header{padding:72px 0 28px}
header h1{font-family:var(--serif);font-weight:500;font-size:clamp(44px,7vw,84px);line-height:.98;letter-spacing:-.02em;margin:0}
header h1 em{font-style:italic;color:var(--accent)}
header p{font-family:var(--serif);font-size:clamp(19px,2.2vw,23px);color:var(--ink-2);max-width:38ch;margin:18px 0 0;line-height:1.38}
.stats{display:flex;gap:28px;margin-top:28px;flex-wrap:wrap}
.stats div{display:flex;flex-direction:column}
.stats b{font-family:var(--serif);font-weight:500;font-size:30px;line-height:1}
.stats span{font-size:12px;color:var(--ink-3);letter-spacing:.06em;text-transform:uppercase;margin-top:6px}

/* controls */
.controls{position:sticky;top:0;z-index:10;background:color-mix(in srgb,var(--paper) 92%,transparent);backdrop-filter:blur(10px);padding:14px 0 12px;border-bottom:1px solid transparent}
.controls.stuck{border-bottom-color:var(--rule)}
.row{display:flex;gap:10px;align-items:center}
.search{flex:1;position:relative}
.search input{width:100%;font:inherit;font-size:16px;background:var(--sheet);color:var(--ink);border:1px solid var(--rule);border-radius:12px;padding:12px 44px 12px 42px;outline:none;transition:border-color .15s,box-shadow .15s}
.search input:focus{border-color:var(--ink-3);box-shadow:0 0 0 4px color-mix(in srgb,var(--ink) 6%,transparent)}
.search svg{position:absolute;left:14px;top:50%;transform:translateY(-50%);color:var(--ink-3)}
.search kbd{position:absolute;right:12px;top:50%;transform:translateY(-50%);font:500 12px var(--sans);color:var(--ink-3);border:1px solid var(--rule);border-radius:6px;padding:1px 7px}
.surprise{border:1px solid var(--rule);background:var(--sheet);border-radius:12px;padding:12px 16px;font-size:14px;font-weight:500;white-space:nowrap;transition:border-color .15s}
.surprise:hover{border-color:var(--ink-3)}
.chips{display:flex;gap:6px;margin-top:12px;overflow-x:auto;scrollbar-width:none;padding-bottom:2px}
.chips::-webkit-scrollbar{display:none}
.chip{display:inline-flex;align-items:center;gap:7px;border:1px solid var(--rule);background:transparent;border-radius:999px;padding:6px 12px;font-size:13px;color:var(--ink-2);white-space:nowrap;transition:all .15s}
.chip i{width:8px;height:8px;border-radius:50%;background:var(--c)}
.chip small{color:var(--ink-3);font-size:12px}
.chip:hover{border-color:var(--ink-3);color:var(--ink)}
.chip.on{background:var(--ink);border-color:var(--ink);color:var(--paper)}
.chip.on small{color:color-mix(in srgb,var(--paper) 65%,transparent)}

/* sections + grid */
main{padding:18px 0 120px}
section{margin-top:44px}
section h2{display:flex;align-items:baseline;gap:12px;font-family:var(--serif);font-weight:500;font-size:28px;margin:0 0 18px;letter-spacing:-.01em}
section h2 i{width:10px;height:10px;border-radius:50%;background:var(--c);flex:none;transform:translateY(-3px)}
section h2 small{font:500 12px var(--sans);color:var(--ink-3);letter-spacing:.06em;text-transform:uppercase}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:16px}

/* tile */
.tile{position:relative;display:flex;flex-direction:column;background:var(--sheet);border:1px solid var(--rule);border-radius:18px;box-shadow:var(--shadow);padding:22px 22px 18px;overflow:hidden;transition:transform .25s cubic-bezier(.2,.8,.2,1),box-shadow .25s,border-color .25s;animation:in .5s cubic-bezier(.2,.8,.2,1) both;animation-delay:calc(var(--i) * 18ms)}
@keyframes in{from{opacity:0;transform:translateY(10px)}}
.tile::before{content:"";position:absolute;inset:0 0 auto 0;height:4px;background:var(--c)}
.tile:hover,.tile:focus-visible{transform:translateY(-3px);box-shadow:var(--lift);border-color:color-mix(in srgb,var(--c) 45%,var(--rule));outline:none}
.tile .kind{font-size:11px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--c)}
.tile h3{font-family:var(--serif);font-weight:500;font-size:25px;line-height:1.08;letter-spacing:-.01em;margin:8px 0 4px;text-wrap:balance}
.tile .by{font-size:13px;color:var(--ink-3)}
.tile .root{position:relative;font-family:var(--serif);font-style:italic;font-size:19px;line-height:1.3;color:var(--ink);margin:18px 0 0;padding-left:14px;text-wrap:pretty}
.tile .root::before{content:"";position:absolute;left:0;top:4px;bottom:4px;width:2px;border-radius:2px;background:var(--c);opacity:.7}
.tile .rl{font-size:14px;color:var(--ink-2);margin:8px 0 0 14px;line-height:1.45;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.tile .parts{list-style:none;margin:18px 0 0;padding:14px 0 0;border-top:1px dashed var(--rule);display:grid;gap:7px}
.tile .parts li{transition:color .2s}
.tile:hover .parts li{color:var(--ink)}
.tile .parts li{display:flex;gap:9px;align-items:baseline;font-size:13.5px;line-height:1.35;color:var(--ink-2)}
.tile .parts li b{flex:none;width:7px;height:7px;border-radius:50%;background:var(--l);transform:translateY(-1px)}
.tile .parts li.j{color:var(--ink);font-weight:500}
.tile .parts li.j b{border-radius:2px;transform:translateY(-1px) rotate(45deg)}
.tile .foot{margin-top:auto;padding-top:18px;display:flex;align-items:center;gap:10px;font-size:12px;color:var(--ink-3)}
.tile .foot .meter{flex:1;height:3px;border-radius:2px;background:var(--rule);overflow:hidden}
.tile .foot .meter i{display:block;height:100%;width:var(--p);background:var(--c)}
.tile .foot .go{color:var(--ink-2);font-weight:500;opacity:0;transform:translateX(-4px);transition:all .2s}
.tile:hover .go{opacity:1;transform:none}
@media (hover:none){.tile .go{opacity:1;transform:none}}

/* search results */
#results{display:none}
.searching #results{display:block}
.searching #shelf{display:none}
.res-book{margin-top:28px}
.res-book h3{display:flex;align-items:baseline;gap:10px;font-family:var(--serif);font-weight:500;font-size:21px;margin:0 0 8px}
.res-book h3 i{width:8px;height:8px;border-radius:50%;background:var(--c);flex:none;transform:translateY(-2px)}
.res-book h3 small{font:13px var(--sans);color:var(--ink-3)}
.hit{display:block;background:var(--sheet);border:1px solid var(--rule);border-radius:12px;padding:12px 16px;margin-bottom:8px;transition:border-color .15s,transform .15s}
.hit:hover{border-color:var(--ink-3);transform:translateX(2px)}
.hit b{display:block;font-family:var(--serif);font-weight:500;font-size:18px;line-height:1.25}
.hit span{display:block;font-size:14px;color:var(--ink-2);margin-top:2px}
.hit mark{background:color-mix(in srgb,var(--accent) 22%,transparent);color:inherit;border-radius:3px;padding:0 1px}
.hit .lvl{font-size:11px;color:var(--ink-3);letter-spacing:.06em;text-transform:uppercase;margin-top:6px}
.empty{color:var(--ink-3);font-family:var(--serif);font-size:20px;padding:40px 0}

footer{border-top:1px solid var(--rule);padding:28px 0 48px;color:var(--ink-3);font-size:13px}
footer p{max-width:62ch;margin:0}
@media (max-width:640px){
  .wrap{padding:0 16px} header{padding:44px 0 18px} .stats{gap:20px} .stats b{font-size:24px}
  .surprise span{display:none} .search kbd{display:none}
  .grid{grid-template-columns:1fr} .tile{min-height:0}
  section h2{font-size:24px}
}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head>
<body>
<div class="wrap">
<header>
  <h1>Learning <em>tiles</em></h1>
  <p>Every book here is one idea. Open a tile and zoom in, one idea at a time, down to its fundamentals.</p>
  <div class="stats" id="stats"></div>
</header>
</div>
<div class="controls" id="controls"><div class="wrap">
  <div class="row">
    <label class="search"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      <input id="q" type="search" placeholder="Search every idea in every book" autocomplete="off" aria-label="Search ideas"><kbd>/</kbd></label>
    <button class="surprise" id="surprise" title="Open a random idea">&#x2726; <span>Surprise me</span></button>
  </div>
  <div class="chips" id="chips"></div>
</div></div>
<div class="wrap">
<main>
  <div id="shelf"></div>
  <div id="results"></div>
</main>
<footer><p>Each map is built by reading the whole source. Every quote is checked word for word against the text; everything else is a plain-language retelling. Your progress is kept in this browser only.</p></footer>
</div>
<script>
const MAPS = /*__MAPS__*/[];
const THEMES = /*__THEMES__*/[];
const dark = matchMedia("(prefers-color-scheme: dark)").matches;
const colour = name => { const t = THEMES.find(x => x[0] === name) || THEMES[THEMES.length - 1]; return dark ? t[2] : t[1]; };
const LINES = dark ? ["#e8875a","#6aa7d6","#b391d1","#66c2b9","#e07e9c"] : ["#c0582c","#2f6f9f","#7a4f9a","#2f8a83","#b5476b"];
const JOIN = dark ? "#d9b04a" : "#b38a1e";
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt = n => n.toLocaleString("en");
const $ = s => document.querySelector(s);

function opened(m) {
  try { return Object.keys(JSON.parse(localStorage.getItem("concept-branch-" + m.s)) || {}).length; } catch (e) { return 0; }
}

/* stats */
const total = MAPS.reduce((a, m) => a + m.n, 0);
const authors = new Set(MAPS.map(m => m.a)).size;
const read = MAPS.reduce((a, m) => a + Math.min(opened(m), m.n), 0);
$("#stats").innerHTML = [[MAPS.length, MAPS.length === 1 ? "tile" : "tiles"], [fmt(total), "ideas"], [authors, "authors"]]
  .concat(read ? [[fmt(read), "ideas opened"]] : [])
  .map(([b, s]) => `<div><b>${b}</b><span>${s}</span></div>`).join("");

/* themes present, in list order */
const present = THEMES.map(t => t[0]).filter(t => MAPS.some(m => m.th[0] === t));
let theme = new URLSearchParams(location.search).get("theme") || "";
function chips() {
  $("#chips").innerHTML = `<button class="chip ${theme ? "" : "on"}" data-t="">All <small>${MAPS.length}</small></button>` +
    present.map(t => `<button class="chip ${theme === t ? "on" : ""}" data-t="${esc(t)}" style="--c:${colour(t)}"><i></i>${esc(t)} <small>${MAPS.filter(m => m.th.includes(t)).length}</small></button>`).join("");
}
$("#chips").addEventListener("click", e => {
  const b = e.target.closest(".chip"); if (!b) return;
  theme = b.dataset.t; chips(); shelf();
  history.replaceState(null, "", theme ? "?theme=" + encodeURIComponent(theme) : location.pathname);
  if ($("#q").value) { $("#q").value = ""; search(); }
});

const KINDS = { book: "Book", paper: "Paper", article: "Essay", talk: "Talk", notes: "Notes", several: "Several sources" };
const label = m => { const here = theme || m.th[0], other = m.th.find(t => t !== here); return (KINDS[m.k] || "Book") + (other ? ", also " + other : ""); };
function tile(m, i) {
  const c = colour(m.th[0]), o = Math.min(opened(m), m.n), p = Math.round(100 * o / m.n);
  let li = 0;
  const parts = m.p.map(([t, j]) => `<li class="${j ? "j" : ""}" style="--l:${j ? JOIN : LINES[li++ % 5]}"><b></b>${esc(t)}</li>`).join("");
  return `<a class="tile" href="${m.s}/" style="--c:${c};--i:${i}">
    <span class="kind">${esc(label(m))}</span>
    <h3>${esc(m.t)}</h3>
    <span class="by">${esc(m.a)}${m.y ? ", " + esc(m.y) : ""}</span>
    <p class="root">${esc(m.r)}</p>
    ${m.rl ? `<p class="rl">${esc(m.rl)}</p>` : ""}
    <ul class="parts" aria-label="Fundamentals">${parts}</ul>
    <div class="foot"><span>${fmt(m.n)} ideas, ${m.d} deep</span>${o ? `<span class="meter" title="${o} of ${m.n} opened" style="--p:${p}%"><i></i></span><span>${p}%</span>` : `<span style="flex:1"></span>`}<span class="go">Open &rarr;</span></div>
  </a>`;
}

function shelf() {
  const list = MAPS.filter(m => !theme || m.th.includes(theme));
  const groups = theme ? [theme] : present;
  let i = 0;
  $("#shelf").innerHTML = groups.map(t => {
    const ms = list.filter(m => theme ? true : m.th[0] === t).sort((a, b) => a.t.localeCompare(b.t));
    if (!ms.length) return "";
    return `<section style="--c:${colour(t)}"><h2><i></i>${esc(t)} <small>${ms.length} ${ms.length === 1 ? "tile" : "tiles"}</small></h2>
      <div class="grid">${ms.map(m => tile(m, i++)).join("")}</div></section>`;
  }).join("");
}

/* search every idea */
const norm = s => s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
/* every idea's title and line live in search.json, fetched the first time someone searches,
   so the shelf itself stays small however many books there are */
let INDEX = MAPS.map(m => ({ m, id: "", t: m.t, l: m.a, d: -1, h: norm(m.t + " " + m.a), ht: norm(m.t) })), IDS = null, loading = null;
function loadIndex() {
  return loading || (loading = fetch("search.json").then(r => r.json()).then(all => {
    IDS = all;
    INDEX = INDEX.concat(MAPS.flatMap(m => (all[m.s] || []).map(([id, t, l, d]) => ({ m, id, t, l, d, h: norm(t + " " + l), ht: norm(t) }))));
    if ($("#q").value.trim()) search();
  }).catch(() => {}));
}
$("#q").addEventListener("focus", loadIndex);
const mark = (s, words) => { let h = esc(s); words.forEach(w => { if (w.length > 1) h = h.replace(new RegExp("(" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig"), "<mark>$1</mark>"); }); return h; };
function search() {
  const q = norm($("#q").value.trim());
  document.body.classList.toggle("searching", !!q);
  if (!q) return;
  const words = q.split(/\s+/).filter(Boolean);
  const hits = INDEX.filter(x => (!theme || x.m.th.includes(theme)) && words.every(w => x.h.includes(w)))
    .map(x => ({ ...x, score: words.filter(w => x.ht.includes(w)).length * 3 - x.d * 0.2 + (x.d < 0 ? 10 : 0) }))
    .sort((a, b) => b.score - a.score);
  if (!hits.length) { $("#results").innerHTML = `<p class="empty">No idea matches “${esc($("#q").value)}” yet.</p>`; return; }
  const by = new Map();
  hits.forEach(h => { if (!by.has(h.m)) by.set(h.m, []); by.get(h.m).push(h); });
  $("#results").innerHTML = `<p style="color:var(--ink-3);font-size:14px;margin:8px 0 0">${hits.length} ${hits.length === 1 ? "idea" : "ideas"} in ${by.size} ${by.size === 1 ? "book" : "books"}</p>` +
    [...by].slice(0, 30).map(([m, hs]) => `<div class="res-book" style="--c:${colour(m.th[0])}"><h3><i></i><a href="${m.s}/">${esc(m.t)}</a> <small>${esc(m.a)}</small></h3>` +
      hs.slice(0, 6).map(h => `<a class="hit" href="${m.s}/${h.id ? "#" + h.id : ""}"><b>${mark(h.t, words)}</b>${h.l ? `<span>${mark(h.l, words)}</span>` : ""}<div class="lvl">${h.d < 0 ? "The whole book" : h.d === 0 ? "Central idea" : "Level " + h.d}</div></a>`).join("") +
      (hs.length > 6 ? `<p style="color:var(--ink-3);font-size:13px;margin:4px 0 0">and ${hs.length - 6} more in this book</p>` : "") + `</div>`).join("");
}
let timer;
$("#q").addEventListener("input", () => { loadIndex(); clearTimeout(timer); timer = setTimeout(search, 80); });
addEventListener("keydown", e => {
  if (e.key === "/" && document.activeElement !== $("#q")) { e.preventDefault(); $("#q").focus(); }
  if (e.key === "Escape" && document.activeElement === $("#q")) { $("#q").value = ""; search(); $("#q").blur(); }
});
$("#surprise").addEventListener("click", () => {
  const pool = MAPS.filter(m => !theme || m.th.includes(theme)); if (!pool.length) return;
  const m = pool[Math.floor(Math.random() * pool.length)];
  loadIndex().then(() => { const xs = (IDS && IDS[m.s]) || []; const x = xs[1 + Math.floor(Math.random() * Math.max(xs.length - 1, 0))] || xs[0];
    location.href = m.s + "/" + (x ? "#" + x[0] : ""); });
});
const ctl = $("#controls");
new IntersectionObserver(([e]) => ctl.classList.toggle("stuck", e.intersectionRatio < 1), { threshold: [1], rootMargin: "-1px 0px 0px 0px" }).observe(ctl);
addEventListener("pageshow", e => { if (e.persisted) location.reload(); });  // fresh progress after coming back from a map

chips(); shelf();
</script>
</body></html>
"""

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"shelf: {write_shelf(sys.argv[1])} map(s) in {Path(sys.argv[1]) / 'index.html'}")
