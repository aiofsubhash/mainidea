#!/usr/bin/env python3
"""Enrich built concept maps through the Claude API, under the same spending cap as api_branch.py.

  pictures: pull the figures out of the book (EPUB images, PDF images or whole PDF pages), show them
            to the model with the text around each one, and attach the ones that really illustrate an
            idea, with a caption. They show on the page under the idea's "Picture" tab.
  world:    add well-known real-world examples from outside the book (named products, studies,
            companies, events). They show under "In the world", marked "Beyond the book".

    python api_enrich.py pictures --slug SLUG --book FILE --src DIR --maps maps [--max 14] [--pages]
    python api_enrich.py world    --slug SLUG --src DIR --maps maps
    python api_enrich.py --batch jobs.json --maps maps --workers 3     (jobs: [{"do": "pictures"|"world", ...}])

--pages renders whole PDF pages instead of pulling embedded images (for scanned or drawn books).
--src is the get_text.py folder for the book (its plain.txt is used to recheck quotes on rebuild).
"""
import argparse, base64, html, json, re, shutil, subprocess, sys, tempfile, threading, time, traceback, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

import anthropic

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from api_branch import MODELS, Ledger, OverBudget, cost_of, load_key, parse_json, fix_dashes  # noqa: E402
from shelf import walk_ids  # noqa: E402

MODEL = MODELS["opus"]
BATCH = 24          # images per request
MIN_BYTES = 12000   # skip icons, rules and ornaments
MAX_SIDE = 900


# ---------------------------------------------------------------- calling the model

def call(client, ledger, slug, what, system, content, max_tokens=24000):
    """One request; if the reply's JSON is broken, ask once more (the second try usually parses)."""
    try:
        return _call(client, ledger, slug, what, system, content, max_tokens)
    except ValueError:
        res, cost = _call(client, ledger, slug, what + " (retry)", system, content, max_tokens)
        return res, cost


def _call(client, ledger, slug, what, system, content, max_tokens):
    n_in = client.messages.count_tokens(model=MODEL[0], system=system, messages=[{"role": "user", "content": content}]).input_tokens
    worst = n_in * MODEL[1] / 1e6 + max_tokens * MODEL[2] / 1e6
    if not ledger.reserve(worst):
        raise OverBudget(f"{slug} {what}: next call could pass the ${ledger.limit:.0f} limit")
    try:
        with client.beta.messages.stream(
            model=MODEL[0], max_tokens=max_tokens, system=system,
            messages=[{"role": "user", "content": content}],
            thinking={"type": "adaptive"}, output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        ) as s:
            resp = s.get_final_message()
    except Exception:
        ledger.settle(worst, 0.0, {"slug": slug, "do": what, "error": True})
        raise
    cost = cost_of(resp.usage, MODEL)
    ledger.settle(worst, cost, {"slug": slug, "do": what, "model": resp.model, "in": resp.usage.input_tokens,
                                "out": resp.usage.output_tokens, "stop": resp.stop_reason})
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"refused ({getattr(resp.stop_details, 'category', None)})")
    return parse_json("".join(b.text for b in resp.content if b.type == "text")), cost


def outline(m):
    """Every idea with the id the page uses for it, so the model can point at one."""
    lines = []
    for n, i, d in walk_ids(m["tree"]):
        kind = " [+1 join]" if n.get("k") == "join" else " [where it came from]" if n.get("k") == "context" else ""
        lines.append(f"{'  ' * d}- id={i}{kind}: {n['t']}. {n.get('l', '')}")
    return "\n".join(lines)


def node_by_id(m):
    return {i: n for n, i, _ in walk_ids(m["tree"])}


# ---------------------------------------------------------------- pulling the pictures out

def to_jpeg(src, dest):
    """Downscale with macOS sips, or Pillow elsewhere (pip install pillow). Returns (width, height) or None."""
    if not shutil.which("sips"):
        try:
            from PIL import Image
            im = Image.open(src).convert("RGB")
            im.thumbnail((MAX_SIDE, MAX_SIDE))
            im.save(dest, "JPEG", quality=72)
            return im.size
        except Exception:
            return None
    r = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "72", "-Z", str(MAX_SIDE), str(src), "--out", str(dest)],
                       capture_output=True, text=True)
    if r.returncode or not dest.exists():
        return None
    q = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(dest)], capture_output=True, text=True).stdout
    w = re.search(r"pixelWidth: (\d+)", q); h = re.search(r"pixelHeight: (\d+)", q)
    return (int(w.group(1)), int(h.group(1))) if w and h else None


