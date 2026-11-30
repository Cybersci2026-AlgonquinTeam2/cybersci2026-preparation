#!/usr/bin/env python3
"""Count top-up (standards section 11): close the last count shortfalls the gate reports, one small checked piece at a time.

    python tools/topup.py --spec SPEC --pack PACK --data DATA --out OUTDIR --cand 1 --model M --url U [--cpu] [--plan]
Works on the unit checkpoints (OUTDIR/cand-NN/units/*.json) of a candidate that repair.py has already processed. Steps, each checked by code:
  1 labs        remove lab commands that exit non-zero or print nothing (the sandbox decides), drop lab blocks left empty
  2 figures     one ASCII figure per visual rule the topic does not use yet (and enough figures to reach the minimum); the model draws, code checks box characters, width and box count
  3 ladders     a four-tier hint ladder under tasks that have none; code owns the "- Hint 1..4" shape, and any command in a hint must run in the sandbox
  4 mistakes    extra rows for the mistakes table; the class must be one of the configured error classes, the row must not repeat an existing one
  5 quiz        an option whose explanation is shorter than 20 characters gets a one-sentence explanation; the right/wrong mark is kept
  6 other-topic file names inside critique blocks are rewritten onto the topic's own data (the new pipeline must run)
Nothing is written to a unit unless its own check passed. Every change is recorded in OUTDIR/topup-log.json and in the unit's checkpoint ("topup").
--plan only reports what is short and changes nothing. After the steps the files are reassembled (no model call) and the gate is run with --fill.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gatelib as L  # noqa: E402
import kitconfig  # noqa: E402
from gen import chat  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--spec", required=True)
ap.add_argument("--seed", required=True)
ap.add_argument("--pack", required=True)
ap.add_argument("--data", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--cand", type=int, default=1)
ap.add_argument("--model")
ap.add_argument("--url")
ap.add_argument("--cpu", action="store_true")
ap.add_argument("--threads", type=int, default=32)
ap.add_argument("--plan", action="store_true")
ap.add_argument("--config")
a = ap.parse_args()
cfg = kitconfig.load()
T = cfg["thresholds"]
here = Path(__file__).parent
out = Path(a.out)
topic = out / f"cand-{a.cand:02d}"
units_dir = topic / "units"
spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
model, url = a.model or cfg["models"]["drafter"], a.url or cfg["models"]["ollama_url"]
extra = {"num_gpu": 0, "num_thread": a.threads} if a.cpu else None
cat = kitconfig.rule_catalog(cfg)
app = kitconfig.applicable_rules(cfg)
data_desc = "; ".join(f"{f}: {d}" for f, d in spec["data"].items())
DATA_FILES = set(spec["data"])
BOX = re.compile(r"[─│┌┐└┘►▼▲◄]|──")
log = []

units = {}
for f in sorted(units_dir.glob("*.json")):
    units[f.stem] = json.loads(f.read_text(encoding="utf-8"))


def body():
    return "\n".join(u["text"] for u in units.values())


SEED = [100]


def ask(system, user, n_tok=500):
    SEED[0] += 1                                                                   # a retry must not repeat the same sample
    try:
        t, _ = chat(url, model, system, user, cfg["models"]["num_ctx"], 0.3, n_tok, SEED[0], extra)
        return t
    except Exception as e:
        log.append({"step": "model call failed", "error": type(e).__name__})
        return ""


def run_out(cmd):
    """stdout of an allowed command on the sample data, or None if it is not allowed, fails or times out."""
    if not L.allowed(cmd, cfg):
        return None
    with tempfile.TemporaryDirectory() as td:
        for f in Path(a.data).iterdir():
            if f.is_file():
                shutil.copy(f, td)
        try:
            p = L._run(cmd, td, cfg)
        except Exception:
            return None
        return p.stdout if p.returncode == 0 else None


def runs_ok(cmd):
    """The command must be allowed and exit 0 with output on the sample data."""
    o = run_out(cmd)
    return bool(o and o.strip())


def split_pipe(cmd):
    """Split a pipeline at top-level pipes (a pipe inside quotes stays)."""
    parts, cur, q = [], "", ""
    for ch in cmd:
        if q:
            cur += ch
            if ch == q:
                q = ""
        elif ch in "'\"":
            q = ch
            cur += ch
        elif ch == "|":
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    parts.append(cur.strip())
    return [p for p in parts if p]


def arrows_labelled(d):
    """Every arrow carries a label on its own line: ──label──▶ for right arrows, ◄──label── for left, and a word beside ▼ or ▲."""
    for ln in d.splitlines():
        for m in re.finditer(r"[►▶◄◀▼▲]", ln):
            g = m.group(0)
            if g in "►▶":
                ok = re.search(r"─+[ ]*[A-Za-z][^─►▶│┌┐└┘]*[ ]*─+[►▶]", ln)
            elif g in "◄◀":
                ok = re.search(r"[◄◀]─+[ ]*[A-Za-z][^─►▶│┌┐└┘]*[ ]*─+", ln)
            else:
                ok = re.search(r"[▼▲]\s+[A-Za-z]", ln) or re.search(r"[A-Za-z]\s+[▼▲]", ln)
            if not ok:
                return False
    return True


def mark(name, what):
    units[name].setdefault("topup", []).append(what)
    log.append({"unit": name, **what})


# ---------------------------------------------------------------- measure
def figs_count(t):
    return len([b for lang, b in re.findall(r"^```(\w*)\n(.*?)^```$", t, re.S | re.M) if (lang == "" and BOX.search(b)) or lang == "mermaid"])


def measure():
    b = body()
    tags = {(m.group(1), int(m.group(2))) for m in re.finditer(r"\{([AVP])(\d+)\}", b)}
    have_v = {i for k, i in tags if k == "V"}
    miss_v = sorted(int(x) for x in app["V"] if int(x) not in have_v)
    err = "|".join(cfg["error_classes"])
    return {
        "figures": figs_count(b), "figures_min": T["min_figures"],
        "V_have": len(have_v & {int(x) for x in app["V"]}), "V_min": T["min_tags"]["V"], "V_missing": miss_v,
        "ladders": len(re.findall(r"(?m)^\s*- Hint 1", b)), "ladders_min": T["min_hint_ladders"],
        "mistake_rows": len([x for x in b.splitlines() if re.match(rf"\| .* \| .* \| .* \| ({err}) \|$", x)]), "mistake_rows_min": T["min_mistake_rows"],
        "quiz_weak_options": len([x for x in b.splitlines() if re.match(r"\s*- \([A-D]\) ", x) and not re.search(r" — (.{20,})", x)]),
        "other_topic_names": sorted({t for t in spec.get("must_not_contain", []) if re.search(re.escape(t), b, re.I)}),
        "words": len(re.findall(r"\S+", L.strip_code(b))),
    }


before = measure()
print("short before:", json.dumps(before))
if a.plan:
    sys.exit(0)


# ---------------------------------------------------------------- 1 labs
def step_labs():
    for name, u in units.items():
        t, problems = L.fill_lab(u["text"], a.data, cfg)
        bad = {c for c, _ in problems}
        if not bad:
            continue
        new = []
        for ln in u["text"].splitlines():
            if ln.startswith("$ ") and ln[2:] in bad:
                continue
            new.append(ln)
        txt = "\n".join(new) + "\n"
        txt = re.sub(r"```lab\n(.*?)```\n?", lambda m: m.group(0) if any(x.startswith("$ ") for x in m.group(1).splitlines()) else "", txt, flags=re.S)   # drop a lab block left without a command
        u["text"] = txt
        mark(name, {"step": "labs", "removed_commands": sorted(bad)[:8], "count": len(bad)})


# ---------------------------------------------------------------- 2 figures
def figure_for(rule_id):
    """One Mermaid figure (standards/FIGURE-STANDARD.md) for a visual rule; the model writes the diagram, code checks it with gatelib.mermaid_problem."""
    rname = cat["V"][str(rule_id)][0]
    user = (f"Topic: {spec['title']}. Data: {data_desc}.\nDraw ONE Mermaid diagram that shows the visual principle: '{rname}', applied to this topic.\n"
            "Use flowchart, sequenceDiagram or stateDiagram-v2. At most 9 nodes (6 participants in a sequence diagram). EVERY edge carries a label: A[\"input\"] -->|\"filter\"| B[\"result\"]. "
            "Put labels with spaces in double quotes. No HTML, no click handlers.\n"
            "Output exactly: one ```mermaid block, then one line starting 'Figure:' with a caption of at most 18 words, then one line starting 'In words:' with one sentence. Nothing else.")
    for _ in range(3):
        t = ask("You write small, correct Mermaid diagrams for a study page.", user)
        m = re.search(r"```mermaid\n(.*?)```", t, re.S)
        if not m:
            continue
        d = m.group(1).rstrip()
        if L.mermaid_problem(d) is None and not any(w in d.lower() for w in ("just", "simply", "obviously")):
            cap = re.search(r"(?m)^Figure:\s*(.+)$", t)
            iw = re.search(r"(?m)^In words:\s*(.+)$", t)
            caption = (cap.group(1).strip() if cap else rname)[:140]
            words = (iw.group(1).strip() if iw else caption)[:240]
            return f"```mermaid\n{d}\n```\n*Figure: {caption}* `{{V{rule_id}}}`\nIn words: {words}\n"
    return None


def figure_for_ascii(rule_id):                      # legacy text-box version, no longer used (kept for reference)
    rname = cat["V"][str(rule_id)][0]
    user = (f"Topic: {spec['title']}. Data: {data_desc}.\nDraw ONE ASCII diagram that shows the visual principle: '{rname}', applied to this topic.\n"
            "Use box-drawing characters (┌ ─ ┐ │ └ ┘ ► ▼). At most 9 boxes, lines under 64 characters.\n"
            "EVERY arrow must carry a label on its own line: a right arrow is written ──label──► (label between dashes); a down arrow is written ▼ label (label after it, same line).\n"
            "Example of the arrow style:\n┌───────────┐  ──lines──►  ┌──────────┐\n│ access.log│              │   grep   │\n└───────────┘              └────┬─────┘\n"
            "                                ▼ matches\n                           ┌──────────┐\n                           │   sort   │\n                           └──────────┘\n"
            "Output exactly: one plain ``` block with the diagram, then one line starting 'Figure:' with a caption of at most 18 words. Nothing else.")
    for _ in range(3):
        t = ask("You draw small, correct ASCII diagrams for a study page.", user)
        m = re.search(r"```[a-z]*\n(.*?)```", t, re.S)
        if not m:
            continue
        d = m.group(1).rstrip()
        lines = d.splitlines()
        if (BOX.search(d) and 3 <= len(lines) <= 22 and max(len(x) for x in lines) <= 70 and d.count("┌") <= 9 and arrows_labelled(d)
                and not any(w in d.lower() for w in ("just", "simply", "obviously"))):
            cap = re.search(r"(?m)^Figure:\s*(.+)$", t)
            caption = (cap.group(1).strip() if cap else rname)[:140]
            return f"**Figure: {caption}** `{{V{rule_id}}}`\n\n```\n{d}\n```\n"
    return None


def drop_unlabelled_more_figures():
    """Figures added by an earlier top-up that fail the labelled-arrows check are removed so they can be drawn again."""
    t = units.get("core11", {}).get("text", "")
    i = t.find("### More figures")
    if i < 0:
        return
    head, sec = t[:i], t[i + len("### More figures"):]
    items = re.split(r"(?m)^(?=\*\*Figure: )", sec)
    keep = [x for x in items if x.strip() and arrows_labelled(x)]
    dropped = len([x for x in items if x.strip().startswith("**Figure:")]) - len(keep)
    if dropped:
        units["core11"]["text"] = head + ("### More figures\n\n" + "".join(keep) if keep else "").rstrip() + "\n"
        mark("core11", {"step": "figures", "dropped_unlabelled": dropped})


def step_figures():
    drop_unlabelled_more_figures()
    m = measure()
    need = max(len(m["V_missing"]), m["figures_min"] - m["figures"], m["V_min"] - m["V_have"])
    rules = list(m["V_missing"])
    spare = [int(x) for x in sorted(app["V"], key=int) if int(x) not in rules]
    while len(rules) < need and spare:
        rules.append(spare.pop(0))
    blocks = []
    for r in rules[:max(need, len(m["V_missing"]))]:
        f = figure_for(r)
        if f:
            blocks.append((r, f))
        else:
            log.append({"step": "figures", "rule": r, "result": "no valid figure after 2 tries, skipped"})
    if blocks and "core11" in units:
        add = "\n### More figures\n\n" + "\n".join(f for _, f in blocks)
        units["core11"]["text"] = units["core11"]["text"].rstrip() + "\n" + add
        mark("core11", {"step": "figures", "rules": [r for r, _ in blocks]})


# ---------------------------------------------------------------- 3 ladders
ANCHOR = re.compile(r"^\*\*(Task [A-G]?\d+|Break-fix lab \d+|Critique \d+|Design kata \d+)")


def anchors_without_ladder(text):
    lines = text.splitlines()
    idx = [i for i, ln in enumerate(lines) if ANCHOR.match(ln) or re.match(r"^#{2,3} ", ln)]
    res = []
    for k, i in enumerate(idx):
        if not ANCHOR.match(lines[i]):
            continue
        end = idx[k + 1] if k + 1 < len(idx) else len(lines)
        if not any(re.match(r"\s*- Hint 1", lines[j]) for j in range(i, end)):
            res.append((i, end))
    return res


def ladder_for(task_text):
    user = (f"Topic: {spec['title']}. Data: {data_desc}.\nTASK:\n{task_text}\n\n"
            "Write a four-tier hint ladder for this task, exactly four lines:\n"
            "Hint 1: a nudge that names no tool\nHint 2: the direction: which tool or which field\nHint 3: a partial command with one part left out\nHint 4: the full answer\n"
            "Each line at most 25 words. Put any command in backticks. Use only these programs: " + ", ".join(spec["allowed_tools"]) + ". No other text.")
    for _ in range(2):
        t = ask("You write short hint ladders for lab tasks.", user, 300)
        hs = re.findall(r"(?m)^\s*(?:- )?Hint ([1-4]):\s*(.+)$", t)
        if [h[0] for h in hs] != ["1", "2", "3", "4"]:
            continue
        if any(w in t.lower() for w in ("simply", "just", "obviously", "clearly")):
            continue
        cmds = re.findall(r"`([^`]+)`", hs[3][1])
        pipes = [c for c in cmds if c.split()[0] in cfg["labs"]["allow"] and ("|" in c or len(c.split()) > 2)]
        if all(runs_ok(c) for c in pipes if not any(x in c for x in ("...", "<", "_"))):
            return "\n".join(f"- Hint {n}: {txt.strip()}" for n, txt in hs) + "\n"
    return None


def step_ladders():
    need = T["min_hint_ladders"] - measure()["ladders"]
    for name in ("core10", "ext7", "ext6", "core8", "core13"):
        if need <= 0 or name not in units:
            continue
        done = 0
        for i, end in reversed(anchors_without_ladder(units[name]["text"])):          # bottom first so earlier line numbers stay valid
            if need - done <= 0:
                break
            lines = units[name]["text"].splitlines()
            lad = ladder_for("\n".join(lines[i:min(end, i + 8)]))
            if not lad:
                continue
            j = i + 1
            while j < end and lines[j].strip() != "":
                j += 1
            if j + 1 < end and lines[j + 1].startswith("```"):                       # skip over a code block that follows the task line
                k = j + 2
                while k < end and not lines[k].startswith("```"):
                    k += 1
                j = k + 1
            lines[j:j] = [""] + lad.rstrip().splitlines()
            units[name]["text"] = "\n".join(lines) + "\n"
            done += 1
        if done:
            need -= done
            mark(name, {"step": "ladders", "added": done})


# ---------------------------------------------------------------- 4 mistakes
def step_mistakes():
    need = T["min_mistake_rows"] - measure()["mistake_rows"]
    if need <= 0 or "core9" not in units:
        return
    err = "|".join(cfg["error_classes"])
    text = units["core9"]["text"]
    lines = text.splitlines()
    rows = [i for i, x in enumerate(lines) if re.match(rf"\| .* \| .* \| .* \| ({err}) \|$", x)]
    if not rows:
        return
    have = [lines[i].split("|")[1].strip().lower() for i in rows]
    user = (f"Topic: {spec['title']}. Data: {data_desc}.\nWrite {need + 2} NEW common mistakes a learner makes, one per line, in this exact form:\n"
            "mistake ;; what breaks ;; what to do instead ;; class\nclass is one of: " + ", ".join(cfg["error_classes"]) +
            ".\nDo not repeat these: " + " / ".join(have[:10]) + ".\nNo pipe characters. Plain wording. No other text.")
    t = ask("You write precise common-mistake rows for a study page.", user, 400)
    new = []
    for ln in t.splitlines():
        p = [x.strip() for x in ln.split(";;")]
        if len(p) != 4 or p[3].lower() not in cfg["error_classes"] or "|" in ln:
            continue
        if any(len(set(p[0].lower().split()) & set(h.split())) / max(len(set(p[0].lower().split())), 1) > 0.6 for h in have):
            continue
        if any(w in ln.lower() for w in ("simply", "just", "obviously", "clearly")):
            continue
        new.append(f"| {p[0]} | {p[1]} | {p[2]} | {p[3].lower()} |")
    new = new[:need]
    if new:
        at = rows[-1] + 1
        lines[at:at] = new
        units["core9"]["text"] = "\n".join(lines) + "\n"
        mark("core9", {"step": "mistakes", "added": len(new)})


# ---------------------------------------------------------------- 5 quiz explanations
def step_quiz():
    for name, u in units.items():
        lines = u["text"].splitlines()
        changed = 0
        q = ""
        for i, ln in enumerate(lines):
            if re.match(r"\*\*Q\d+\.", ln):
                q = ln
            m = re.match(r"(\s*- \([A-D]\) .*?) — (right|wrong)\b[:.]?\s*(.*)$", ln)
            if m and len(re.sub(r"^(right|wrong)\W*", "", m.group(3)).strip()) < 20 and not re.search(r" — (.{20,})", ln):
                opts = "\n".join(x for x in lines[max(0, i - 4):i + 5] if re.match(r"\s*- \([A-D]\)", x))
                user = (f"Quiz question: {q}\nOptions:\n{opts}\n\nOption to explain: {m.group(1).strip()} (marked {m.group(2)}).\n"
                        f"Write ONE sentence of 8 to 25 words saying why this option is {m.group(2)}. Output only the sentence.")
                t = ask("You explain quiz options precisely.", user, 120).strip().split("\n")[0].strip()
                if len(t) >= 20 and "|" not in t and not any(w in t.lower() for w in ("simply", "just", "obviously", "clearly")):
                    lines[i] = f"{m.group(1)} — {m.group(2)}: {t}"
                    changed += 1
        if changed:
            u["text"] = "\n".join(lines) + "\n"
            mark(name, {"step": "quiz", "explanations_written": changed})


# ---------------------------------------------------------------- 6 other-topic names in critique blocks
def step_names():
    banned = spec.get("must_not_contain", [])
    for name, u in units.items():
        lines = u["text"].splitlines()
        i = 0
        changed = 0
        while i < len(lines):
            if re.match(r"\*\*Critique \d+", lines[i]) and any(re.search(re.escape(b), lines[i], re.I) for b in banned):
                j = i + 1
                while j < len(lines) and not re.match(r"\*\*(Critique|Design kata|Lab|Task)|#", lines[j]):
                    j += 1
                block = "\n".join(lines[i:j])
                user = (f"Topic: {spec['title']}. Data: {data_desc}.\nRewrite this critique so it reviews a pipeline on the data above instead; keep the same kind of flaw and the same format "
                        f"(a line 'review `pipeline`', a blank line, then '*Critique:* ...').\nBLOCK:\n{block}\nOutput only the new block, starting with '**Critique'.")
                for _ in range(2):
                    t = ask("You rewrite one critique exercise.", user, 250).strip()
                    cm = re.search(r"review `([^`]+)`", t)
                    if (t.startswith("**Critique") and cm and not any(re.search(re.escape(b), t, re.I) for b in banned) and runs_ok(cm.group(1))
                            and not any(w in t.lower() for w in ("simply", "just", "obviously", "clearly"))):
                        lines[i:j] = t.splitlines() + [""]
                        changed += 1
                        break
            i += 1
        if changed:
            u["text"] = "\n".join(lines) + "\n"
            mark(name, {"step": "names", "critiques_rewritten": changed})


# ---------------------------------------------------------------- 7 restore a lab question that lost its only command
def all_lab_commands():
    return [c for b in L.lab_blocks(body()) for c, _ in b]


def step_restore_lab():
    cmds = all_lab_commands()
    restored = []
    for q in spec.get("lab_questions", []):
        toks = re.findall(r"\b\d{3}\b|/[A-Za-z]\w*", q)
        if not toks or any(any(t in c for t in toks) for c in cmds):
            continue                                                                # no distinctive token, or a command already covers it
        user = (f"Topic: {spec['title']}. Data: {data_desc}.\nQuestion the learner must answer: {q}\n"
                "Write ONE shell pipeline on the data file that answers it. Use only these programs: " + ", ".join(spec["allowed_tools"]) +
                ". One line, no redirects, no semicolons. Output only the command, no backticks, no explanation.")
        good = None
        for _ in range(4):
            c = ask("You write one correct shell pipeline.", user, 120).strip().strip("`").strip()
            c = c.splitlines()[0].strip() if c else ""
            if c.startswith("$ "):
                c = c[2:]
            if c and any(t in c for t in toks) and runs_ok(c):
                good = c
                break
        if not good:
            log.append({"step": "restore_lab", "question": q, "result": "no working command after 4 tries, skipped"})
            continue
        out_lines = run_out(good).strip().splitlines()[:6]
        e = ask("You explain a shell pipeline to a beginner.",
                f"Command: {good}\nIts real output (first lines):\n" + "\n".join(out_lines) + "\n\nIn 2 or 3 plain sentences say what each stage does and how to read this output to answer: " + q +
                "\nState no counts. Do not use the words simply, just, obviously, clearly. Output only the sentences.", 200).strip()
        if len(e.split()) < 15 or any(w in e.lower() for w in ("simply", "just", "obviously", "clearly")):
            e = f"Read the output from the first column: it answers the question '{q}'. Each stage narrows the lines before the next one counts them."
        lad = ladder_for(f"Task: {q}\nCommand that answers it: {good}")
        title = q[0].upper() + q[1:]
        block = (f"\n**Task R{len(restored) + 1}: {title}.** *Why:* it answers one of this topic's lab questions directly.\n\n```lab\n$ {good}\n```\n\n{e}\n" +
                 (f"\n{lad}" if lad else ""))
        restored.append((q, block))
    if restored and "core8" in units:
        units["core8"]["text"] = units["core8"]["text"].rstrip() + "\n" + "".join(b for _, b in restored)
        mark("core8", {"step": "restore_lab", "questions": [q for q, _ in restored]})


# ---------------------------------------------------------------- 8 stage-by-stage trace with real output (only while the page is short of its word minimum)
def step_trace():
    need = T["min_words"].get(spec.get("level", "L2"), min(T["min_words"].values()))
    if measure()["words"] >= need or "core6" not in units:
        return
    cands = [c for c in all_lab_commands() if len(split_pipe(c)) >= 3 and runs_ok(c)]
    if not cands:
        return
    cmd = sorted(cands, key=lambda c: -len(split_pipe(c)))[0]
    stages = split_pipe(cmd)
    parts = []
    for i in range(1, len(stages) + 1):
        prefix = " | ".join(stages[:i])
        o = run_out(prefix)
        if o is None or not o.strip():
            log.append({"step": "trace", "result": f"stage {i} gave no output, trace skipped"})
            return
        first = o.strip().splitlines()[:4]
        s = ask("You explain one stage of a shell pipeline to a beginner.",
                f"Whole pipeline: {cmd}\nStage {i} of {len(stages)}: {stages[i - 1]}\nOutput after this stage (first lines):\n" + "\n".join(first) +
                "\n\nWrite exactly two sentences: first what this stage did to the data, then what to check in this output before moving on. State no counts. "
                "Do not use the words simply, just, obviously, clearly. Output only the two sentences.", 160).strip()
        if len(s.split()) < 15 or any(w in s.lower() for w in ("simply", "just", "obviously", "clearly")):
            log.append({"step": "trace", "result": f"stage {i} explanation failed its check, trace skipped"})
            return
        parts.append(f"{i}. `{stages[i - 1]}`: {s}\n\n```text\n" + "\n".join(first) + "\n```\n")
    sec = ("\n### Stage-by-stage trace\n\nOne pipeline from the labs, run one stage at a time on the sample data. Each box shows the real first lines after that stage, "
           f"so you can see what every stage changes.\n\nFull pipeline: `{cmd}`\n\n" + "\n".join(parts))
    units["core6"]["text"] = units["core6"]["text"].rstrip() + "\n" + sec
    mark("core6", {"step": "trace", "pipeline": cmd, "stages": len(stages)})


for step in (step_labs, step_figures, step_ladders, step_mistakes, step_quiz, step_names, step_restore_lab, step_trace):
    step()
    print(f"{step.__name__}: done, log entries {len(log)}", flush=True)

# ---------------------------------------------------------------- save, reassemble, gate
for name, u in units.items():
    (units_dir / f"{name}.json").write_text(json.dumps(u, indent=1), encoding="utf-8")
after = measure()
print("short after:", json.dumps(after))
cmd = [sys.executable, str(here / "gen.py"), "--spec", a.spec, "--seed", a.seed, "--pack", a.pack, "--out", str(out), "--n", "1", "--start", str(a.cand), "--model", next(iter(units.values()))["entry"]["model"], "--url", url]   # the model the checkpoints were made with, or gen.py would regenerate them
subprocess.run(cmd, check=True, capture_output=True)                           # no model call: every unit is checkpointed, this only reassembles
r = subprocess.run([sys.executable, str(here / "gate.py"), str(topic), "--fill", "--data", a.data, "--pack", a.pack, "--seed", a.seed, "--spec", a.spec, "--json"], capture_output=True, text=True)
(out / f"cand-{a.cand:02d}.gate.json").write_text(r.stdout, encoding="utf-8")
g = json.loads(r.stdout)
bad = [(c["name"], str(c["detail"])[:90]) for c in g["checks"] if c["level"] == "FAIL" and not c["ok"]]
(out / "topup-log.json").write_text(json.dumps({"before": before, "after": after, "log": log, "gate_failed": [b[0] for b in bad], "words": g["words"]}, indent=1), encoding="utf-8")
print(f"gate: {len(bad)} failed, {g['words']} words, pass={g['pass']}")
for b in bad:
    print(" -", b[0], "|", b[1])
sys.exit(0 if g["pass"] else 1)
