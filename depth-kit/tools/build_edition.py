#!/usr/bin/env python3
"""Build the learner edition of a finalized topic package (standards section 7). The source files stay as they are (the gate reads them); the edition is for people.

    python tools/build_edition.py TOPIC_DIR --out EDITION_DIR [--title T]
Writes: index.html (all parts, part menu, answers hidden until opened, an interactive flashcard section), flipdeck.html (the deck on its own),
        cards.csv and cards.apkg (Anki import), START-HERE.md and data/ (copied from the package).
Needs the python packages markdown and genanki. A source line is never changed by this tool; hiding is done on the rendered copy only.
"""
import argparse
import csv
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

CARD = re.compile(r"^- \[(\w+)\]\[(\w+)\] Front: (.*?) Back: (.*)$")
ALT = re.compile(r"^- \[(\w+)\]\[(\w+)\] (.*?) \*\*Back\.?\*\* (.*)$")
PARTS = [("1-learn.md", "1 Learn"), ("2-do.md", "2 Do (labs)"), ("3-retrieve.md", "3 Retrieve"), ("4-transfer.md", "4 Transfer"), ("5-reference.md", "5 Reference"),
         ("6-language-primers.md", "6 Primers"), ("7-cases-and-projects.md", "7 Cases"), ("8-practice-bank.md", "8 Practice bank"), ("9-extended-reference.md", "9 Extended")]
OPT = re.compile(r"^- \(([A-D])\) (.*?) — (Correct|Incorrect)\. (.*)$")


def parse_cards(topic):
    cards = []
    for f, _ in PARTS:
        p = Path(topic) / f
        if not p.exists():
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            m = CARD.match(s)
            if m:
                cards.append({"type": m.group(1), "level": m.group(2), "front": m.group(3).strip(), "back": m.group(4).strip(), "part": f})
                continue
            m = ALT.match(s)                                    # tolerated shape: "text **Back.** answer" (the gate flags it; the edition still shows the card)
            if m:
                cards.append({"type": m.group(1), "level": m.group(2), "front": m.group(3).strip(), "back": re.sub(r"\s*`\{[AVP]\d+\}`\s*$", "", m.group(4)).strip(), "part": f})
    return cards


def hide_answers(md):
    """Return markdown where drill answers and quiz explanations sit inside click-to-open blocks (HTML <details>), on the rendered copy only."""
    out, i, lines = [], 0, md.split("\n")
    while i < len(lines):
        ln = lines[i]
        if re.match(r"^\d+\. \*\*(Drill|Trace|Spot the bug)\*\*", ln) and " **Check.** " in ln:
            pre, post = ln.split(" **Check.** ", 1)
            out.append(f"{pre} <details><summary>Check yourself</summary>{html.escape(post)}</details>")
            i += 1
            continue
        m = OPT.match(ln)
        if m:
            block = []
            while i < len(lines) and OPT.match(lines[i]):
                block.append(OPT.match(lines[i]))
                i += 1
            out += [f"- ({b.group(1)}) {b.group(2)}" for b in block]
            lis = "".join(f"<li><b>({b.group(1)}) {html.escape(b.group(3))}.</b> {html.escape(b.group(2))}: {html.escape(b.group(4))}</li>" for b in block)
            out += ["", f"<details><summary>Show the answer and the explanations</summary><ul>{lis}</ul></details>", ""]
            continue
        out.append(ln)
        i += 1
    return "\n".join(out)


