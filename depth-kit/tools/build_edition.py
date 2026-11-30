#!/usr/bin/env python3
"""Build the learner edition of a finalized topic package (standards section 7). The source files stay as they are (the gate reads them); the edition is for people.

    python tools/build_edition.py TOPIC_DIR --out EDITION_DIR [--title T]
Writes: index.html (all parts, part menu; answers hidden until opened; flashcards shown as flip cards IN PLACE where the source lists them, plus one deck of all cards),
        flipdeck.html (the deck on its own), cards.csv and cards.apkg (Anki import), START-HERE.md and data/ (copied from the package).
Needs the python packages markdown and genanki. A source line is never changed by this tool; hiding and card widgets are done on the rendered copy only.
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


def card_of(s):
    s = s.strip()
    m = CARD.match(s)
    if m:
        return {"type": m.group(1), "level": m.group(2), "front": m.group(3).strip(), "back": m.group(4).strip()}
    m = ALT.match(s)                                    # tolerated shape: "text **Back.** answer" (the gate flags it; the edition still shows the card)
    if m:
        return {"type": m.group(1), "level": m.group(2), "front": m.group(3).strip(), "back": re.sub(r"\s*`\{[AVP]\d+\}`\s*$", "", m.group(4)).strip()}
    return None


def parse_cards(topic):
    cards = []
    for f, _ in PARTS:
        p = Path(topic) / f
        if not p.exists():
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            c = card_of(ln)
            if c:
                c["part"] = f
                cards.append(c)
    return cards


def hide_answers(md, decks):
    """Rendered-copy changes: drill answers and quiz explanations go into click-to-open blocks, practice-lab solutions too, and each run of 3 or more card
    lines becomes a deck placeholder (decks collects the cards of each run)."""
    out, i, lines = [], 0, md.split("\n")
    while i < len(lines):
        ln = lines[i]
        if card_of(ln):
            run = []
            while i < len(lines) and card_of(lines[i]):
                run.append(card_of(lines[i]))
                i += 1
            if len(run) >= 3:
                decks.append(run)
                out += ["", f"@@DECK{len(decks) - 1}@@", ""]
            else:
                out += [f"- [{c['type']}][{c['level']}] Front: {c['front']} Back: {c['back']}" for c in run]
            continue
        if re.match(r"^\d+\. \*\*(Drill|Trace|Spot the bug)\*\*", ln) and " **Check.** " in ln:
            pre, post = ln.split(" **Check.** ", 1)
            out.append(f"{pre} <details><summary>Check yourself</summary>{html.escape(post)}</details>")
            i += 1
            continue
        if ln.strip() == "**Solution.**":
            j = i + 1
            while j < len(lines) and lines[j].strip() == "":
                j += 1
            if j < len(lines) and lines[j].startswith("```"):
                k = j + 1
                while k < len(lines) and not lines[k].startswith("```"):
                    k += 1
                code = html.escape("\n".join(lines[j + 1:k]))
                out += ["", f"<details><summary>Show a solution and its real output</summary><pre><code>{code}</code></pre></details>", ""]
                i = k + 1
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


def deck_html(cards, uid, title=""):
    """A self-contained flip deck. uid keeps several decks on one page apart; all ids and the script are scoped to it."""
    data = json.dumps([{k: c[k] for k in ("type", "level", "front", "back")} for c in cards], ensure_ascii=False).replace("</", "<\\/")
    return ("""
