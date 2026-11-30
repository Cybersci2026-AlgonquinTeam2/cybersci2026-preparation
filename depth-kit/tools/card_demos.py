#!/usr/bin/env python3
"""Flashcard format demos (standards section 7): the same cards written in each embedding format, so the owner can pick one.

    python tools/card_demos.py TOPIC_DIR --out DEMO_DIR [--n 12]
Uses the first N cards of the package for each text demo. Nothing here is a claim that an app renders it: the README the tool writes says which demos were
checked and which only follow the documented syntax of the app.
"""
import argparse
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_edition import deck_js, page, parse_cards  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("topic")
ap.add_argument("--out", required=True)
ap.add_argument("--n", type=int, default=12)
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
allc = parse_cards(a.topic)
# spread the sample over the card types so the demo shows more than one kind
seen, cards = {}, []
for c in allc:
    if seen.get(c["type"], 0) < 3 and len(cards) < a.n:
        cards.append(c)
        seen[c["type"]] = seen.get(c["type"], 0) + 1
w = lambda name, text: (out / name).write_text(text, encoding="utf-8")  # noqa: E731
one = lambda s: " ".join(s.split())  # noqa: E731

# 1 GitHub / Obsidian / any Markdown renderer: HTML details (no plugin)
w("1-details-github-obsidian.md", "# Flashcards (HTML details: works on GitHub, GitLab, Obsidian and most Markdown viewers)\n\n" + "\n\n".join(
    f"<details><summary><b>[{c['type']}, {c['level']}]</b> {html.escape(c['front'])}</summary>\n\n{html.escape(c['back'])}\n\n</details>" for c in cards) + "\n")
# 2 Obsidian Spaced Repetition plugin: single-line cards with ::
w("2-obsidian-spaced-repetition.md", "---\ntags: [flashcards]\n---\n# Obsidian Spaced Repetition plugin (single-line cards, Front::Back)\n\n" + "\n\n".join(f"{one(c['front'])}::{one(c['back'])}" for c in cards) + "\n")
# 3 Obsidian_to_Anki plugin: START/END blocks
w("3-obsidian-to-anki.md", "# Obsidian_to_Anki plugin (Basic note blocks, sent to Anki)\n\nTARGET DECK\nDepth demo\n\n" + "\n\n".join(
    f"START\nBasic\nFront: {one(c['front'])}\nBack: {one(c['back'])}\nTags: {c['type']} {c['level']}\nEND" for c in cards) + "\n")
# 4 Logseq: a #card block with the answer as a child bullet
w("4-logseq.md", "- Logseq cards: a bullet tagged #card, with the answer as a child bullet\n" + "\n".join(f"- {one(c['front'])} #card\n\t- {one(c['back'])}" for c in cards) + "\n")
# 5 RemNote: Front >> Back
w("5-remnote.md", "\n".join(f"{one(c['front'])} >> {one(c['back'])}" for c in cards) + "\n")
# 6 Notion: toggle lists (typed with '> ' in the editor; pasted Markdown may arrive as quotes)
w("6-notion-toggles.md", "Notion: each card is a toggle: the front is the toggle title, the back is inside it. In the Notion editor a line that starts with '> ' becomes a toggle when typed;\n"
  "pasted Markdown may arrive as plain quotes, so this file is a paste-and-fix draft.\n\n" + "\n\n".join(f"> {one(c['front'])}\n    {one(c['back'])}" for c in cards) + "\n")
# 7 MDX component (Docusaurus, Astro, VitePress with Vue wrapper): <Flashcard front back />
esc = lambda s: one(s).replace('"', "&quot;")  # noqa: E731
w("7-mdx-flashcard.mdx", "import Flashcard from './Flashcard.jsx'\n\n# Flashcards as a component\n\n" + "\n\n".join(f'<Flashcard front="{esc(c["front"])}" back="{esc(c["back"])}" type="{c["type"]}" />' for c in cards) + "\n")
w("7-Flashcard.jsx", """import React, {useState} from 'react';
export default function Flashcard({front, back, type}) {
  const [open, setOpen] = useState(false);
  return (
    <div onClick={() => setOpen(!open)} style={{border: '1px solid #ccc', borderRadius: 8, padding: 12, margin: '8px 0', cursor: 'pointer'}}>
      <small>{type}</small>
      <div>{open ? back : front}</div>
      <small>{open ? 'click to hide the answer' : 'click to show the answer'}</small>
    </div>
  );
}
""")
# 8 standalone interactive flip deck (any browser, works offline)
w("8-flipdeck-standalone.html", page("Flip deck demo", f"<h2>Interactive flip deck (any browser, offline)</h2><p>{len(allc)} cards from this topic. Click or press Space to flip; Got it / Again; shuffle; filter.</p>"
  + deck_js([{k: c[k] for k in ("type", "level", "front", "back")} for c in allc]), ""))
w("README.md", """# Flashcard format demos (same cards in each format)

| File | Where it works | Checked here |
|---|---|---|
| `1-details-github-obsidian.md` | GitHub, GitLab, Obsidian, most Markdown viewers: click to reveal | rendered with a Markdown library; the `<details>` tags come out as click-to-open blocks |
| `2-obsidian-spaced-repetition.md` | Obsidian + the Spaced Repetition plugin (`Front::Back`, tag `flashcards`) | syntax only: not opened in Obsidian |
| `3-obsidian-to-anki.md` | Obsidian + Obsidian_to_Anki plugin, sends to Anki | syntax only: not opened in Obsidian |
| `4-logseq.md` | Logseq (`#card` with the answer as a child bullet) | syntax only: not opened in Logseq |
| `5-remnote.md` | RemNote (`Front >> Back`) | syntax only: not opened in RemNote |
| `6-notion-toggles.md` | Notion toggles | not checked, and pasted Markdown may not become toggles: a paste-and-fix draft |
| `7-mdx-flashcard.mdx` + `7-Flashcard.jsx` | Docusaurus, Astro and similar (React component) | syntax only: not built in a site |
| `8-flipdeck-standalone.html` | any browser, offline: flip, Got it / Again, shuffle, filter | opened in a browser and exercised |
| `cards.apkg`, `cards.csv` (in the edition folder) | Anki import | `.apkg` written by genanki and read back; not imported into the Anki app |

Pick on where you read: Obsidian (2 or 3), Logseq (4), RemNote (5), a website (7), or nothing to install (1 or 8).
Cards are shown as written by the page; several cards from the same scenario are near duplicates, which is a content problem, not a format problem.
""")
print(f"demos in {out}: {len(cards)} cards per text demo, {len(allc)} in the standalone deck")
