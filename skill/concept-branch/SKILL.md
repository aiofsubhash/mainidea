---
name: concept-branch
description: Concept branch any source (a book, paper, article, talk transcript, notes, or several sources at once) into a zoomable tree of ideas. Reads the whole source, finds the one root claim, then branches every idea into 2 to 6 fundamental parts plus one "+1" join (how the parts combine), down to bedrock. Quotes are checked word for word, and the page has a metro-style map and an Ask AI tutor. Use when someone shares a source and says "concept branch this", "branch out this book", "branch out this paper", "zoom-book this", "make a zoom map of this", "break this down into fundamentals", or asks to learn a source idea by idea, top-down.
---

# Concept branch

**Input:** one or more sources: a URL, or a path to a PDF, EPUB, HTML, Markdown or text file. A book, a paper, an article, a talk transcript, someone's notes, or a few of these together.

**Output:** `maps/<slug>/index.html`, a page that opens straight in a browser.
- Built from `maps/<slug>/map.json`, which is the source of truth.
- The shelf `maps/index.html` ("Learning tiles", written by `shelf.py`) shows one tile per map: title, author, year, the central idea and its fundamentals. It searches every idea in every map, filters by theme, and shows how much of each map the reader has opened.
- An old zoom-book `book.json` has the same shape and builds as is.

**Your job:** read the whole source and write the tree of ideas.
- The scripts in this folder do the rest: get the text, check your tree, and build and host the page.
- Don't edit `template.html` or a built `index.html` to make a map.

`$SKILL` below means this skill's folder: `.claude/skills/concept-branch` in a project, or `~/.claude/skills/concept-branch` if installed for the user. Run every command from the project root. If the project already keeps maps somewhere else (for example `docs/learning/`), use that folder instead of `maps/`.

## Steps, in order

Do them all. Don't skip the reading.

### 1. Get the text

```bash
python3 $SKILL/get_text.py "<link or path>" --out <scratchpad>/<slug>-src
```

- `<slug>` is the title in lowercase with dashes, e.g. `human-scale-development`.
- `<scratchpad>` is your scratch or temp folder, not the project.
- The script prints where `source.txt` (for reading) and `plain.txt` (for checking quotes) are.
- **Several sources:** run it once per source, each into its own folder (`<slug>-src-1`, `<slug>-src-2`, ...).
- If it says `pdftotext is missing`, run `brew install poppler` and rerun.
- If it says almost no text came out (a scanned PDF, or a page behind a login), stop and tell the person.
- **Links:** if the link is a page *about* the source (a shop, a summary or a review), it isn't the source. Tell the person you need the thing itself: a PDF, an EPUB, or the full text.
- **Pasted text or notes:** save them to a `.txt` file in the scratchpad first, then run the script on it.

### 2. Read the whole source

Read all of `source.txt`, in chunks of a few hundred lines until the end. The tree must come from what the author actually argues, not from what the source is usually said to be about.