def deck_js(cards):
    data = json.dumps(cards, ensure_ascii=False).replace("</", "<\\/")
    return """
<div id="deck"><div class="bar"><span id="count"></span>
<select id="ftype"><option value="">all types</option></select><select id="flevel"><option value="">all levels</option></select>
<button id="shuf">Shuffle</button><button id="reset">Start over</button></div>
<div id="card" role="button" tabindex="0" aria-live="polite"><div id="side"></div><div id="text"></div><div class="hint">click the card or press Space to flip</div></div>
<div class="bar"><button id="again">Again (see it later)</button><button id="known">Got it</button><span id="score"></span></div></div>
<script>
(function(){
var ALL=%s, deck=ALL.slice(), i=0, flipped=false, known=0, again=0;
function $(id){return document.getElementById(id)}
function uniq(k){var s={};ALL.forEach(function(c){s[c[k]]=1});return Object.keys(s).sort()}
["type","level"].forEach(function(k){uniq(k).forEach(function(v){var o=document.createElement("option");o.value=v;o.textContent=v;$("f"+k).appendChild(o)})});
function show(){ if(!deck.length){$("side").textContent="";$("text").textContent="No cards match.";$("count").textContent="";return}
 if(i>=deck.length){$("side").textContent="Done";$("text").textContent="You went through "+deck.length+" cards. Got it: "+known+". Again: "+again+".";$("count").textContent="";return}
 var c=deck[i]; $("side").textContent=(flipped?"Back":"Front")+"  ["+c.type+", "+c.level+"]"; $("text").textContent=flipped?c.back:c.front; $("count").textContent=(i+1)+" / "+deck.length; $("score").textContent="Got it "+known+" | Again "+again}
function flip(){ if(i<deck.length){flipped=!flipped;show()} }
function next(ok){ if(i>=deck.length)return; if(ok)known++; else {again++; deck.push(deck[i])} i++; flipped=false; show() }
function build(){var t=$("ftype").value,l=$("flevel").value; deck=ALL.filter(function(c){return (!t||c.type===t)&&(!l||c.level===l)}); i=0;flipped=false;known=0;again=0;show()}
$("card").onclick=flip; $("card").onkeydown=function(e){if(e.key===" "||e.key==="Enter"){e.preventDefault();flip()}};
$("known").onclick=function(){next(true)}; $("again").onclick=function(){next(false)};
$("shuf").onclick=function(){for(var j=deck.length-1;j>0;j--){var k=Math.floor(Math.random()*(j+1));var x=deck[j];deck[j]=deck[k];deck[k]=x} i=0;flipped=false;show()};
$("reset").onclick=build; $("ftype").onchange=build; $("flevel").onchange=build; build();
})();
</script>""" % data


CSS = """:root{--bg:#fff;--fg:#1c1e21;--mut:#5a6270;--line:#d9dde3;--code:#f3f5f8;--acc:#1a5fb4;--warn:#fff4d6;--warnl:#e0c46c;--card:#f8fafc}
@media (prefers-color-scheme:dark){:root{--bg:#15181c;--fg:#e6e8eb;--mut:#9aa3af;--line:#2d333b;--code:#1e242b;--acc:#7db3ff;--warn:#3a321a;--warnl:#7a6730;--card:#1b2026}}
body{background:var(--bg);color:var(--fg);font:16px/1.6 system-ui,Segoe UI,sans-serif;margin:0}header{padding:18px 16px;border-bottom:1px solid var(--line)}main{max-width:880px;margin:0 auto;padding:0 16px 80px}
.banner{background:var(--warn);border:1px solid var(--warnl);border-radius:8px;padding:12px 14px;margin:16px 0;font-size:15px}
nav{display:flex;flex-wrap:wrap;gap:8px 14px;padding:10px 0;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:2}nav a{color:var(--acc);text-decoration:none;font-size:14px}
section{padding-top:22px;border-top:1px solid var(--line);margin-top:30px}.file{color:var(--mut);font:12px ui-monospace,monospace}
pre{background:var(--code);border:1px solid var(--line);border-radius:6px;padding:10px 12px;overflow-x:auto;font:13px/1.35 ui-monospace,Consolas,monospace}code{font-family:ui-monospace,Consolas,monospace;font-size:.92em}
table{border-collapse:collapse;display:block;overflow-x:auto;max-width:100%}th,td{border:1px solid var(--line);padding:5px 9px;text-align:left;vertical-align:top;font-size:14px}th{background:var(--code)}
details{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:4px 10px;margin:6px 0;display:block}summary{cursor:pointer;color:var(--acc);font-size:14px}
#deck{margin:14px 0}#deck .bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}#deck button,#deck select{font:inherit;padding:6px 12px;border:1px solid var(--line);border-radius:6px;background:var(--code);color:var(--fg);cursor:pointer}
#card{background:var(--card);border:1px solid var(--line);border-radius:12px;min-height:170px;padding:18px;cursor:pointer;display:flex;flex-direction:column;justify-content:center}#card:focus{outline:2px solid var(--acc)}
#side{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.05em}#text{font-size:18px;margin:10px 0}.hint{color:var(--mut);font-size:12px}"""


