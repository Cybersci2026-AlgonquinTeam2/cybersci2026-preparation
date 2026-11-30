#!/usr/bin/env python3
"""Validate a reviewer's findings and score the planted-defect control (standards section 9). Control plane: no model, no judgement about the page.

    python tools/review_check.py FINDINGS.json --bundle BUNDLE_DIR --key KEY.json [--min-recall 0.5] [--out VALIDATION.json]
FINDINGS.json is a list of {package, file, quote, category, rule, severity, problem, fix}. A finding is VALID only if the package and file exist in the bundle,
its quote (20 to 400 characters) is an exact substring of that file (whitespace-normalised), and category, severity, rule and problem are filled in.
Invalid findings are discarded and counted; they never reach a revision task.
KEY.json (kept where the reviewer cannot read it) names the planted package and the planted defects (from plant_defects.py). A planted defect counts as found when
a valid finding on the planted package, in the same file, quotes text within a few lines of the planted line. recall = found / planted.
Exit 0 only if recall >= --min-recall: a reviewer that cannot find defects planted on purpose is not trusted on the rest.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gatelib as L  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("findings")
ap.add_argument("--bundle", required=True)
ap.add_argument("--key", required=True)
ap.add_argument("--min-recall", type=float, default=0.5)
ap.add_argument("--out")
a = ap.parse_args()
bundle = Path(a.bundle)
key = json.loads(Path(a.key).read_text(encoding="utf-8"))
try:
    raw = json.loads(Path(a.findings).read_text(encoding="utf-8"))
except Exception as e:
    sys.exit(f"findings file is not valid JSON: {e}")
if not isinstance(raw, list):
    sys.exit("findings must be a JSON list")

texts = {}
for pkg in sorted(p for p in bundle.iterdir() if p.is_dir() and p.name.startswith("pkg-")):
    for f in pkg.glob("*.md"):
        texts[(pkg.name, f.name)] = f.read_text(encoding="utf-8")
norm = {k: L.norm(v) for k, v in texts.items()}

valid, discarded = [], Counter()
for f in raw:
    if not isinstance(f, dict):
        discarded["not an object"] += 1
        continue
    pk, fn, q = f.get("package"), f.get("file"), str(f.get("quote", ""))
    if (pk, fn) not in texts:
        discarded["package or file not in the bundle"] += 1
    elif not 20 <= len(q.strip()) <= 400:
        discarded["quote length outside 20 to 400 characters"] += 1
    elif L.norm(q) not in norm[(pk, fn)]:
        discarded["quote is not in the file"] += 1
    elif f.get("severity") not in ("high", "medium", "low") or f.get("category") not in ("A", "B", "C", "D", "E") or len(str(f.get("rule", "")).strip()) < 3 or len(str(f.get("problem", "")).strip()) < 15:
        discarded["category, severity, rule or problem missing"] += 1
    else:
        valid.append(f)

planted_pkg, planted = key["planted_package"], key["planted"]
hits = []
for d in planted:
    lines = texts[(planted_pkg, d["file"])].splitlines()
    lo, hi = max(d["line_after_edit"] - 6, 0), d["line_after_edit"] + 7
    window = L.norm("\n".join(lines[lo:hi]))
    m = [f for f in valid if f["package"] == planted_pkg and f["file"] == d["file"] and L.norm(str(f["quote"])) in window]
    hits.append((d["kind"], bool(m)))
recall = sum(1 for _, ok in hits if ok) / max(len(hits), 1)
files_with = {(f["package"], f["file"]) for f in valid}
res = {
    "findings_submitted": len(raw), "valid": len(valid), "discarded": dict(discarded),
    "valid_by_package": dict(Counter(f["package"] for f in valid)), "valid_by_severity": dict(Counter(f["severity"] for f in valid)),
    "valid_by_category": dict(Counter(f["category"] for f in valid)),
    "files_with_no_finding": sorted(f"{p}/{n}" for (p, n) in texts if (p, n) not in files_with),
    "planted": len(planted), "planted_found": [k for k, ok in hits if ok], "planted_missed": [k for k, ok in hits if not ok],
    "recall": round(recall, 2), "min_recall": a.min_recall, "trusted": recall >= a.min_recall,
}
if a.out:
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    Path(a.out).with_name("valid-findings.json").write_text(json.dumps(valid, indent=1), encoding="utf-8")
print(json.dumps(res, indent=1))
sys.exit(0 if res["trusted"] else 1)
