#!/usr/bin/env python3
"""Repair pass (standards section 11): regenerate only the units that fail, with their failures written into the prompt.

    python tools/repair.py --spec SPEC --seed SEED --pack PACK --data DATA --out OUTDIR --cand 1 [--rounds 2] [--best-of 2] [--model M] [--url U] [--cpu]
OUTDIR/cand-NN/units/*.json are the unit checkpoints written by gen.py. Each round:
  1. re-check every unit (heading, banned words, allowed lab commands, copying, required counts, length, topic fit, claim rows and quotes);
  2. regenerate the failing units only, with the failure list appended to the prompt (gen.py --redo --feedback);
  3. keep the old text of a unit if the new one has more failures than the old one;
  4. fill lab outputs and run the gate; stop when it passes or nothing is left to repair.
Everything is recorded in OUTDIR/repair-log.json. A unit that cannot be repaired stays failing; nothing is promoted or hidden.
"""
import argparse
import re
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gatelib as L  # noqa: E402
import kitconfig  # noqa: E402
from gen import CORE, EXT, chat, seed_units, unit_checks  # noqa: E402
import fixers  # noqa: E402
import mastery  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--spec", required=True)
ap.add_argument("--seed", required=True)
ap.add_argument("--pack", required=True)
ap.add_argument("--data", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--cand", type=int, default=1)
ap.add_argument("--rounds", type=int, default=2)
ap.add_argument("--best-of", type=int, default=2)
ap.add_argument("--model")
ap.add_argument("--url")
ap.add_argument("--cpu", action="store_true")
ap.add_argument("--threads", type=int, default=32)
ap.add_argument("--config")
a = ap.parse_args()
cfg = kitconfig.load()
here = Path(__file__).parent
out = Path(a.out)
topic = out / f"cand-{a.cand:02d}"
units_dir = topic / "units"
spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
pack_norm = L.norm(Path(a.pack).read_text(encoding="utf-8", errors="ignore"))
core_ex, ext_ex = seed_units(a.seed)


def meta(name):
    kind = "core" if name.startswith("core") else "ext"
    n = int(name[len(kind):])
    if kind == "core":
        title, words, how, checks = CORE[n]
        return f"## {n}. {title}", words, checks, core_ex.get(n, ""), how
    _f, title, words, how, checks = EXT[n]
    return f"# {title}", words, checks, ext_ex.get(n, ""), how


extra_tags = {}
TAG = re.compile(r"[{]([AVP])([0-9]+)[}]")


def assign_missing_tags():
    """Rules the whole topic does not yet carry are given to the unit that owns them: the unit whose instruction names the tag, else the seed unit that carries it."""
    cat = kitconfig.rule_catalog(cfg)
    app = kitconfig.applicable_rules(cfg)
    have = set()
    for f in units_dir.glob("*.json"):
        have |= {(m.group(1), int(m.group(2))) for m in TAG.finditer(json.loads(f.read_text(encoding="utf-8"))["text"])}
    owners = {}
    for n, (_t, _w, how, _c) in CORE.items():
        for m in TAG.finditer(how):
            owners.setdefault((m.group(1), int(m.group(2))), f"core{n}")
    for n, (_f, _t, _w, how, _c) in EXT.items():
        for m in TAG.finditer(how):
            owners.setdefault((m.group(1), int(m.group(2))), f"ext{n}")
    for n, txt in core_ex.items():
        for m in TAG.finditer(txt):
            owners.setdefault((m.group(1), int(m.group(2))), f"core{n}")
    for n, txt in ext_ex.items():
        for m in TAG.finditer(txt):
            owners.setdefault((m.group(1), int(m.group(2))), f"ext{n}")
    notes = {}
    for k in "AVP":
        for i in sorted(int(x) for x in app[k]):
            if (k, i) not in have and (k, i) in owners:
                u = owners[(k, i)]
                tag = "{" + f"{k}{i}" + "}"
                extra_tags.setdefault(u, [])
                if tag not in extra_tags[u]:
                    extra_tags[u].append(tag)
                notes.setdefault(u, []).append(f"the topic does not yet use rule {tag} ({cat[k][str(i)][0]}): add an element in this unit that implements it and write the tag {tag} on it")
    (out / "extra-tags.json").write_text(json.dumps(extra_tags, indent=1), encoding="utf-8")
    return notes


def unit_failures():
    res = {}
    for f in sorted(units_dir.glob("*.json")):
        name = f.stem
        heading, words, checks, example, how = meta(name)
        text = json.loads(f.read_text(encoding="utf-8"))["text"]
        res[name] = unit_checks(text, heading, checks, example, cfg, words, spec, pack_norm, how, extra_tags.get(name, ()))
    return res


def apply_fixers():
    """Free repairs on every checkpoint: sanitize (no model) and the mastery rows (one short model call per missing row)."""
    url = a.url or cfg["models"]["ollama_url"]
    model = a.model or cfg["models"]["drafter"]
    extra = {"num_gpu": 0, "num_thread": a.threads} if a.cpu else None
    total = {}
    for f in sorted(units_dir.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        text, fx = fixers.sanitize(d["text"], cfg, pack_norm, set(spec["data"]))
        if f.stem == "core14":
            text, n = mastery.fill_mastery(text, spec, url, model, cfg["models"]["num_ctx"], chat, extra)
            if n:
                fx["mastery_rows_written_to_template"] = n
        if text != d["text"]:
            d["text"] = text
            d["entry"]["fixes"] = fx
            f.write_text(json.dumps(d, indent=1), encoding="utf-8")
        for k, v in fx.items():
            total[k] = total.get(k, 0) + v
    return total


def gate():
    r = subprocess.run([sys.executable, str(here / "gate.py"), str(topic), "--fill", "--data", a.data, "--pack", a.pack, "--seed", a.seed, "--spec", a.spec, "--json"],
                       capture_output=True, text=True)
    (out / f"cand-{a.cand:02d}.gate.json").write_text(r.stdout, encoding="utf-8")
    d = json.loads(r.stdout)
    return d, [c["name"] for c in d["checks"] if c["level"] == "FAIL" and not c["ok"]]


def gen(redo, feedback, rnd):
    fb = out / f"feedback-r{rnd}.json"
    fb.write_text(json.dumps(feedback, indent=1), encoding="utf-8")
    cmd = [sys.executable, str(here / "gen.py"), "--spec", a.spec, "--seed", a.seed, "--pack", a.pack, "--out", str(out), "--n", "1", "--start", str(a.cand),
           "--best-of", str(a.best_of), "--round", str(rnd), "--threads", str(a.threads)]
    if redo:
        cmd += ["--redo", ",".join(redo), "--feedback", str(fb)]
    if extra_tags:
        cmd += ["--extra-tags", str(out / "extra-tags.json")]
    for flag, val in (("--model", a.model), ("--url", a.url), ("--config", a.config)):
        if val:
            cmd += [flag, val]
    if a.cpu:
        cmd.append("--cpu")
    subprocess.run(cmd, check=True)


log = []
fixed = apply_fixers()
print("mechanical fixes:", fixed)
gen([], {}, 0)                                   # no model calls: every unit is checkpointed, this only reassembles the files
before = unit_failures()
d, gfail = gate()
log.append({"round": 0, "mechanical_fixes": fixed, "units_failing": {k: v for k, v in before.items() if v}, "gate_failed": len(gfail), "gate_failed_checks": gfail, "words": d["words"]})
print(f"round 0: {sum(1 for v in before.values() if v)} units failing, gate failed {len(gfail)} checks, {d['words']} words")
for rnd in range(1, a.rounds + 1):
    notes = assign_missing_tags()
    before = unit_failures()
    bad = {k: v for k, v in before.items() if v}
    for u, ns in notes.items():
        bad.setdefault(u, [])
        bad[u] = bad[u] + [x for x in ns if x not in bad[u]]
    if d["pass"] or not bad:
        break
    snap = {k: (units_dir / f"{k}.json").read_text(encoding="utf-8") for k in bad}
    gen(sorted(bad), bad, rnd)
    after = unit_failures()
    reverted = []
    for k in bad:
        placeholder = "[unit not generated" in json.loads((units_dir / f"{k}.json").read_text(encoding="utf-8"))["text"]
        if placeholder or len(after[k]) > len(bad[k]):          # a worse rewrite, or a placeholder from a failed call, is never kept
            (units_dir / f"{k}.json").write_text(snap[k], encoding="utf-8")
            reverted.append(k)
    if reverted:
        gen([], {}, rnd)                          # no model calls: every unit is checkpointed, this only reassembles the files
        after = unit_failures()
    d, gfail = gate()
    log.append({"round": rnd, "regenerated": sorted(bad), "reverted_worse": reverted, "units_failing": {k: v for k, v in after.items() if v},
                "gate_failed": len(gfail), "gate_failed_checks": gfail, "words": d["words"]})
    print(f"round {rnd}: regenerated {len(bad)} units ({len(reverted)} reverted), {sum(1 for v in after.values() if v)} still failing, gate failed {len(gfail)} checks, {d['words']} words")
    before = after
(out / "repair-log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
sys.exit(0 if d["pass"] else 1)
