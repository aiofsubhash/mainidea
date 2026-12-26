# Gutenberg texts for the shelf

`shelf-texts.json` says which maps have a free legal full text on Project Gutenberg, with
the links. It is data for the "Read the original" link on a map page. Nothing reads it yet.

## What it found

- 335 maps on the shelf: 49 books, 52 papers, 234 essays and articles.
- 4 maps have a text on gutenberg.org.
- 1 more has a text on Project Gutenberg Australia.
- Everything else was published after 1929. Those works are still in copyright, so there
  is no free full text to link, and nothing here invents one.

| Map | Gutenberg | How it matched |
| --- | --- | --- |
| Concerning the Spiritual in Art (Kandinsky, 1911) | [5321](https://www.gutenberg.org/ebooks/5321) | title and author |
| Politics, Book One (Aristotle) | [6762](https://www.gutenberg.org/ebooks/6762) | the book contains it: 6762 is the whole *Politics*, Ellis translation |
| How to Tell a Story (Aristotle) | [1974](https://www.gutenberg.org/ebooks/1974) | another translation: 1974 is *Poetics*, Butcher translation |
| The Federalist No. 10 (Madison, 1787) | [1404](https://www.gutenberg.org/ebooks/1404) | the book contains it: 1404 is the complete *Federalist Papers* |
| Politics and the English Language (Orwell, 1946) | [Gutenberg Australia](http://www.gutenberg.net.au/ebooks02/0200151h.html) | different project, different copyright rules |

The last two rows are worth reading carefully before linking them. The map is of one part
of a longer book, and the link goes to the whole book. The translation matters too: the
Aristotle map was built from Freeman's *Poetics*, and 1974 is Butcher's. If a map ever
quotes the text, the quote is checked against the edition the map names, not this link.

## Where the list came from

Project Gutenberg publishes its own catalogue as a CSV:

    curl -O https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv

The copy used here was downloaded on 2026-12-26. The feed said it was last modified on
2026-12-20. It held 79,823 rows, of which 62,197 are English text. The ids, titles and
author names in `shelf-texts.json` all come from that file, not from memory. Each text and
epub link was loaded once on 2026-12-26 to check that it resolves.

The full catalogue is not committed. It is 21 MB and about 80k rows, and the repo only
needs the rows that match the shelf. Download it when you rebuild, then throw it away.

## Rebuilding

From the repo root:

    python3 gutenberg/match.py pg_catalog.csv

That rewrites `shelf-texts.json` from `maps/*/map.json`. It matches on the title and the
author's surname, and it only accepts a hit when both agree. Titles that need a person to
decide are in `BY_HAND` at the top of `match.py`, with a note on why.

## Checking a book before adding a map

    python3 gutenberg/match.py pg_catalog.csv --lookup "The Art of War" "Sun Tzu"

It prints the closest entries with their ids, how close the title is, and whether the
author matched. Read the row before trusting it: the catalogue has several books called
*The Art of War*, and only 132 is Sun Tzu's.

## Links

    text  https://www.gutenberg.org/cache/epub/<id>/pg<id>.txt
    epub  https://www.gutenberg.org/ebooks/<id>.epub.noimages
    page  https://www.gutenberg.org/ebooks/<id>

The text link is the whole book in one plain file. The epub link is the no-images epub,
which is the cleanest one to read. The page link is for a person to click.