While you read, note:
- the central claim (often stated outright: "my thesis", "we argue", "the basic postulate")
- the big parts of the argument
- quotable sentences, with their page numbers (or section, slide, or timestamp)
- any tables or figures that are images (you can't quote those; paraphrase them)

Page numbers: `source.txt` marks PDF page indexes. Cite the **printed** page number if there is one, and say which in `source.label`. For a transcript, use a timestamp. For several sources, make `p` say which one, e.g. `"Max-Neef, 22"`.

### 3. Write the tree

The shape is the whole point:

- **One root.** The single claim the whole source serves. It's an idea, not a topic: "Development is about people, not objects", not "Human needs". For several sources, the root is the claim they make together (or the question they answer between them).
- **Every idea with parts has 2 to 6 parts, plus exactly one `+1` join, listed last.** Go up to 9 parts only when the source itself makes a list that long.
  - The join (`"k": "join"`) is its own idea: what the parts add up to, or turn into, together. This is how ideas combine.
  - Its title states that idea ("People as protagonists, at human scale"), never "Summary" or "Conclusion".
  - Its `b` says how each sibling feeds it.
- **Parts are ideas, not chapters.** Group them by argument, not by the table of contents.
- **Backstory isn't a part.** Biography, history and "why the author wrote it" go in an optional child with `"k": "context"`, at most one per idea. The page shows it as "Where it came from".
- **Go down to bedrock.** Stop where splitting further would just list facts. A depth of 4 to 6 levels is typical, and leaves are bedrock: the fundamentals.
- **The joins chain.** "Dive" follows the +1 at every level, so the joins from root to leaf should read as the source's deepest line of thought.
- **Size:** 60 to 120 ideas for a full book, 25 to 60 for a paper or long talk, 15 to 40 for an essay, article or a page of notes.

Each idea is an object:

| Field | Required | What |
|---|---|---|
| `t` | yes | Title: the idea as a short claim, under about 8 words. No "Part 1:" prefixes. |
| `l` | yes | The idea in one plain sentence a smart 14-year-old gets. Only `t` and `l` show up front, so `l` must carry the idea alone. |
| `b` | no | Elaborate: 1 to 4 short paragraphs in everyday words, explaining any term the source uses. Blank line between paragraphs, `- ` for list items, `**bold**`, `*italic*`. |
| `q` | no | A quote, **copied word for word** from `source.txt`. Use `…` for a cut. The build checks it. |
| `p` | with `q` | Page, section or timestamp of the quote. A number shows as "p. 12"; text shows as written. |
| `e` | no | One concrete everyday example. |
| `k` | no | `"join"` for the +1, `"context"` for where-it-came-from. Leave it out for a normal idea. |
| `c` | no | The parts: the context child (if any), then the normal parts, then the join last. |

Write `map.json` with a Python script that builds a dict and calls `json.dump(m, f, ensure_ascii=False, indent=1)`, never by hand. Save it to `maps/<slug>/map.json`. The file looks like this:

```json
{
  "slug": "my-source",
  "title": "My Source",
  "author": "A. Author",
  "kind": "book",
  "source": { "label": "Penguin 2004 edition (printed page numbers)", "url": "https://... (optional)" },
  "tree": {
    "t": "The root claim", "l": "One plain sentence.", "b": "...", "q": "...", "p": 12,
    "c": [
      { "t": "Where it came from", "l": "...", "k": "context" },
      { "t": "Part A", "l": "...", "c": [
          { "t": "A1", "l": "..." },
          { "t": "A2", "l": "..." },
          { "t": "What A1 and A2 make together", "l": "...", "k": "join" }
      ]},
      { "t": "Part B", "l": "..." },
      { "t": "What A and B make together", "l": "...", "k": "join" }
    ]
  }
}
```

- `kind` is optional: `book`, `paper`, `article`, `talk`, `notes` or `several`.
- `year` is optional: the year the source first came out, as a string (`"1989"`). The shelf shows it under the author.
- `themes` is optional: 1 or 2 of `Mind and consciousness`, `Psychedelics and plants`, `Learning and memory`, `Science and thinking`, `Design and products`, `Work and building companies`, `Story, art and craft`, `Love, desire and persuasion`, `Body and health`, `Technology and society`. The first is the main one; the shelf groups tiles by it. Edit the list in `shelf.py` to add a theme.
- `author` is optional for your own notes. For several sources, add `"sources": [{ "label": "...", "author": "...", "url": "..." }]` and leave `author` out or name them all.

### 4. Build and check

```bash
python3 $SKILL/build.py maps/<slug>/map.json \
  --out maps/<slug> \
  --source <scratchpad>/<slug>-src/plain.txt \
  --key-from local.properties
```

- **Several sources:** repeat `--source` once per `plain.txt`.
- **No text to check against** (for example, rebuilding an old map): leave `--source` out. The build says the quotes weren't checked.
- **`error:` lines** mean the tree's shape is wrong, for example a missing join, a join that isn't last, or fewer than 2 parts. Fix `map.json` and rerun.
- **`quote not found`** means the wording changed. Copy the exact words from `source.txt`, or delete that `q`. Never reword a quote to make it pass.
- Repeat until it prints `built ... (N ideas)`.
- **`--key-from`** names a `.properties` or `.env` file holding an Anthropic key (`ANTHROPIC_API_KEY`, `ASSISTANT_API_KEY` or `APIKEY`, starting `sk-ant-`), and turns on Ask AI.
  - Leave it out if there's no key; the page works without Ask AI.
  - It writes `maps/.ask-key.js`. That file is a secret: make sure `.gitignore` has `**/.ask-key.js`, never print the key, and never zip or share it.
- Open the page with `open maps/<slug>/index.html`. Click the root, Options, Zoom in, one deep idea, and the menu (top right of the card), Map.

### 5. Put it online (only if the person asks)

```bash
python3 $SKILL/publish.py maps --name <slug> --stage <scratchpad>/<slug>-publish
```

- It prints the live links.
- Only the pages go up, never the key, so Ask AI hides itself online.
- It needs a Cloudflare login. If it fails asking for one, tell the person to run `! npx wrangler login`, then rerun.
- Running it again updates the same address.

### 6. Tell the person

Say:
- how many ideas the tree has
- the root idea and its parts
- where Dive lands: the deepest idea
- what you paraphrased because it was an image in the source
- the page path, plus the live link if you published

If the project uses git, offer to commit `maps/<slug>/`. `.ask-key.js` stays ignored.

## Many sources at once, through the API (optional)

When there are more sources than a session can read, `api_branch.py` does steps 2 to 4 through the Claude API: one request reads a whole source (1M-token context), the same shape and quote checks go back to the model until the map passes, and `build.py` builds the page.

```bash
python3 -m venv .venv && .venv/bin/pip install anthropic
# key in .env at the project root: ANT_API_KEY=sk-ant-... (keep .env in .gitignore)
.venv/bin/python $SKILL/api_branch.py --batch items.json --maps maps --model opus --limit 100 --workers 4 --skip-built
```

- `items.json` is a list of `{"slug": ..., "dir": ...}`, each `dir` made by `get_text.py`. One source: `--source DIR --slug SLUG`.
- `--limit` is a hard cap in US dollars. Real spend goes into `.spend.json`, and a call that could pass the cap is never sent. Rerun with a higher `--limit` to carry on; `--skip-built` skips finished maps.
- Opus 5.5 costs about $1 for a 50,000-word book. Sonnet 5.5 (`--model sonnet`) is about half that, with shallower trees.

## The page (for reference)

- **One idea per screen:** a title and one line.
- **Options** (the button, or double-tap Shift; press and hold on touch) shows the tabs: Elaborate, From the source, Example, Where it came from, Zoom in. One tab is selected at a time.
- **Zoom in** lays the parts out under the idea as cards. On a phone they sit in two columns. The +1 is tagged "how they combine".
- **Navigation:** the depth dashes in the header are clickable. The menu (top right of the card) has Dive and Map (a metro-style map, one line per top-level part). Hovering an idea shows it as a card on desktop.
- **Ask AI** (bottom left, only when a key was found) answers using the whole tree, sent as a cached system prompt, plus the reader's current place.
