#!/usr/bin/env python3
"""Build a zoomable concept map (a branch tree of ideas) from a map.json.

    python3 build.py MAP_JSON --out maps/<slug> [--source TEXT ...] [--key-from FILE]

- MAP_JSON is the tree. An old zoom-book book.json works too: the shape is the same.
- Checks the tree's shape: every idea with parts has 2+ parts and exactly one +1 join, listed last,
  and at most one context child.
- With --source (the source as plain text, e.g. plain.txt from get_text.py), checks every quote
  word for word. Repeat --source once per source when the map draws on several.
  Leave --source out to skip the quote check (the build says so).
- Writes DIR/index.html, copies the tree to DIR/map.json (unless it already lives in DIR),
  then writes a shelf page at DIR/../index.html listing every map.
- With --key-from (a .properties or .env file holding an Anthropic key), writes DIR/../.ask-key.js
  for the Ask AI button. Keep that file out of git and out of zips; it holds a secret.

Exits non-zero if the shape is wrong or a quote isn't found, so you can fix and rerun.
"""
import argparse, html, json, re, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def walk(node, path=()):
    yield node, path
    for ch in node.get("c", []):
        yield from walk(ch, path + (node.get("t", "?"),))


def check_shape(m):
    """Returns (errors, warnings, idea_count)."""
    errs, warns = [], []
    for k in ("slug", "title", "tree"):
        if not m.get(k):
            errs.append(f"map is missing '{k}'")
    if errs:
        return errs, warns, 0
    if not m.get("author") and not m.get("sources"):
        warns.append("no 'author' (or 'sources'); fine for your own notes, but name the source if there is one")
    if not re.fullmatch(r"[a-z0-9-]+", m["slug"]):
        errs.append("slug must be lowercase letters, digits and dashes")
    count = 0
    for n, path in walk(m["tree"]):
        count += 1
        where = " > ".join(path + (n.get("t", "?"),))
        if not n.get("t") or not n.get("l"):
            errs.append(f"{where}: every idea needs 't' (title) and 'l' (one line)")
        if n.get("q") and not n.get("p"):
            warns.append(f"{where}: quote has no page or place 'p'")
        kids = [c for c in n.get("c", []) if c.get("k") != "context"]
        ctx = [c for c in n.get("c", []) if c.get("k") == "context"]
        if len(ctx) > 1:
            errs.append(f"{where}: at most one 'context' (where it came from) per idea")
        if not kids:
            continue
        joins = [c for c in kids if c.get("k") == "join"]
        if len(joins) != 1:
            errs.append(f"{where}: needs exactly one +1 join among its parts (has {len(joins)})")
        elif kids[-1].get("k") != "join":
            errs.append(f"{where}: the +1 join must be the last part")
        parts = len(kids) - len(joins)
        if parts < 2:
            errs.append(f"{where}: needs at least 2 parts besides the +1 join")
        if parts > 9:
            warns.append(f"{where}: {parts} parts is a lot; consider grouping")
        if len(n.get("t", "")) > 70:
            warns.append(f"{where}: title is long ({len(n['t'])} chars)")
    return errs, warns, count


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"-\s*\n\s*", "", s)             # words hyphenated across lines
    return re.sub(r"[^a-z0-9]", "", s.lower())  # compare letters and digits only


def check_quotes(m, source_text):
    T = norm(source_text)
    misses = []
    for n, path in walk(m["tree"]):
        q = n.get("q")
        if not q:
            continue
        for part in (p.strip(" .") for p in q.split("…")):
            if part and norm(part) not in T:
                misses.append((" > ".join(path + (n["t"],)), part))
    return misses


def count_quotes(m):
    return sum(1 for n, _ in walk(m["tree"]) if n.get("q"))


def read_key(path, names=("ANTHROPIC_API_KEY", "ASSISTANT_API_KEY", "APIKEY")):
    vals = {}
    for line in Path(path).read_text().splitlines():
        mm = re.match(r"\s*([A-Za-z_][A-Za-z0-9_.]*)\s*[=:]\s*(.*)", line)
        if mm:
            vals[mm.group(1)] = mm.group(2).strip().strip('"').strip("'")
    for n in names:
        if vals.get(n, "").startswith("sk-ant-"):
            return vals[n]
    return None