def page(title, body_html, banner, nav=""):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
            f"<style>{CSS}</style></head><body><header><strong>{html.escape(title)}</strong></header><main>{banner}{nav}{body_html}</main></body></html>")


def main():
    import genanki
    import markdown
    ap = argparse.ArgumentParser()
    ap.add_argument("topic")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title")
    a = ap.parse_args()
    topic, out = Path(a.topic), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    fm = (topic / "1-learn.md").read_text(encoding="utf-8")
    title = a.title or (re.search(r'(?m)^title: "?(.*?)"?$', fm).group(1) if re.search(r'(?m)^title: ', fm) else topic.name)
    cards = parse_cards(topic)
    banner = ('<div class="banner"><b>Status: proposed. Unreviewed.</b> Checked by a gate (counts and structure), not yet read and accepted by a person. '
              "Answers to drills and quizzes are hidden until you open them. The sample files for the labs are in <code>data/</code> next to this page.</div>")
    nav, secs = [], []
    md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists"])
    sh = topic / "0-start-here.md"
    if sh.exists():
        nav.append('<a href="#p-start">Start here</a>')
        secs.append(f'<section id="p-start"><div class="file">0-start-here.md</div>{md.reset().convert(sh.read_text(encoding="utf-8"))}</section>')
    nav.append('<a href="#p-deck">Flashcards</a>')
    deck_sec = f'<section id="p-deck"><h2>Flashcards ({len(cards)} cards)</h2><p>Try to answer before you flip. "Again" puts the card back at the end of this round. Also available as <a href="cards.apkg">Anki deck</a> and <a href="cards.csv">CSV</a>.</p>{deck_js([{k: c[k] for k in ("type", "level", "front", "back")} for c in cards])}</section>'
    secs.append(deck_sec)
    for i, (f, label) in enumerate(PARTS):
        p = topic / f
        if not p.exists():
            continue
        txt = re.sub(r"^---\n.*?\n---\n", "", p.read_text(encoding="utf-8"), flags=re.S)
        nav.append(f'<a href="#p{i}">{html.escape(label)}</a>')
        secs.append(f'<section id="p{i}"><div class="file">{f}</div>{md.reset().convert(hide_answers(txt))}</section>')
    (out / "index.html").write_text(page(title, "".join(secs), banner, f"<nav>{''.join(nav)}</nav>"), encoding="utf-8")
    (out / "flipdeck.html").write_text(page(title + ": flashcards", f"<h2>Flashcards ({len(cards)})</h2>" + deck_js([{k: c[k] for k in ("type", "level", "front", "back")} for c in cards]), banner), encoding="utf-8")
    with open(out / "cards.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        for c in cards:
            w.writerow([c["front"], c["back"], f'{c["type"]} {c["level"]}'])
    mid = int(hashlib.sha256((title + "model").encode()).hexdigest()[:8], 16)
    did = int(hashlib.sha256((title + "deck").encode()).hexdigest()[:8], 16)
    model = genanki.Model(mid, "Depth card", fields=[{"name": "Front"}, {"name": "Back"}], templates=[{"name": "Card", "qfmt": "{{Front}}", "afmt": "{{FrontSide}}<hr id=answer>{{Back}}"}])
    deck = genanki.Deck(did, title)
    for c in cards:
        deck.add_note(genanki.Note(model=model, fields=[html.escape(c["front"]), html.escape(c["back"])], tags=[c["type"], c["level"]]))
    genanki.Package(deck).write_to_file(str(out / "cards.apkg"))
    if sh.exists():
        shutil.copy(sh, out / "START-HERE.md")
    if (topic / "data").is_dir():
        shutil.copytree(topic / "data", out / "data", dirs_exist_ok=True)
    print(f"edition: {out}  ({len(cards)} cards; index.html {(out / 'index.html').stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