def strip(s):
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def epub_images(book, work):
    """Images in reading order, each with ~500 characters of the text around it."""
    out, seen = [], set()
    with zipfile.ZipFile(book) as z:
        names = set(z.namelist())
        opf = next((n for n in names if n.endswith(".opf")), None)
        order = []
        if opf:
            o = z.read(opf).decode("utf-8", "ignore")
            man = {}
            for tag in re.findall(r"<(?:\w+:)?item\b[^>]*>", o):
                i = re.search(r'\sid\s*=\s*["\']([^"\']+)', tag); h = re.search(r'\shref\s*=\s*["\']([^"\']+)', tag)
                if i and h:
                    man[i.group(1)] = __import__("urllib.parse").parse.unquote(h.group(1))
            base = opf.rsplit("/", 1)[0] + "/" if "/" in opf else ""
            order = [base + man[i] for i in re.findall(r'<(?:\w+:)?itemref\b[^>]*idref\s*=\s*["\']([^"\']+)', o) if i in man]
        order = [n for n in order if n in names] or sorted(n for n in names if re.search(r"\.x?html?$", n))
        for sec, doc in enumerate(order, 1):
            raw = z.read(doc).decode("utf-8", "ignore")
            for mm in re.finditer(r'<(?:img|image)\b[^>]*?(?:src|xlink:href)\s*=\s*["\']([^"\']+)', raw, re.I):
                ref = __import__("urllib.parse").parse.unquote(mm.group(1))
                path = str(PurePosixPath(doc).parent / ref)
                parts = []
                for p in path.split("/"):
                    if p == "..":
                        parts and parts.pop()
                    elif p not in (".", ""):
                        parts.append(p)
                path = "/".join(parts)
                if path not in names or path in seen or z.getinfo(path).file_size < MIN_BYTES:
                    continue
                seen.add(path)
                around = strip(raw[max(0, mm.start() - 2500): mm.start()])[-350:] + " [PICTURE] " + strip(raw[mm.end(): mm.end() + 2500])[:350]
                raw_out = work / f"raw{len(out):04d}{Path(path).suffix.lower()}"
                raw_out.write_bytes(z.read(path))
                out.append({"file": raw_out, "where": f"section {sec}", "text": around})
    return out


def pdf_images(book, work, pages):
    out = []
    if pages:   # render every page (scanned or hand-drawn books)
        subprocess.run(["pdftoppm", "-r", "80", "-jpeg", str(book), str(work / "pg")], check=True)
        files = sorted(work.glob("pg-*.jpg"))
        for f in files:
            n = int(re.search(r"-(\d+)\.jpg$", f.name).group(1))
            out.append({"file": f, "where": f"page {n}", "text": ""})
        return out
    subprocess.run(["pdfimages", "-p", "-png", str(book), str(work / "im")], check=True)
    for f in sorted(work.glob("im-*.png")):
        if f.stat().st_size < MIN_BYTES:
            continue
        pg = int(f.name.split("-")[1])
        t = subprocess.run(["pdftotext", "-f", str(pg), "-l", str(pg), str(book), "-"], capture_output=True, text=True).stdout
        out.append({"file": f, "where": f"page {pg}", "text": re.sub(r"\s+", " ", t)[:700]})
    return out


# ---------------------------------------------------------------- pictures

PIC_SYSTEM = """You attach pictures from a book to the ideas of its concept map. You get the map (every idea with its id) and a numbered set of pictures from the book, each with where it sits and the text around it.

Pick only pictures that genuinely help a reader grasp one specific idea: a diagram, chart, figure, illustration, photograph, comic panel or worked example the idea is about. Skip covers, logos, author photos, decorations, blank or unreadable images, and pictures that would only be loosely related. Each idea gets at most one picture; prefer the idea the picture is most directly about, at any depth.

For each pick write a caption in one or two plain sentences that says what the picture shows and how it connects to the idea (never use the em dash or the middle dot), and short alt text. Reply with one JSON object in a ```json block: {"picks": [{"pic": "P7", "idea": "<id>", "cap": "...", "alt": "..."}]}. An empty list is fine."""


