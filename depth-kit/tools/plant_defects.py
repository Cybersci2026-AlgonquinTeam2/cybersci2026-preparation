#!/usr/bin/env python3
"""Copy a topic folder and plant known defects in it (for the Critic's planted-defect control, standards section 9).

    python tools/plant_defects.py TOPIC_DIR OUT_DIR   -> writes OUT_DIR/*.md and OUT_DIR/planted.json
Defect kinds: quiz-verdict-flipped, hint-4-removed, claim-with-unrelated-quote, sentence-negated, off-topic-sentence, skip-word-inserted, and three that need running a command to find: card-answer-wrong, drill-example-wrong, start-here-count-wrong.
Defects in the same file are planted at least 15 lines apart so one finding cannot be credited to two defects.
"""
import json
import re
import shutil
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
for f in src.glob("[0-9]-*.md"):
    shutil.copy(f, dst / f.name)
planted = []
used = {}   # file -> line indexes already edited
PROSE = r"^[A-Z][^|`#>*\-].{60,}\.$"


def free(i, blocked, gap=15):
    return all(abs(i - b) >= gap for b in blocked)


def edit(fname, fn, kind):
    p = dst / fname
    if not p.exists():
        return
    lines = p.read_text(encoding="utf-8").splitlines()
    r = fn(lines, used.get(fname, []))
    if r is None:
        return
    idx, new, old = r
    if new is None:
        del lines[idx]
        marker = lines[min(idx, len(lines) - 1)]
    else:
        lines[idx] = new
        marker = new
    used.setdefault(fname, []).append(idx)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    planted.append({"kind": kind, "file": fname, "line_after_edit": idx, "anchor_text": marker[:200], "original": old[:200]})


def flip_verdict(lines, blocked):
    for i, ln in enumerate(lines):
        if re.match(r"\s*- \([A-D]\) .* — right:", ln) and free(i, blocked):
            return i, ln.replace("— right:", "— wrong:", 1), ln
        if re.match(r"\s*- \([A-D]\) .* — Correct\.", ln) and free(i, blocked):          # the shape agents write
            return i, ln.replace("— Correct.", "— Incorrect.", 1), ln


def drop_hint4(lines, blocked):
    for i, ln in enumerate(lines):
        if re.match(r"\s*- Hint 4", ln) and free(i, blocked):
            return i, None, ln


def bad_claim(lines, blocked):
    for i, ln in enumerate(lines):
        m = re.match(r"\| (C\d+) \| (.*?) \| VERIFY \| (Run|Not run) \| (.*) \|$", ln)
        if m and free(i, blocked):
            q = '"The weather in the northern region was mild for most of the autumn season."'
            return i, f"| {m.group(1)} | {m.group(2)} | {q} | Read | {m.group(4)} |", ln


def negate(lines, blocked):
    for i, ln in enumerate(lines):
        if re.match(PROSE, ln) and len(ln) < 230 and " is " in ln and i > 40 and free(i, blocked):
            return i, ln.replace(" is ", " is not ", 1), ln


def off_topic(lines, blocked):
    for i, ln in enumerate(lines):
        if re.match(PROSE, ln) and i > 5 and free(i, blocked):
            return i, ln + " The mitochondria is the powerhouse of the cell and was first described in the nineteenth century.", ln


def skip_word(lines, blocked):
    for i, ln in enumerate(lines):
        if re.match(PROSE, ln) and i > 12 and free(i, blocked):
            return i, ln + " This is obviously the only correct way to do it.", ln


def _bump(s):
    """Change the first digit of s so the number is different but still plausible."""
    for k, ch in enumerate(s):
        if ch.isdigit():
            return s[:k] + str((int(ch) + 3) % 10) + s[k + 1:]
    return s


def card_wrong(lines, blocked):
    """A flashcard whose front quotes a command and whose back is a backticked number: change a digit of the answer (checkable by running the command)."""
    for i, ln in enumerate(lines):
        m = re.match(r"^(- \[\w+\]\[\w+\] Front: .*`[^`]+`.* Back: )`([^`]*\d[^`]*)`(.*)$", ln)
        if m and free(i, blocked) and _bump(m.group(2)) != m.group(2):
            return i, f"{m.group(1)}`{_bump(m.group(2))}`{m.group(3)}", ln


def drill_wrong(lines, blocked):
    """A drill example that says what a command prints: change a digit of the printed result (checkable by running the command)."""
    for i, ln in enumerate(lines):
        m = re.match(r"^(\d+\. \*\*Drill\*\* \*Example\.\*.*? prints? `)([^`]*\d[^`]*)(`.*)$", ln)
        if m and free(i, blocked) and _bump(m.group(2)) != m.group(2):
            return i, f"{m.group(1)}{_bump(m.group(2))}{m.group(3)}", ln


def start_wrong(lines, blocked):
    """The start page's table of data files states a line count: make it wrong (checkable with wc -l)."""
    for i, ln in enumerate(lines):
        m = re.match(r"^(\| `data/[^`]+` \|.*?, )(\d+)( lines.*)$", ln)
        if m and free(i, blocked):
            return i, f"{m.group(1)}{int(m.group(2)) + 7}{m.group(3)}", ln


edit("3-retrieve.md", flip_verdict, "quiz-verdict-flipped")
edit("3-retrieve.md", card_wrong, "card-answer-wrong")
edit("8-practice-bank.md", drill_wrong, "drill-example-wrong")
edit("0-start-here.md", start_wrong, "start-here-count-wrong")
edit("2-do.md", drop_hint4, "hint-4-removed")
edit("5-reference.md", bad_claim, "claim-with-unrelated-quote")
edit("1-learn.md", negate, "sentence-negated")
edit("4-transfer.md", off_topic, "off-topic-sentence")
edit("1-learn.md", skip_word, "skip-word-inserted")
(dst / "planted.json").write_text(json.dumps(planted, indent=1), encoding="utf-8")
print(f"planted {len(planted)} defects: {[p['kind'] for p in planted]}")