def byline(m):
    if m.get("author"):
        return m["author"]
    return "; ".join(s.get("label", "") for s in m.get("sources", []) if s.get("label"))


def write_shelf(root):
    maps = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        f = d / "map.json" if (d / "map.json").exists() else d / "book.json"
        if f.exists() and (d / "index.html").exists():
            maps.append((d.name, json.loads(f.read_text())))
    items = "\n".join(
        f'<a class="b" href="{d}/index.html"><b>{html.escape(m["title"])}</b><span>{html.escape(byline(m))}</span>'
        f'<i>{html.escape(m["tree"]["t"])}</i></a>' for d, m in maps)
    (root / "index.html").write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Concept maps</title>
<link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&family=Inter:wght@400;500&display=swap" rel="stylesheet">
<style>
:root{{--paper:#f6f1e7;--sheet:#fffdf8;--ink:#22201c;--ink-2:#5b554b;--ink-3:#8c8478;--rule:#e3dacb}}
@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{--paper:#191714;--sheet:#221f1b;--ink:#ede6da;--ink-2:#b7ad9e;--ink-3:#857c6f;--rule:#36312a}}}}
:root[data-theme="dark"]{{--paper:#191714;--sheet:#221f1b;--ink:#ede6da;--ink-2:#b7ad9e;--ink-3:#857c6f;--rule:#36312a}}
body{{margin:0;background:var(--paper);color:var(--ink);font-family:Inter,system-ui,sans-serif}}
main{{max-width:760px;margin:0 auto;padding:48px 16px}}
h1{{font-family:Newsreader,Georgia,serif;font-weight:500;font-size:34px;margin:0 0 24px}}
.b{{display:flex;flex-direction:column;gap:2px;text-decoration:none;color:inherit;background:var(--sheet);border:1px solid var(--rule);border-radius:14px;padding:18px 20px;margin-bottom:12px}}
.b:hover{{border-color:var(--ink-3)}}
.b b{{font-family:Newsreader,Georgia,serif;font-weight:500;font-size:22px}}
.b span{{font-size:13px;color:var(--ink-3)}}
.b i{{font-family:Newsreader,Georgia,serif;color:var(--ink-2);margin-top:8px}}
</style></head><body><main><h1>Concept maps</h1>
{items}
</main></body></html>
""")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map", help="map.json (or an old book.json)")
    ap.add_argument("--out", required=True, help="folder for this map, e.g. maps/<slug>")
    ap.add_argument("--source", action="append", default=[],
                    help="a source as plain text, to check quotes; repeat for several sources")
    ap.add_argument("--key-from", help="properties/.env file with an Anthropic key, for Ask AI")
    a = ap.parse_args()

    m = json.loads(Path(a.map).read_text())
    errs, warns, count = check_shape(m)
    for w in warns:
        print("warn:", w)
    if errs:
        for e in errs:
            print("error:", e)
        sys.exit(1)

    if a.source:
        text = "\n".join(Path(s).read_text(errors="ignore") for s in a.source)
        misses = check_quotes(m, text)
        for where, part in misses:
            print(f"quote not found: {where}\n    {part[:160]}")
        if misses:
            print(f"{len(misses)} quote(s) not found word for word. Fix them (or drop them) and rerun.")
            sys.exit(1)
        print("quotes: all found word for word")
    elif count_quotes(m):
        print(f"quotes: not checked ({count_quotes(m)} quote(s)); pass --source plain.txt to check them")

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    data = json.dumps(m, ensure_ascii=False).replace("</", "<\\/")
    page = (HERE / "template.html").read_text().replace("/*__BOOK__*/null", data, 1)
    (out / "index.html").write_text(page)
    if Path(a.map).resolve().parent != out.resolve():
        shutil.copyfile(a.map, out / "map.json")
    write_shelf(out.parent)

    if a.key_from:
        key = read_key(a.key_from)
        if not key:
            print("warn: no Anthropic key (sk-ant-...) found in", a.key_from, "so Ask AI stays off")
        else:
            (out.parent / ".ask-key.js").write_text(f"window.ASK_KEY = {json.dumps(key)};\n")
            print("Ask AI: key written to", out.parent / ".ask-key.js", "(keep it out of git)")

    print(f"built {out / 'index.html'} ({count} ideas)")


if __name__ == "__main__":
    main()
