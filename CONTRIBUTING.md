# Add a book to Learning tiles

Every tile on the shelf is one book turned into a concept map: one root claim, split into its fundamental parts, then split again down to bedrock, with a "+1 join" at each level for what the parts add up to. You can add a book you've read.

You need the book file (EPUB, PDF or text) and either Claude Code or an Anthropic API key. The book itself never goes in this repo, only the map made from it.

## 1. Set up

```bash
git clone <this repo> && cd <repo>
python3 -m venv .venv && .venv/bin/pip install anthropic
echo "ANT_API_KEY=sk-ant-..." > .env     # .env is gitignored; never commit it
```

`pdftotext` (poppler) is needed for PDFs: `brew install poppler` or `apt install poppler-utils`.

## 2. Make the map

Pull the text out of the book, then let Claude branch it:

```bash
python3 skill/concept-branch/get_text.py "path/to/book.epub" --out /tmp/mybook
.venv/bin/python skill/concept-branch/api_branch.py --source /tmp/mybook --slug my-book --maps maps --limit 5
```

- `--limit` is a hard cap in US dollars for this run. A 60,000-word book costs about $1 on Claude Opus 5.5; a long one (200,000 words) about $3.
- The script checks the tree's shape and checks every quote word for word against the book, and sends problems back to the model until the map passes. Quotes it can't match are dropped, never reworded.
- No API key? Use the skill in Claude Code instead: copy `skill/concept-branch/` to `~/.claude/skills/` and ask Claude to "concept-branch this book". It does the same steps.

Optional extras:

```bash
# real-world examples from outside the book, on a "In the world" tab (about $0.20)
.venv/bin/python skill/concept-branch/api_enrich.py world --slug my-book --src /tmp/mybook --maps maps
# pictures from the book (diagrams, figures) on a "Picture" tab (about $0.70); only for visual books
.venv/bin/python skill/concept-branch/api_enrich.py pictures --slug my-book --book "path/to/book.epub" --src /tmp/mybook --maps maps
```

## 3. Look at it

```bash
python3 skill/concept-branch/build_all.py maps && open maps/my-book/index.html
```

Read through it before you send it. Does the root say what the book is really arguing? Would the author recognise the fundamentals? Fix anything in `maps/my-book/map.json` by hand and rebuild with `build.py ... --source /tmp/mybook/plain.txt` so the quotes are checked again.

## 4. Send it

Commit only `maps/my-book/map.json` (and `maps/my-book/img/` if you added pictures), then open a pull request. The pages are generated: the check on your pull request builds every map, and once it's merged the site updates on its own.

## The rules

- **Non-fiction only for now**: arguments, ideas, science, craft, history, memoir with a thesis.
- **Quotes are short and exact**: at most one per idea, under 40 words, checked against the book.
- **Pictures are few**: at most 14 per book, each one illustrating a specific idea, with a caption. No covers or full pages of text.
- **No how-to for harm**: no drug doses, preparation or extraction steps, even if the book has them.
- **Plain writing**: short sentences, no jargon without an explanation, and no em dashes or middle dots.
- **One book per pull request**, with `title`, `author`, `year` and 1 to 2 `themes` from the list in `skill/concept-branch/shelf.py`.

## License

By contributing you agree that your code is released under the MIT License and your map under CC BY-SA 4.0 (see LICENSE). Quotes and pictures from a book stay the property of its rights holders, so keep them few and short.
