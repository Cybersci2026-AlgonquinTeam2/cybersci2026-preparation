#!/usr/bin/env python3
"""Mastery rows (standards section 11): code owns the shape of the 11 mastery rows; the model writes only one task sentence per missing row.

    fill_mastery(text, spec, url, model, num_ctx, chat, extra) -> (new_text, number_of_rows_written)
`chat` is gen.chat, passed in so this module does not import gen.
"""
import re

VERBS = ["Define", "Explain", "Demonstrate", "Apply", "Distinguish", "Analyse", "Troubleshoot", "Evaluate", "Design", "Transfer", "Teach"]
ROW = re.compile(r"(?m)^\| (\d+) (" + "|".join(VERBS) + r") \| (.+) \|$")
TABLE = re.compile(r"(?m)^\| Level \| Task \|\n\|---\|---\|\n(?:\| \d+ .*(?:\n|$))+")


def fill_mastery(text, spec, url, model, num_ctx, chat, extra=None):
    have = {m.group(2): m.group(3) for m in ROW.finditer(text)}
    missing = [v for v in VERBS if v not in have or len(have[v]) <= 15]
    if not missing:
        return text, 0
    for v in missing:
        user = (f"Topic: {spec['title']}. Allowed tools: {', '.join(spec['allowed_tools'])}.\n"
                f"Write ONE concrete task, 8 to 25 words, that shows a learner can {v.lower()} this topic. Plain wording. "
                "Never use: simply, just, obviously, clearly. Output only the task sentence, no quotes, no pipe character.")
        try:
            t, _ = chat(url, model, "You write one short learning task.", user, num_ctx, 0.3, 80, 7, extra)
        except Exception:
            t = ""
        t = t.strip().split("\n")[0].replace("|", "/").strip('" ')
        have[v] = t if len(t) > 15 else f"{v.lower()} the main idea of {spec['title']} in your own words"
    rows = "\n".join(f"| {i + 1} {v} | {have[v]} |" for i, v in enumerate(VERBS))
    table = "| Level | Task |\n|---|---|\n" + rows + "\n"
    if TABLE.search(text):
        return TABLE.sub(lambda m: table, text, count=1), len(missing)
    return text.rstrip() + "\n\n### Mastery checks\n\n" + table, len(missing)