<div class="deck" id="%(u)s"><div class="bar"><b>%(t)s</b> <span class="count"></span>
<select class="ftype"><option value="">all types</option></select><select class="flevel"><option value="">all levels</option></select>
<button class="shuf">Shuffle</button><button class="reset">Start over</button></div>
<div class="card" role="button" tabindex="0" aria-live="polite"><div class="side"></div><div class="text"></div><div class="hint">click the card or press Space to flip</div></div>
<div class="bar"><button class="again">Again (see it later)</button><button class="known">Got it</button><span class="score"></span></div></div>
<script>
(function(){
var root=document.getElementById("%(u)s"), ALL=%(d)s, deck=ALL.slice(), i=0, flipped=false, known=0, again=0;
function q(c){return root.querySelector("."+c)}
function uniq(k){var s={};ALL.forEach(function(c){s[c[k]]=1});return Object.keys(s).sort()}
["type","level"].forEach(function(k){uniq(k).forEach(function(v){var o=document.createElement("option");o.value=v;o.textContent=v;q("f"+k).appendChild(o)})});
function show(){ if(!deck.length){q("side").textContent="";q("text").textContent="No cards match.";q("count").textContent="";return}
 if(i>=deck.length){q("side").textContent="Done";q("text").textContent="You went through "+deck.length+" cards. Got it: "+known+". Again: "+again+".";q("count").textContent="";return}
 var c=deck[i]; q("side").textContent=(flipped?"Back":"Front")+"  ["+c.type+", "+c.level+"]"; q("text").textContent=flipped?c.back:c.front; q("count").textContent=(i+1)+" / "+deck.length; q("score").textContent="Got it "+known+" | Again "+again}
function flip(){ if(i<deck.length){flipped=!flipped;show()} }
function next(ok){ if(i>=deck.length)return; if(ok)known++; else {again++; deck.push(deck[i])} i++; flipped=false; show() }
function build(){var t=q("ftype").value,l=q("flevel").value; deck=ALL.filter(function(c){return (!t||c.type===t)&&(!l||c.level===l)}); i=0;flipped=false;known=0;again=0;show()}
q("card").onclick=flip; q("card").onkeydown=function(e){if(e.key===" "||e.key==="Enter"){e.preventDefault();flip()}};
q("known").onclick=function(){next(true)}; q("again").onclick=function(){next(false)};
q("shuf").onclick=function(){for(var j=deck.length-1;j>0;j--){var k=Math.floor(Math.random()*(j+1));var x=deck[j];deck[j]=deck[k];deck[k]=x} i=0;flipped=false;show()};
q("reset").onclick=build; q("ftype").onchange=build; q("flevel").onchange=build; build();
})();
</script>""" % {"u": uid, "t": html.escape(title), "d": data})


def deck_js(cards):                                       # kept for card_demos.py
    return deck_html(cards, "deck-main", "")


CSS = """:root{--bg:#fff;--fg:#1c1e21;--mut:#5a6270;--line:#d9dde3;--code:#f3f5f8;--acc:#1a5fb4;--warn:#fff4d6;--warnl:#e0c46c;--card:#f8fafc}
@media (prefers-color-scheme:dark){:root{--bg:#15181c;--fg:#e6e8eb;--mut:#9aa3af;--line:#2d333b;--code:#1e242b;--acc:#7db3ff;--warn:#3a321a;--warnl:#7a6730;--card:#1b2026}}
body{background:var(--bg);color:var(--fg);font:16px/1.6 system-ui,Segoe UI,sans-serif;margin:0}header{padding:18px 16px;border-bottom:1px solid var(--line)}main{max-width:880px;margin:0 auto;padding:0 16px 80px}
.banner{background:var(--warn);border:1px solid var(--warnl);border-radius:8px;padding:12px 14px;margin:16px 0;font-size:15px}
nav{display:flex;flex-wrap:wrap;gap:8px 14px;padding:10px 0;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:2}nav a{color:var(--acc);text-decoration:none;font-size:14px}
section{padding-top:22px;border-top:1px solid var(--line);margin-top:30px}.file{color:var(--mut);font:12px ui-monospace,monospace}
pre{background:var(--code);border:1px solid var(--line);border-radius:6px;padding:10px 12px;overflow-x:auto;font:13px/1.35 ui-monospace,Consolas,monospace}code{font-family:ui-monospace,Consolas,monospace;font-size:.92em}
table{border-collapse:collapse;display:block;overflow-x:auto;max-width:100%}th,td{border:1px solid var(--line);padding:5px 9px;text-align:left;vertical-align:top;font-size:14px}th{background:var(--code)}
details{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:4px 10px;margin:6px 0;display:block}summary{cursor:pointer;color:var(--acc);font-size:14px}
.deck{margin:14px 0;border:1px solid var(--line);border-radius:12px;padding:10px 12px}.deck .bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}.deck button,.deck select{font:inherit;padding:6px 12px;border:1px solid var(--line);border-radius:6px;background:var(--code);color:var(--fg);cursor:pointer}
.deck .card{background:var(--card);border:1px solid var(--line);border-radius:12px;min-height:150px;padding:16px;cursor:pointer;display:flex;flex-direction:column;justify-content:center}.deck .card:focus{outline:2px solid var(--acc)}
.deck .side{color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.05em}.deck .text{font-size:18px;margin:10px 0}.deck .hint{color:var(--mut);font-size:12px}.deck .count,.deck .score{color:var(--mut);font-size:13px}
pre.mermaid{background:var(--card);text-align:center;white-space:pre;overflow-x:auto}pre.mermaid svg{max-width:100%;height:auto}"""


MERMAID = """<script src="vendor/mermaid.min.js"></script>
<script>
(function(){
  var CDN="https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js";
  var blocks=[].slice.call(document.querySelectorAll("pre > code.language-mermaid"));
  blocks.forEach(function(c){var d=document.createElement("pre");d.className="mermaid";d.textContent=c.textContent;c.parentNode.replaceWith(d)});
  function draw(){
    var dark=window.matchMedia&&window.matchMedia("(prefers-color-scheme: dark)").matches;
    try{mermaid.initialize({startOnLoad:false,securityLevel:"strict",theme:dark?"dark":"default"});mermaid.run({querySelector:"pre.mermaid"})}catch(e){note()}
  }
  function note(){
    document.querySelectorAll("pre.mermaid:not([data-processed])").forEach(function(p){if(p.previousSibling&&p.previousSibling.className==="file")return;var n=document.createElement("div");n.className="file";n.textContent="diagram source (the diagram viewer could not load or could not draw this one; the text below is the diagram)";p.parentNode.insertBefore(n,p)});
  }
  if(!blocks.length)return;
  if(window.mermaid){draw()}
  else{var s=document.createElement("script");s.src=CDN;s.onload=draw;s.onerror=note;document.head.appendChild(s)}   /* the bundled copy is missing: try the public CDN, then show the source */
})();
</script>"""


def page(title, body_html, banner, nav="", diagrams=False):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
            f"<style>{CSS}</style></head><body><header><strong>{html.escape(title)}</strong></header><main>{banner}{nav}{body_html}</main>{MERMAID if diagrams else ''}</body></html>")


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
              "Answers to drills, quizzes and practice labs are hidden until you open them. Flashcards appear as flip cards where the page lists them, and all together in the Flashcards section. "
              "The sample files for the labs are in <code>data/</code> next to this page.</div>")
    nav, secs = [], []
    md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists"])
    sh = topic / "0-start-here.md"
    if sh.exists():
        nav.append('<a href="#p-start">Start here</a>')
        secs.append(f'<section id="p-start"><div class="file">0-start-here.md</div>{md.reset().convert(sh.read_text(encoding="utf-8"))}</section>')
    nav.append('<a href="#p-deck">Flashcards</a>')
    secs.append(f'<section id="p-deck"><h2>Flashcards ({len(cards)} cards)</h2><p>Try to answer before you flip. "Again" puts the card back at the end of this round. Also available as <a href="cards.apkg">Anki deck</a> and <a href="cards.csv">CSV</a>.</p>{deck_html(cards, "deck-all", "All cards")}</section>')
    n_inplace = 0
    for i, (f, label) in enumerate(PARTS):
        p = topic / f
        if not p.exists():
            continue
        txt = re.sub(r"^---\n.*?\n---\n", "", p.read_text(encoding="utf-8"), flags=re.S)
        decks = []
        rendered = md.reset().convert(hide_answers(txt, decks))
        for k, run in enumerate(decks):
            hd = f"Cards in this section: {len(run)}"
            rendered = re.sub(rf"<p>@@DECK{k}@@</p>|@@DECK{k}@@", lambda m, run=run, i=i, k=k, hd=hd: deck_html(run, f"deck-{i}-{k}", hd), rendered, count=1)
        n_inplace += len(decks)
        nav.append(f'<a href="#p{i}">{html.escape(label)}</a>')
        secs.append(f'<section id="p{i}"><div class="file">{f}</div>{rendered}</section>')
    (out / "index.html").write_text(page(title, "".join(secs), banner, f"<nav>{''.join(nav)}</nav>", diagrams=True), encoding="utf-8")
    (out / "flipdeck.html").write_text(page(title + ": flashcards", f"<h2>Flashcards ({len(cards)})</h2>" + deck_html(cards, "deck-all", "All cards"), banner), encoding="utf-8")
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
    lib = Path(__file__).resolve().parent.parent / "vendor" / "mermaid" / "mermaid.min.js"
    if lib.exists():                                        # bundled copy for offline reading (tools/fetch_mermaid.py); otherwise the page falls back to the public CDN
        (out / "vendor").mkdir(exist_ok=True)
        shutil.copy(lib, out / "vendor" / "mermaid.min.js")
        for extra in ("LICENSE", "SOURCE.txt"):
            if (lib.parent / extra).exists():
                shutil.copy(lib.parent / extra, out / "vendor" / extra)
    if sh.exists():
        shutil.copy(sh, out / "START-HERE.md")
    if (topic / "data").is_dir():
        shutil.copytree(topic / "data", out / "data", dirs_exist_ok=True)
    print(f"edition: {out}  ({len(cards)} cards, {n_inplace} in-place decks; index.html {(out / 'index.html').stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