def pictures(client, ledger, slug, book, src, maps, max_pics=14, pages=False, log=print):
    mdir = Path(maps) / slug
    m = json.loads((mdir / "map.json").read_text())
    ids = node_by_id(m)
    work = Path(tempfile.mkdtemp(prefix=f"pics-{slug}-"))
    try:
        book = Path(book)
        cands = epub_images(book, work) if book.suffix.lower() == ".epub" else pdf_images(book, work, pages)
        good = []
        for i, c in enumerate(cands):
            j = work / f"c{i:04d}.jpg"
            wh = to_jpeg(c["file"], j)
            if wh and min(wh) >= 160:
                good.append({**c, "jpg": j, "pid": f"P{len(good) + 1}"})
        log(f"{slug}: {len(good)} candidate pictures")
        if not good:
            return {"slug": slug, "do": "pictures", "added": 0}
        out_line = {"type": "text", "text": f"<map title=\"{m['title']}\">\n{outline(m)}\n</map>", "cache_control": {"type": "ephemeral"}}
        picks, spent = [], 0.0
        for k in range(0, len(good), BATCH):
            chunk = good[k:k + BATCH]
            content = [out_line, {"type": "text", "text": f"Pictures {chunk[0]['pid']} to {chunk[-1]['pid']} of {len(good)}:"}]
            for g in chunk:
                content.append({"type": "text", "text": f"{g['pid']} ({g['where']}). Text around it: {g['text'] or '(none, the picture is a whole page)'}"})
                content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                            "data": base64.b64encode(g["jpg"].read_bytes()).decode()}})
            res, c = call(client, ledger, slug, "pictures", PIC_SYSTEM, content, max_tokens=16000)
            spent += c
            picks += [p for p in res.get("picks", []) if p.get("idea") in ids and p.get("pic")]
        # one picture per idea, and at most max_pics in all, in reading order
        by_pid = {g["pid"]: g for g in good}
        used, chosen = set(), []
        for p in picks:
            if p["idea"] in used or p["pic"] not in by_pid:
                continue
            used.add(p["idea"]); chosen.append(p)
        chosen = chosen[:max_pics]
        img = mdir / "img"
        if img.exists():
            shutil.rmtree(img)
        img.mkdir()
        for n in ids.values():
            n.pop("img", None)
        for i, p in enumerate(chosen, 1):
            g = by_pid[p["pic"]]
            name = f"{i:02d}.jpg"
            shutil.copyfile(g["jpg"], img / name)
            loc = g["where"]
            ids[p["idea"]]["img"] = {"src": f"img/{name}", "cap": p.get("cap", ""), "alt": p.get("alt", ""),
                                     "p": int(loc.split()[1]) if loc.startswith("page") else loc}
        fix_dashes(m)
        (mdir / "map.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
        rebuild(mdir, src)
        return {"slug": slug, "do": "pictures", "candidates": len(good), "added": len(chosen), "usd": round(spent, 2)}
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------- in the world

WORLD_SYSTEM = """You add real-world examples to the concept map of a book. The reader has the book's own ideas; what they want now is to see each idea at work in the world outside the book.

For the ideas where it helps most (aim for roughly a third to a half of them, mostly the concrete ones lower in the tree, never the "where it came from" ideas), give one or two examples. Each example:
- names something real and well known that the reader could look up: a product, interface, company, campaign, study, experiment, event or public figure, with the year when it matters
- says in one or two plain sentences how it shows the idea
- is something you are confident is true. If you aren't sure of a detail, leave the detail out or pick another example. Never invent studies, numbers or quotes.
- isn't already the example the book itself gives for that idea
Never use the em dash or the middle dot. Don't add links.

Reply with one JSON object in a ```json block: {"items": [{"idea": "<id>", "w": [{"t": "the example", "label": "short name of what it is, e.g. Amazon 1-Click (1999)"}]}]}."""


def world(client, ledger, slug, src, maps, log=print):
    mdir = Path(maps) / slug
    m = json.loads((mdir / "map.json").read_text())
    ids = node_by_id(m)
    detail = []
    for n, i, d in walk_ids(m["tree"]):
        detail.append(f"{'  ' * d}- id={i}: {n['t']}. {n.get('l', '')}" + (f" (book's example: {n['e']})" if n.get("e") else ""))
    content = [{"type": "text", "text": f"Book: {m['title']} by {m.get('author', '')}.\n\nThe map:\n" + "\n".join(detail)}]
    res, cost = call(client, ledger, slug, "world", WORLD_SYSTEM, content, max_tokens=32000)
    added = 0
    for n in ids.values():
        n.pop("w", None)
    for it in res.get("items", []):
        n = ids.get(it.get("idea"))
        ws = [w for w in it.get("w", []) if w.get("t")][:2]
        if n is not None and ws and n.get("k") != "context":
            n["w"] = ws
            added += 1
    fix_dashes(m)
    for n in ids.values():   # fix_dashes does not reach these
        for w in n.get("w", []):
            for k in ("t", "label"):
                if w.get(k):
                    w[k] = re.sub(r"\s*[\u2014\u00b7]\s*", ", ", w[k])
    (mdir / "map.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
    rebuild(mdir, src)
    return {"slug": slug, "do": "world", "ideas_with_examples": added, "usd": round(cost, 2)}


def rebuild(mdir, src):
    args = [sys.executable, str(HERE / "build.py"), str(mdir / "map.json"), "--out", str(mdir)]
    if src and (Path(src) / "plain.txt").exists():
        args += ["--source", str(Path(src) / "plain.txt")]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("rebuild failed: " + (r.stdout + r.stderr)[-600:])


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", nargs="?", choices=["pictures", "world"])
    ap.add_argument("--slug"); ap.add_argument("--book"); ap.add_argument("--src")
    ap.add_argument("--maps", required=True)
    ap.add_argument("--max", type=int, default=14)
    ap.add_argument("--pages", action="store_true")
    ap.add_argument("--batch"); ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--limit", type=float, default=100.0)
    ap.add_argument("--report")
    a = ap.parse_args()
    root = HERE.parent.parent
    client = anthropic.Anthropic(api_key=load_key(root), max_retries=4, timeout=anthropic.Timeout(600, connect=30))
    ledger = Ledger(root / ".spend.json", a.limit)
    lock = threading.Lock()

    def log(s):
        with lock:
            print(time.strftime("%H:%M:%S"), s, flush=True)

    jobs = json.loads(Path(a.batch).read_text()) if a.batch else [{"do": a.do, "slug": a.slug, "book": a.book, "src": a.src, "pages": a.pages, "max": a.max}]
    stop = threading.Event()

    def run(j):
        if stop.is_set():
            return {**j, "ok": False, "problems": "skipped: budget reached"}
        try:
            if j["do"] == "pictures":
                r = pictures(client, ledger, j["slug"], j["book"], j.get("src"), a.maps, j.get("max", a.max), j.get("pages", False), log)
            else:
                r = world(client, ledger, j["slug"], j.get("src"), a.maps, log)
            log(f"{j['slug']} {j['do']}: {r}  (total ${ledger.spent:.2f} of ${a.limit:.0f})")
            return {**r, "ok": True}
        except OverBudget as e:
            stop.set(); log(f"STOP: {e}")
            return {**j, "ok": False, "problems": str(e)}
        except Exception as e:
            log(f"{j['slug']} {j['do']}: failed: {e!r}")
            return {**j, "ok": False, "problems": repr(e), "trace": traceback.format_exc()[-1200:]}

    with ThreadPoolExecutor(a.workers) as ex:
        results = list(ex.map(run, jobs))
    if a.report:
        Path(a.report).write_text(json.dumps(results, ensure_ascii=False, indent=1, default=str))
    log(f"done: {sum(r['ok'] for r in results)}/{len(results)} jobs; spent ${ledger.spent:.2f} of ${a.limit:.0f}")


if __name__ == "__main__":
    main()
