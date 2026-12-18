#!/usr/bin/env python3
"""Turn a source (URL or local file) into plain text, ready for concept-branch.

    python3 get_text.py SOURCE --out SCRATCH_DIR

SOURCE is a URL or a local path to a PDF, EPUB, HTML page, Markdown or text file:
a book, paper, article, talk transcript or notes. For several sources, run it once per
source, each into its own folder.
Writes into SCRATCH_DIR (a fresh, empty folder):
  original.<ext>   the downloaded or copied source
  source.txt       layout text with page breaks marked "=== page N ===" (read this)
  plain.txt        flowing text (pass this to build.py --source to check quotes)
and prints the page count and word count. Exits non-zero if no text came out
(for example a scanned PDF with no text layer): tell the person, don't guess.
"""
import argparse, html, re, shutil, subprocess, sys, urllib.parse, urllib.request, zipfile
from pathlib import Path


def fetch(src, out):
    if re.match(r"https?://", src):
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0 (concept-branch)"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data, ctype = r.read(), r.headers.get("Content-Type", "")
        ext = (".pdf" if data[:5] == b"%PDF-" else
               ".epub" if data[:2] == b"PK" else
               ".html" if b"<html" in data[:4000].lower() or "html" in ctype else ".txt")
        dest = out / ("original" + ext)
        dest.write_bytes(data)
        return dest
    p = Path(src).expanduser()
    if not p.exists():
        sys.exit(f"not found: {src}")
    dest = out / ("original" + p.suffix.lower())
    shutil.copyfile(p, dest)
    return dest


def strip_html(s):
    s = re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|h[1-6]|li|tr|blockquote)>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return re.sub(r"\n\s*\n\s*", "\n\n", s).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    src = fetch(a.source, out)
    ext = src.suffix

    if ext == ".pdf":
        if not shutil.which("pdftotext"):
            sys.exit("pdftotext is missing. Install it with: brew install poppler   (then rerun)")
        subprocess.run(["pdftotext", "-layout", src, out / "source.txt"], check=True)
        subprocess.run(["pdftotext", src, out / "plain.txt"], check=True)
        pages = (out / "source.txt").read_text(errors="ignore").split("\f")
        (out / "source.txt").write_text("".join(f"\n=== page {i} (PDF index; printed page numbers may differ) ===\n{p}"
                                              for i, p in enumerate(pages, 1)))
        npages = len(pages)
    elif ext == ".epub":
        parts = []
        with zipfile.ZipFile(src) as z:
            names = [n for n in z.namelist() if re.search(r"\.x?html?$", n, re.I)]
            opf = next((n for n in z.namelist() if n.endswith(".opf")), None)
            if opf:   # follow the reading order (spine) when there is one
                o = z.read(opf).decode("utf-8", "ignore")
                man = {}
                for tag in re.findall(r"<(?:\w+:)?item\b[^>]*>", o):   # attributes come in any order
                    i = re.search(r'\sid\s*=\s*["\']([^"\']+)', tag)
                    h = re.search(r'\shref\s*=\s*["\']([^"\']+)', tag)
                    if i and h:
                        man[i.group(1)] = urllib.parse.unquote(h.group(1))
                base = opf.rsplit("/", 1)[0] + "/" if "/" in opf else ""
                order = [base + man[i] for i in re.findall(r'<(?:\w+:)?itemref\b[^>]*idref\s*=\s*["\']([^"\']+)', o) if i in man]
                names = [n for n in order if n in z.namelist()] or names
            for i, n in enumerate(names, 1):
                parts.append(f"\n=== section {i}: {n} ===\n" + strip_html(z.read(n).decode("utf-8", "ignore")))
        (out / "source.txt").write_text("\n".join(parts))
        shutil.copyfile(out / "source.txt", out / "plain.txt")
        npages = len(parts)
    elif ext in (".html", ".htm"):
        t = strip_html(src.read_text(errors="ignore"))
        (out / "source.txt").write_text(t)
        (out / "plain.txt").write_text(t)
        npages = 1
    else:
        t = src.read_text(errors="ignore")
        (out / "source.txt").write_text(t)
        (out / "plain.txt").write_text(t)
        npages = 1

    words = len((out / "plain.txt").read_text(errors="ignore").split())
    print(f"source: {src.name}  sections/pages: {npages}  words: {words}")
    print(f"read:   {out / 'source.txt'}")
    print(f"quotes: {out / 'plain.txt'}  (pass to build.py --source)")
    if words < 200:
        sys.exit("Almost no text came out. It may be a scanned PDF or a page behind a login. Tell the person.")


if __name__ == "__main__":
    main()
