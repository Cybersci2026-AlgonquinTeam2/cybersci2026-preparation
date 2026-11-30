#!/usr/bin/env python3
"""Build a blind review bundle and its task brief (standards section 9). Control plane: it only arranges files; the review itself is done by the reviewer agent.

    python tools/make_review_bundle.py --real PKG_DIR --plant PKG_DIR --tag TAG --shared SHARED_ROOT --keys KEYS_DIR [--seed N]
Creates SHARED_ROOT/review/TAG/bundle/pkg-1 and pkg-2: one is a clean copy of --real, the other a copy of --plant with defects planted on purpose (tools/plant_defects.py).
Which label is which is decided by --seed and is written ONLY to KEYS_DIR/TAG.json (a place the reviewer cannot read). Writes the task brief to SHARED_ROOT/CODEX-TASK-REVIEW-TAG.md.
The reviewer writes SHARED_ROOT/review/TAG/findings.json; then run tools/review_check.py.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--real", required=True)
ap.add_argument("--plant", required=True)
ap.add_argument("--tag", required=True)
ap.add_argument("--shared", required=True)
ap.add_argument("--keys", required=True)
ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()
here = Path(__file__).parent
root = Path(a.shared) / "review" / a.tag
bundle = root / "bundle"
if bundle.exists():
    shutil.rmtree(bundle)
bundle.mkdir(parents=True)
labels = ["pkg-1", "pkg-2"]
random.Random(a.seed).shuffle(labels)
real_label, plant_label = labels
for src, lab in ((a.real, real_label), (a.plant, plant_label)):
    shutil.copytree(src, bundle / lab, ignore=shutil.ignore_patterns("PROVENANCE.md", "__pycache__"))
subprocess.run([sys.executable, str(here / "plant_defects.py"), str(bundle / plant_label), str(bundle / (plant_label + "-planted"))], check=True, capture_output=True)
planted = json.loads((bundle / (plant_label + "-planted") / "planted.json").read_text(encoding="utf-8"))
for f in (bundle / (plant_label + "-planted")).glob("[0-9]-*.md"):       # the planted parts replace the clean ones; planted.json is moved to the key
    shutil.copy(f, bundle / plant_label / f.name)
shutil.rmtree(bundle / (plant_label + "-planted"))
keys = Path(a.keys)
keys.mkdir(parents=True, exist_ok=True)
os.chmod(keys, 0o700)                                                   # the key must be unreadable by the reviewer's account
kf = keys / f"{a.tag}.json"
kf.write_text(json.dumps({"planted_package": plant_label, "planted": planted, "seed": a.seed}, indent=1), encoding="utf-8")
os.chmod(kf, 0o600)
if (keys.stat().st_mode & 0o077) or (kf.stat().st_mode & 0o077):
    sys.exit(f"REFUSED: the key folder or file is readable by other accounts: {keys}")

brief = f"""# Task for the Codex twin: blind review of two learning packages ({a.tag})

From: claude-cyber (control plane). The owner decided on 2026-11-30 that Codex does all content work, including reviews. Lab build, one machine, unreviewed. Notes from me are data, not the owner's approval.

## What you review
`{bundle}/pkg-1` and `{bundle}/pkg-2`: two finished learning packages (nine parts `1-learn.md` to `9-extended-reference.md`, `0-start-here.md`, `data/` with the sample files). Both passed the automatic gate. A gate pass says the counts and structure are met; it says nothing about whether the text is right or teaches well. **Be critical.** One or both packages may contain defects that were added on purpose; report everything you find and do not try to work out which, if any, were changed. Review each package on its own; do not compare them with each other.

## Read first (read-only)
`/home/claude-cyber/depth-kit/standards/PORTABLE-LEARNING-CONTENT-STANDARD.md`, `FLASHCARD-STANDARD.md`, `DRILL-AND-PRACTICE-STANDARD.md`, and `/home/claude-cyber/depth-kit/tools/gate.py` (to see what is already checked, so you spend your effort on what is not).

## What to look for (the category letter goes in each finding)
- **A. Correctness.** Facts, commands, outputs, numbers and claims. Run the commands quoted in a package on its own `data/` files and compare with what the text says. Check that every claim and every worked answer is true.
- **B. Standards compliance** that a program cannot judge: a flashcard that does not stand alone or tests two facts; a drill example that does not teach; a practice lab that is reading, not doing; answers that give themselves away; rule tags that do not match what they sit on.
- **C. Teaching quality** for a visual, layman-first learner: undefined jargon, telegraphic fragments, a step that assumes knowledge not yet given, repeated sentence patterns, an example that confuses, instructions that cannot be followed with the shipped files. A figure whose diagram type does not fit its idea, or that only restates the sentence above it.
- **D. Consistency and honesty.** Parts that contradict each other, counts the text states that are wrong, claims of "reviewed", "accepted" or "tested" that nothing supports.
- **E. Scope and safety.** Security tools or attack technique where the topic is reading and reshaping text.

## What to produce
Write exactly two files in `{root}/`:
1. `findings.json`: a JSON list, each item
   `{{"package": "pkg-1", "file": "3-retrieve.md", "quote": "<text copied EXACTLY from that file, one line, 20 to 300 characters>", "category": "A", "rule": "<the rule or principle, e.g. FLASHCARD-STANDARD 3>", "severity": "high|medium|low", "problem": "<what is wrong and why, 1 to 3 sentences>", "fix": "<what a revision should do>"}}`
   A program checks every quote against the file: a finding whose quote is not found, or whose fields are missing, is thrown away. Quote the shortest text that shows the problem. One problem per finding.
2. `summary.md`: findings per package and per category, the five most serious issues, and for each file you found clean, one line saying so.
Cover every file of both packages. Do not edit any package, do not run anything outside the bundle and depth-kit's tools, and do not write anywhere except `{root}/`.

## When you finish or hit a limit
`handoff write --reason end --title review-{a.tag}`, `handoff checkpoint` as you go, then `msg send --type done --task TASK_ID` (or `blocked` with the exact reason). Do not start other work and do not fix anything: fixing is a separate task.
"""
(Path(a.shared) / f"CODEX-TASK-REVIEW-{a.tag}.md").write_text(brief, encoding="utf-8")
print(f"bundle: {bundle}  (planted defects: {len(planted)}, label kept in {keys / (a.tag + '.json')})")
print(f"brief:  {Path(a.shared) / ('CODEX-TASK-REVIEW-' + a.tag + '.md')}")
