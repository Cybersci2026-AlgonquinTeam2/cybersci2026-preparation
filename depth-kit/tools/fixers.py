#!/usr/bin/env python3
"""Mechanical fixers (standards section 11): repairs that code can do exactly, so a model is never asked to do them.

    sanitize(text, cfg, pack_norm) -> (new_text, {fix_name: count})
Fixes (each one only removes or marks something; none writes new subject facts):
  - lab command lines the sandbox would refuse (placeholders such as '$ ...', programs not on the allow-list) are removed; a lab block left without a command is removed
  - tags {A..}{V..}{P..} that are not in the rule catalog are removed
  - claims rows: the row is made five cells; a status outside Read / Listing read / Run / Not run becomes Not run with the quote VERIFY;
    a Read or Listing read quote that is not an exact 8+ word run of the source pack becomes VERIFY with status Not run
  - skipped-step words (banned_words) are deleted from prose, and the next letter is capitalised where a sentence starts
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gatelib as L  # noqa: E402
import kitconfig  # noqa: E402

STATUS = ("Read", "Listing read", "Run", "Not run")


def _files_exist(cmd, files):
    """A lab command may only name data files that exist in the topic's sample data (files=None skips the check)."""
    if not files:
        return True
    named = re.findall(r"(?<![\w/.-])([\w-]+\.(?:csv|log|txt|json|tsv))\b", re.sub(r"'[^']*'|\"[^\"]*\"", "''", cmd))
    return all(f in files for f in named)


def _labs(text, cfg, fixes, files=None):
    def block(m):
        kept, dropped, has_cmd = [], 0, False
        for ln in m.group(1).splitlines():
            if ln.startswith("$ "):
                if L.allowed(ln[2:], cfg) and ln[2:].strip().strip(".") != "" and _files_exist(ln[2:], files):
                    kept.append(ln)
                    has_cmd = True
                else:
                    dropped += 1
                    kept.append(None)           # marks that the output lines after a dropped command must go too
            else:
                kept.append(ln)
        if dropped:
            fixes["lab_commands_removed"] = fixes.get("lab_commands_removed", 0) + dropped
        lines, skip = [], False
        for ln in kept:
            if ln is None:
                skip = True
                continue
            if ln.startswith("$ "):
                skip = False
            if not skip:
                lines.append(ln)
        if not has_cmd:
            fixes["empty_lab_blocks_removed"] = fixes.get("empty_lab_blocks_removed", 0) + 1
            return ""
        return "```lab\n" + "\n".join(lines) + "\n```"
    return re.sub(r"```lab\n(.*?)```", block, text, flags=re.S)


def _tags(text, cfg, fixes):
    cat = kitconfig.rule_catalog(cfg)
    ok = {k: {int(x) for x in cat[k]} for k in "AVP"}

    def tag(m):
        t, i = m.group(1), int(m.group(2))
        if t in ok and i not in ok[t]:
            fixes["unknown_tags_removed"] = fixes.get("unknown_tags_removed", 0) + 1
            return ""
        return m.group(0)
    return re.sub(r"\{([AVP])(\d+)\}", tag, text)


def _claims(text, pack_norm, fixes):
    out = []
    for ln in text.splitlines():
        if not re.match(r"\| C\d+ \|", ln):
            out.append(ln)
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) != 5:
            fixes["claims_rows_reshaped"] = fixes.get("claims_rows_reshaped", 0) + 1
            if len(cells) > 5:
                cells = [cells[0], " ; ".join(cells[1:len(cells) - 3])] + cells[-3:]
            else:
                cells = cells + [""] * (5 - len(cells))
        cid, claim, quote, status, note = cells
        q = quote.strip('"')
        if status not in STATUS:
            fixes["claims_status_reset"] = fixes.get("claims_status_reset", 0) + 1
            quote, status = "VERIFY", "Not run"
        elif status in ("Read", "Listing read") and not quote.upper().startswith("VERIFY") and pack_norm is not None:
            if len(L.norm(q).split()) < 8 or L.norm(q) not in pack_norm:
                fixes["claims_quotes_to_verify"] = fixes.get("claims_quotes_to_verify", 0) + 1
                quote, status = "VERIFY", "Not run"
        out.append(f"| {cid} | {claim} | {quote} | {status} | {note} |")
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def _banned(text, cfg, fixes):
    out, in_code = [], False
    for ln in text.splitlines():
        if ln.startswith("```"):
            in_code = not in_code
            out.append(ln)
            continue
        if in_code:
            out.append(ln)
            continue
        if re.match(r"\| C\d+ \|", ln):               # claims rows: clean the claim and the note, never the quote
            cells = ln.strip().strip("|").split("|")
            if len(cells) == 5:
                for j in (1, 4):
                    for w in cfg["banned_words"]:
                        cells[j] = re.sub(rf"\b{re.escape(w)}\b,?[ ]?", "", cells[j], flags=re.I)
                new = "|" + "|".join(cells) + "|"
                if new != ln:
                    fixes["banned_words_removed"] = fixes.get("banned_words_removed", 0) + 1
                ln = new
            out.append(ln)
            continue
        new = ln
        for w in cfg["banned_words"]:
            new = re.sub(rf"\b{re.escape(w)}\b,?[ ]?", "", new, flags=re.I)
        if new != ln:
            fixes["banned_words_removed"] = fixes.get("banned_words_removed", 0) + 1
            new = re.sub(r"([.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), new)
            a, b = re.search(r"[A-Za-z]", ln), re.search(r"[A-Za-z]", new)
            if a and b and a.group(0).isupper() and b.group(0).islower() and a.start() == b.start():
                new = new[:b.start()] + new[b.start()].upper() + new[b.start() + 1:]   # the line began with a removed word: restore the capital
        out.append(new)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def sanitize(text, cfg, pack_norm=None, files=None):
    fixes = {}
    text = _labs(text, cfg, fixes, files)
    text = _tags(text, cfg, fixes)
    text = _claims(text, pack_norm, fixes)
    text = _banned(text, cfg, fixes)
    return text, fixes


if __name__ == "__main__":
    import json
    cfg = kitconfig.load()
    pk = L.norm(Path(sys.argv[2]).read_text(encoding="utf-8", errors="ignore")) if len(sys.argv) > 2 else None
    t, f = sanitize(Path(sys.argv[1]).read_text(encoding="utf-8"), cfg, pk)
    print(json.dumps(f))
