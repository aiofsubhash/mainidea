#!/usr/bin/env python3
"""Find the Project Gutenberg text for every book on the shelf.

The catalogue is Project Gutenberg's own CSV, not a scrape:

    curl -O https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv

Then, from the repo root:

    python3 gutenberg/match.py pg_catalog.csv
        rewrite gutenberg/shelf-texts.json from maps/*/map.json

    python3 gutenberg/match.py pg_catalog.csv --lookup "The Art of War" "Sun Tzu"
        check one title before adding a map

Only English text entries are used. The catalogue is about 80k rows and 21 MB, so
it is a build input, not something committed here. shelf-texts.json holds the
matched shelf only, which is a handful of rows.
"""

import argparse
import csv
import difflib
import json
import re
import sys
from pathlib import Path

CATALOGUE_URL = "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv"

# Matched by hand, because the title alone will not find them. The catalogue keeps
# the work's published title, and these maps name a translation or one part of a
# longer book. Each entry says why.
BY_HAND = {
    "aristotle-politics-book-one": (
        "6762",
        "the book contains it",
        "The map covers Politics Book One. Gutenberg has the whole Politics, "
        "translated by William Ellis.",
    ),
    "how-to-tell-a-story": (
        "1974",
        "another translation",
        "The map uses Philip Freeman's translation of Aristotle's Poetics. "
        "Gutenberg has S. H. Butcher's translation of the same work.",
    ),
    "federalist-10": (
        "1404",
        "the book contains it",
        "The map covers Federalist No. 10. Gutenberg has the complete "
        "Federalist Papers, No. 10 included.",
    ),
}

# Catalogue spellings that differ from the name people write.
ALIASES = {
    "sun tzu": ["sunzi"],
    "lao tzu": ["laozi"],
    "chuang tzu": ["zhuangzi"],
    "mencius": ["mengzi"],
}

# Free full texts that are not on gutenberg.org, kept separately because the legal
# basis is different: Project Gutenberg Australia publishes to Australian copyright.
OTHER_SOURCE = [
    {
        "slug": "orwell-politics-english-language",
        "title": "Politics and the English Language",
        "author": "George Orwell",
        "year": "1946",
        "source": "Project Gutenberg Australia",
        "url": "http://www.gutenberg.net.au/ebooks02/0200151h.html",
        "note": "Not on gutenberg.org, because the essay is still in copyright in the US. "
                "Project Gutenberg Australia carries it under Australian rules.",
    }
]

# How close a title has to be, plus a matching author surname, before a hit counts.
MIN_SCORE = 2.9


def norm(text):
    text = text.lower().replace("&", " and ")
    text = re.sub(r"\(.*?\)", " ", text)
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def bare(text):
    return re.sub(r"^(the|a|an) ", "", text)


def surnames(author):
    """Words of an author string that should appear in the catalogue's author field."""
    author = norm(author)
    author = re.sub(r"\b(translated|trans|edited|ed|illustrated|by|and|with|jr|sr)\b", " ", author)
    words = {w for w in author.split() if len(w) > 1}
    for name, spellings in ALIASES.items():
        if name in author:
            words.update(spellings)
    return words


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f)]
    text_en = [r for r in rows if r["Type"] == "Text" and re.search(r"\ben\b", r["Language"])]
    index = {}
    for r in text_en:
        for key in {bare(norm(r["Title"])), bare(norm(re.split(r"[:;]", r["Title"])[0]))}:
            index.setdefault(key, []).append(r)
    return rows, text_en, index


def candidates(index, title):
    seen, out = set(), []
    for key in {bare(norm(title)), bare(norm(re.split(r"[:;]", title)[0]))}:
        for r in index.get(key, []):
            if r["Text#"] not in seen:
                seen.add(r["Text#"])
                out.append(r)
    return out


def score(row, title, author):
    ratio = difflib.SequenceMatcher(None, bare(norm(title)), bare(norm(row["Title"]))).ratio()
    author_hit = bool(surnames(author)) and any(w in norm(row["Authors"]).split() for w in surnames(author))
    return ratio + (2 if author_hit else 0), ratio, author_hit


