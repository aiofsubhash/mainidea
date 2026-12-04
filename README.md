# Concept branching

Put in a book (or a paper, an article, a talk transcript, your notes, or a few of these together). Claude reads the whole thing, then branches it out into a tree of ideas you can zoom into, one idea at a time.

This is the grown-up version of the earlier zoom-book skill. Same engine, any source.

## What concept branching is

- **One root idea.** The whole source becomes a single claim. That's where you start.
- **Fundamentals.** Zoom in and the idea splits into its 2 to 6 fundamental parts. Each part is an idea, not a chapter.
- **Zoomed-in versions.** Every part splits again, and again, down to bedrock: the point where splitting further would just list facts. Usually 4 to 6 levels deep.
- **The +1 join: how ideas combine.** Every split also gets one extra idea, listed last: what the parts add up to, or turn into, together. There's always a +1, because how the parts combine is an idea of its own. Follow the +1 at every level ("Dive") and you get the source's deepest line of thought.
- **Where it came from.** Backstory (history, biography, why it was written) sits to one side as a "context" child, so it never crowds the argument.
- **Checked quotes.** Every quote is checked word for word against the source text. Everything else is a plain-language retelling.

Each map is one page you open in a browser, with a metro-style map of the whole tree and an optional Ask AI tutor that knows the full tree and where you are in it.

## What's here

- [`skill/concept-branch/`](skill/concept-branch/SKILL.md): the Claude Code skill (instructions plus scripts).
- [`concept-branch-skill.zip`](concept-branch-skill.zip): the same skill, zipped to share.
- [`examples/human-scale-development/`](examples/human-scale-development/index.html): *Human Scale Development* (Max-Neef, Elizalde, Hopenhayn, 1989), 99 ideas, quotes checked against the [PDF](https://www.daghammarskjold.se/wp-content/uploads/1989/05/89_1.pdf). Built from the old zoom-book `book.json`, unchanged, to show old maps still build.
- [`examples/index.html`](examples/index.html): the shelf listing the examples.

## Install the skill

Pick one:

- **For every project:** copy `skill/concept-branch/` to `~/.claude/skills/concept-branch/`.
- **For one project:** copy it to that project's `.claude/skills/concept-branch/`.
- **From the zip:** unzip `concept-branch-skill.zip` inside `~/.claude/skills/` (or a project's `.claude/skills/`). It unpacks to a `concept-branch/` folder.

```bash
mkdir -p ~/.claude/skills && unzip concept-branch-skill.zip -d ~/.claude/skills/
```

You need Python 3. For PDFs you also need `pdftotext` (`brew install poppler` on a Mac).

## Use it

In Claude Code, share a link or a file and say one of:

- "concept branch this"
- "branch out this book" (or paper, talk, notes)
- "zoom-book this"

Claude then:

1. Gets the text with `get_text.py` (PDF, EPUB, web page, Markdown or plain text).
2. Reads all of it and writes `maps/<slug>/map.json`, the tree.
3. Builds the page with `build.py`, which checks the tree's shape and every quote:

   ```bash
   python3 ~/.claude/skills/concept-branch/build.py maps/<slug>/map.json \
     --out maps/<slug> --source <scratch>/plain.txt
   ```

   Repeat `--source` for several sources. Leave it out to skip the quote check. Add `--key-from local.properties` (a file with an `ANTHROPIC_API_KEY`) to turn on Ask AI.
4. If you ask, puts it online on Cloudflare with `publish.py` (the key never goes up).

Open `maps/<slug>/index.html` to read it, or `maps/index.html` for the shelf. Edit `map.json` and rebuild to change a map.

The Ask AI key is written to `maps/.ask-key.js`. It's a secret: the `.gitignore` here keeps it out of git, and it's never in the zip.

## Directions to explore

- **Joins across two sources.** Branch two books, then add a +1 that joins them: what the two make together that neither says alone. A combined map whose root is the claim they share, or the tension between them.
- **Branch from a question, not a source.** Start from "what makes a city feel safe?" and let the tree be built from whatever sources answer it, each quote tagged with where it came from.
- **A person's need map as a branch tree.** The same shape could hold one person's needs: a root, fundamental needs, zoomed-in versions, and the +1 for how they meet together. Just the idea for now, not built here.
- **Compare two maps.** Line up two trees side by side and show where their fundamentals overlap, where one has a part the other lacks, and where their joins disagree.
