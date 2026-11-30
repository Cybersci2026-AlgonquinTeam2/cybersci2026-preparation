#!/usr/bin/env python3
"""Validate topic specs before any topic is written against them (control plane: no model, no judgement about teaching).

    python tools/spec_check.py SPEC.json [SPEC.json ...] [--against EXISTING_SPEC_DIR]
A spec passes only if every check below passes. What is checked and why:
  shape        the same keys as the reference spec; id like K-XXX00 and equal to the file name; level L1, L2 or L3; five distinct lab questions
  data         every data file is one the shared fixture generator writes (a topic may not invent a file: data/ holds only fixture files); non-empty descriptions
  tools        allowed_tools are all on the sandbox allow-list; every pack source is an installed program that is also allowed (or printf); make_pack.py builds a pack
  isolation    must_not_contain is exactly the fixture files the topic does not use
  safety       the avoid list states no security tool, no attack technique and no network access
  originality  the id, title and lab questions are new, and the focus does not overlap an existing spec's focus by more than 50 percent of content words
Whether the questions are good, answerable or interesting is NOT checked here: the gate runs the labs and a review reads them.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import kitconfig  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("specs", nargs="+")
ap.add_argument("--answers", help="directory with ID.answers.txt: five shell commands per spec, one per lab question; each must run on the fixture and print something")
ap.add_argument("--against", help="directory of existing specs to compare with (default: example/spec next to this tool)")
a = ap.parse_args()
kit = Path(__file__).resolve().parent.parent
cfg = kitconfig.load()
against = Path(a.against) if a.against else kit / "example" / "spec"
REF_KEYS = set(json.loads((against / "K-LOG01.json").read_text(encoding="utf-8")))
FIXTURES = {"sales.csv", "access.log", "messy.csv", "procs.txt", "events.json", "users_old.txt", "users_new.txt"}
STOP = set("the a an and or of to in on for with is are was be as at by it this that from can you your if not do does how what when which then than so but also each any all one two into out only just more most such use used using have has had will would should could may might its their there these those them they we our i".split())
words = lambda s: {w for w in re.findall(r"[a-z][a-z0-9]{3,}", s.lower()) if w not in STOP}  # noqa: E731

existing = {}
for p in against.glob("K-*.json"):
    existing[p.stem] = json.loads(p.read_text(encoding="utf-8"))
batch = {}
for sp in a.specs:                                                   # specs checked together are also compared with each other
    try:
        batch[Path(sp).stem] = json.loads(Path(sp).read_text(encoding="utf-8"))
    except Exception:
        pass
failed_any = False
fix = None
if a.answers:
    import tempfile
    fix = tempfile.mkdtemp()
    subprocess.run([sys.executable, str(kit / "example" / "data" / "make_sample.py"), fix], check=True, capture_output=True)
for sp in a.specs:
    p = Path(sp)
    problems = []
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"{p.name}: FAIL  not valid JSON: {e}")
        failed_any = True
        continue
    if set(s) != REF_KEYS:
        problems.append(f"keys differ from the reference: missing {sorted(REF_KEYS - set(s))}, extra {sorted(set(s) - REF_KEYS)}")
    sid = str(s.get("id", ""))
    if not re.fullmatch(r"K-[A-Z]{3}\d{2}", sid) or sid != p.stem:
        problems.append(f"id {sid!r} must look like K-ABC01 and equal the file name {p.stem!r}")
    others = {k: v for k, v in {**existing, **batch}.items() if k != sid}
    if sid in existing and Path(against / f"{sid}.json").resolve() != p.resolve() and sid not in batch:
        problems.append(f"id {sid} already exists")
    if s.get("level") not in ("L1", "L2", "L3"):
        problems.append("level must be L1, L2 or L3")
    if any(str(s.get("title", "")).strip().lower() == str(v.get("title", "")).strip().lower() for v in others.values()):
        problems.append("title repeats an existing spec")
    for k, mn in (("focus", 80), ("audience", 30), ("title", 12)):
        if len(str(s.get(k, "")).strip()) < mn:
            problems.append(f"{k} is shorter than {mn} characters")
    data = s.get("data", {})
    if not isinstance(data, dict) or not data:
        problems.append("data must name at least one fixture file")
        data = {}
    for f, d in data.items():
        if f not in FIXTURES:
            problems.append(f"data file {f!r} is not a fixture file (allowed: {sorted(FIXTURES)}); a topic may not invent data")
        if len(str(d).strip()) < 40:
            problems.append(f"description of {f} is shorter than 40 characters")
    if s.get("data_script") != "example/data/make_sample.py":
        problems.append("data_script must be example/data/make_sample.py")
    qs = s.get("lab_questions", [])
    if not (isinstance(qs, list) and len(qs) == 5 and len(set(map(str.lower, map(str, qs)))) == 5 and all(len(str(q)) >= 15 for q in qs)):
        problems.append("lab_questions must be five distinct questions of at least 15 characters")
    ex_q = {str(q).lower() for v in others.values() for q in v.get("lab_questions", [])}
    dup_q = [q for q in qs if str(q).lower() in ex_q]
    if dup_q:
        problems.append(f"lab questions repeat existing ones: {dup_q[:2]}")
    tools = s.get("allowed_tools", [])
    bad_t = [t for t in tools if t not in cfg["labs"]["allow"]]
    if len(tools) < 3 or bad_t:
        problems.append(f"allowed_tools needs at least 3 programs, all on the sandbox allow-list; not allowed: {bad_t}")
    srcs = s.get("pack_sources", [])
    if len(srcs) < 3:
        problems.append("pack_sources needs at least 3 entries")
    for src in srcs:
        t = src.get("tool", "")
        if src.get("type") != "command_help" or not shutil.which(t) or (t not in tools and t != "printf"):
            problems.append(f"pack source {src} must be command_help of an installed program that is in allowed_tools")
    if len(s.get("keywords", [])) < 6:
        problems.append("keywords needs at least 6 entries")
    want_mnc = sorted(FIXTURES - set(data))
    if sorted(s.get("must_not_contain", [])) != want_mnc:
        problems.append(f"must_not_contain must be exactly the fixture files the topic does not use: {want_mnc}")
    avoid = " ".join(s.get("avoid", [])).lower()
    for need in ("security tool", "attack technique", "network access"):
        if need not in avoid:
            problems.append(f"avoid must state: {need}")
    mine = words(str(s.get("focus", "")))
    for k, v in others.items():
        theirs = words(str(v.get("focus", "")))
        j = len(mine & theirs) / max(len(mine | theirs), 1)
        if j > 0.5:
            problems.append(f"focus overlaps {k} by {int(j * 100)}% of content words")
    if a.answers:
        import gatelib as L
        af = Path(a.answers) / f"{p.stem}.answers.txt"
        cmds = [x.strip() for x in af.read_text(encoding="utf-8").splitlines() if x.strip()] if af.exists() else []
        if len(cmds) != 5:
            problems.append(f"{af.name} must hold exactly five answer commands (one per lab question), found {len(cmds)}")
        else:
            bad = L.run_inline(cmds, fix, cfg)
            if bad:
                problems.append(f"{len(bad)} answer command(s) do not run on the fixture and print something, e.g. {bad[0]}")
            if any(c.split()[0] not in tools for c in cmds if c.split()):
                problems.append("an answer command starts with a program that is not in allowed_tools")
    if not problems:
        r = subprocess.run([sys.executable, str(kit / "tools" / "make_pack.py"), str(p)], capture_output=True, text=True, timeout=120)
        n = len(r.stdout.split())
        if r.returncode != 0 or n < 800:
            problems.append(f"make_pack.py failed or built a pack under 800 words ({n}): {r.stderr.strip()[:120]}")
    if problems:
        failed_any = True
        print(f"{p.name}: FAIL")
        for x in problems:
            print("   -", x)
    else:
        print(f"{p.name}: PASS  ({len(data)} data file(s), {len(tools)} tools, pack ok)")
sys.exit(1 if failed_any else 0)