def best(index, title, author, limit=5):
    scored = []
    for r in candidates(index, title):
        total, ratio, author_hit = score(r, title, author)
        scored.append((total, ratio, author_hit, r))
    scored.sort(key=lambda x: -x[0])
    return scored[:limit]


def links(gid):
    return {
        "text": f"https://www.gutenberg.org/cache/epub/{gid}/pg{gid}.txt",
        "epub": f"https://www.gutenberg.org/ebooks/{gid}.epub.noimages",
        "page": f"https://www.gutenberg.org/ebooks/{gid}",
    }


def entry(slug, meta, row, match, note=""):
    gid = row["Text#"]
    out = {
        "slug": slug,
        "title": meta.get("title", ""),
        "author": meta.get("author", ""),
        "year": str(meta.get("year", "") or ""),
        "kind": meta.get("kind", "book"),
        "gutenberg_id": int(gid),
        "gutenberg_title": re.sub(r"\s+", " ", row["Title"]).strip(),
        "gutenberg_author": row["Authors"],
        "match": match,
        "note": note,
    }
    out.update(links(gid))
    return out


def lookup(index, title, author):
    hits = best(index, title, author)
    if not hits:
        print("No entry in the catalogue has a title like that.")
        return
    for total, ratio, author_hit, r in hits:
        title = re.sub(r"\s+", " ", r["Title"]).strip()
        verdict = "author matches" if author_hit else "AUTHOR DOES NOT MATCH"
        print(f"{r['Text#']:>6}  {title[:70]:<70}  {r['Authors'][:40]:<40}  title {ratio:.2f}  {verdict}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalogue", help="path to pg_catalog.csv")
    ap.add_argument("--lookup", nargs="+", metavar="", help="title, and optionally an author, to check")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "shelf-texts.json"))
    ap.add_argument("--catalogue-date", default="2026-12-20",
                    help="the catalogue's Last-Modified date, from curl -I on the feed")
    ap.add_argument("--maps", default=str(Path(__file__).resolve().parent.parent / "maps"))
    args = ap.parse_args()

    rows, text_en, index = load(args.catalogue)

    if args.lookup:
        lookup(index, args.lookup[0], args.lookup[1] if len(args.lookup) > 1 else "")
        return 0

    by_id = {r["Text#"]: r for r in rows}
    maps = []
    for d in sorted(p for p in Path(args.maps).iterdir() if p.is_dir()):
        f = d / "map.json" if (d / "map.json").exists() else d / "book.json"
        if f.exists():
            try:
                maps.append((d.name, json.loads(f.read_text())))
            except ValueError:
                continue

    matched = []
    for slug, meta in maps:
        if slug in BY_HAND:
            gid, match, note = BY_HAND[slug]
            matched.append(entry(slug, meta, by_id[gid], match, note))
            continue
        hits = best(index, meta.get("title", ""), meta.get("author", ""), limit=1)
        if hits and hits[0][0] >= MIN_SCORE:
            matched.append(entry(slug, meta, hits[0][3], "title and author"))

    books = sum(1 for _, m in maps if m.get("kind") not in ("article", "essay", "paper", "notes"))
    doc = {
        "about": "Project Gutenberg texts for books already on the shelf. Built from the "
                 "official catalogue, never from scraping the site.",
        "source": {
            "catalogue": CATALOGUE_URL,
            "rows_total": len(rows),
            "rows_english_text": len(text_en),
            "catalogue_last_modified": args.catalogue_date,
            "note": "catalogue_last_modified is the feed's own Last-Modified header, so a "
                    "reader can tell how stale this file is.",
        },
        "urls": {
            "text": "https://www.gutenberg.org/cache/epub/{id}/pg{id}.txt",
            "epub": "https://www.gutenberg.org/ebooks/{id}.epub.noimages",
            "page": "https://www.gutenberg.org/ebooks/{id}",
        },
        "summary": {
            "maps_on_shelf": len(maps),
            "books": books,
            "matched_on_gutenberg": len(matched),
            "matched_other_source": len(OTHER_SOURCE),
            "note": "Everything else on the shelf was published after 1929, so it is still "
                    "in copyright and has no free full text.",
        },
        "matched": matched,
        "other_source": OTHER_SOURCE,
    }
    Path(args.out).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(matched)} of {len(maps)} maps matched ({books} books on the shelf). Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
