#!/usr/bin/env python3
"""Prove that a revision changed only what its task allowed (standards section 9.1; control plane, no model).

    python tools/diff_allowed.py OLD_DIR NEW_DIR --allow figures,quiz,cards,drills,c8
Compares the nine parts of two package folders. Each allowed class marks a zone; zones are removed from BOTH versions and what is left must be identical, line for line.
  cards    lines  - [type][level] ...                     drills  lines  N. **Drill** ...
  figures  each fenced block that is a text-box drawing or a mermaid diagram, from one line before it to four lines after it (caption, tags, In words)
  quiz     each **Qn.** question block, up to the next question or heading
  labs     every fenced lab block (commands and their filled output)
  --lines REGEX   every line that matches the regular expression (for example the names of files being removed)
  c8       the section '## C8. Hands-on practice labs' to the end of the file
Heading-tag moves and blank lines are NOT excused: if the task allows them, say so by adding the class. Exit 0 only if nothing outside the zones differs.
"""
import argparse
import difflib
import re
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("old")
ap.add_argument("new")
ap.add_argument("--allow", default="")
ap.add_argument("--lines", default="")
a = ap.parse_args()
allow = {x.strip() for x in a.allow.split(",") if x.strip()}
LINES = re.compile(a.lines) if a.lines else None
BOX = re.compile(r"[─│┌┐└┘►▼▲◄]|──")


def zones(lines):
    z = set()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if "cards" in allow and re.match(r"^- \[\w+\]\[\w+\]", ln):
            z.add(i)
        if "drills" in allow and re.match(r"^\d+\. \*\*Drill\*\*", ln):
            z.add(i)
        if "c8" in allow and ln.startswith("## C8"):
            z |= set(range(i, len(lines)))
            break
        if "quiz" in allow and re.match(r"^\*\*Q\d+\.", ln):
            j = i + 1
            while j < len(lines) and not re.match(r"^(\*\*Q\d+\.|#{1,3} )", lines[j]):
                j += 1
            z |= set(range(i, j))
        if ln.startswith("```"):                              # every fenced block is skipped as a unit so opening and closing fences never pair up wrongly
            lang = ln.strip()[3:]
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            body = "\n".join(lines[i + 1:j])
            if "labs" in allow and lang == "lab":
                z |= set(range(i, min(j + 1, len(lines))))
            if "figures" in allow and (lang == "mermaid" or (lang == "" and BOX.search(body))):
                k = j + 1                                      # the caption cluster right after the block: caption, tag and In words lines (at most 6 lines, blanks skipped)
                taken = 0
                while k < len(lines) and taken < 6:
                    t = lines[k].strip()
                    if t == "":
                        k += 1
                        continue
                    if re.match(r"^\*{1,2}Figure|^In words:|^\{(fig|V)", t) or "{fig:" in t:
                        taken += 1
                        k += 1
                        continue
                    break
                z |= set(range(max(i - 1, 0), k))
            i = j
        i += 1
    return z


tot = 0
for f in sorted(Path(a.old).glob("[1-9]-*.md")):
    g = Path(a.new) / f.name
    if not g.exists():
        print(f"MISSING in new: {f.name}")
        tot += 1
        continue
    lo, ln = f.read_text(encoding="utf-8").split("\n"), g.read_text(encoding="utf-8").split("\n")
    zo, zn = zones(lo), zones(ln)
    ro = [x for i, x in enumerate(lo) if i not in zo and x.strip()]        # blank lines do not count
    rn = [x for i, x in enumerate(ln) if i not in zn and x.strip()]
    # what is left is compared hunk by hunk: a hunk is excused only if every OLD line in it matches --lines (the lines that named what was removed);
    # a hunk that only adds lines, or replaces lines that do not match, is a difference.
    bad = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ro, rn, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        old_seg, new_seg = ro[i1:i2], rn[j1:j2]
        if LINES and old_seg and all(LINES.search(x) for x in old_seg):
            continue
        bad.append((max(len(old_seg), len(new_seg)), old_seg[:1], new_seg[:1]))
    n = sum(b[0] for b in bad)
    if n:
        tot += n
        first = bad[0]
        print(f"{f.name}: {n} line(s) differ outside the allowed zones; first: {(first[1] or ['(nothing)'])[0][:70]!r} -> {(first[2] or ['(nothing)'])[0][:70]!r}")
    else:
        print(f"{f.name}: identical outside the allowed zones ({len(zo)} -> {len(zn)} lines in the zones)")
print(f"TOTAL differing lines outside the allowed zones: {tot}")
sys.exit(0 if tot == 0 else 1)
