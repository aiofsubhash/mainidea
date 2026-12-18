#!/usr/bin/env python3
"""Put the concept map pages online on Cloudflare, without the Ask AI key.

    python3 publish.py MAPS_DIR --name NAME [--stage SCRATCH_DIR]

MAPS_DIR is maps (the shelf plus one folder per map). NAME becomes the
address: https://NAME.<account>.workers.dev  (use the map's slug, e.g. human-scale-development).

Only index.html files and each map's img/ pictures are copied, so .ask-key.js (the secret) never goes up and Ask AI
simply hides itself online. Needs Node (npx) and a Cloudflare login: if `npx wrangler whoami`
says you're not logged in, the person must run `npx wrangler login` themselves.
"""
import argparse, datetime, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("maps_dir")
    ap.add_argument("--name", required=True)
    ap.add_argument("--stage", help="empty scratch folder to stage the upload in (default: a temp folder)")
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", a.name):
        sys.exit("--name must be lowercase letters, digits and dashes")
    src = Path(a.maps_dir)
    stage = Path(a.stage) if a.stage else Path(tempfile.mkdtemp(prefix="concept-branch-publish-"))
    pub = stage / "public"
    if pub.exists():
        shutil.rmtree(pub)
    pub.mkdir(parents=True)

    pages = [p for p in src.rglob("index.html") if ".ask-key" not in p.name]
    pics = [p for p in src.glob("*/img/*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg")]
    for p in pages + pics:
        dest = pub / p.relative_to(src)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dest)
    leaked = [p for p in pub.rglob("*") if p.is_file() and re.search(rb"sk-ant-[A-Za-z0-9]", p.read_bytes())]
    if leaked:
        sys.exit(f"refusing to publish: a key is inside {leaked}")

    (stage / "wrangler.jsonc").write_text(json.dumps({
        "name": a.name,
        "compatibility_date": datetime.date.today().isoformat(),
        "assets": {"directory": "public"},
    }, indent=2))
    print(f"uploading {len(pages)} page(s) from {pub}")
    r = subprocess.run(["npx", "-y", "wrangler@4", "deploy"], cwd=stage, capture_output=True, text=True)
    out = r.stdout + r.stderr
    urls = re.findall(r"https://[\w.-]+\.workers\.dev", out)
    if r.returncode or not urls:
        print(out[-3000:])
        sys.exit("deploy failed (see above). If it says you're not logged in, ask the person to run: npx wrangler login")
    for p in sorted(pages):
        rel = p.relative_to(src).parent.as_posix()
        print("live:", urls[0] + ("/" + rel + "/" if rel != "." else "/"))


if __name__ == "__main__":
    main()
