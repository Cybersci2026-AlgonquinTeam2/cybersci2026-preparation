#!/usr/bin/env python3
"""Deterministic sample data for depth-page labs. Usage: python make_sample.py DIR   (writes sales.csv and access.log)"""
import random
import sys
from pathlib import Path

d = Path(sys.argv[1]); d.mkdir(parents=True, exist_ok=True)


def wt(p, text):
    p.write_text(text, newline="\n")   # the same bytes on every platform (Windows would otherwise write CR LF)


r = random.Random(20261126)
# sales.csv: date,region,item,qty,price
items = {"apple": 0.5, "banana": 0.25, "cherry": 4.0, "date": 6.5, "elderberry": 9.0}
rows = ["date,region,item,qty,price"]
for i in range(60):
    it = r.choice(list(items))
    rows.append(f"2026-11-{1 + i % 28:02d},{r.choice(['north', 'south', 'east', 'west'])},{it},{r.randint(1, 12)},{items[it]}")
wt(d / "sales.csv", "\n".join(rows) + "\n")
# access.log: combined-style web log
paths = ["/", "/index.html", "/products", "/products/42", "/login", "/admin", "/static/app.js", "/api/items", "/search?q=apple", "/robots.txt"]
agents = ["Mozilla/5.0", "curl/8.5.0", "python-requests/2.31", "Googlebot/2.1"]
ips = [f"10.0.{r.randint(0, 3)}.{r.randint(2, 40)}" for _ in range(12)] + ["203.0.113.9"] * 6
lines = []
for i in range(300):
    ip = r.choice(ips)
    p = r.choice(paths)
    code = r.choices([200, 200, 200, 301, 304, 403, 404, 500], k=1)[0]
    if ip == "203.0.113.9":
        p, code = r.choice(["/login", "/admin"]), r.choice([401, 401, 403])
    size = r.randint(120, 9000)
    lines.append(f'{ip} - - [26/Nov/2026:{9 + i // 60:02d}:{i % 60:02d}:{r.randint(0, 59):02d} +0000] "GET {p} HTTP/1.1" {code} {size} "-" "{r.choice(agents)}"')
wt(d / "access.log", "\n".join(lines) + "\n")
print("wrote", d / "sales.csv", d / "access.log")

# messy.csv: deliberately awkward data for adversarial labs (fixed text, not random)
wt(d / "messy.csv", """date,region,item,qty,price
2026-11-01,north,apple,3,0.5
2026-11-01,North,apple,2,0.5
2026-11-02, south,banana,4,0.25

date,region,item,qty,price
2026-11-03,east,"cherry, dark",1,4.0
2026-11-03,west,date,5,6.5
2026-11-04,west,date,,6.5
2026-11-04,north,apple,10,0.5
""")

# procs.txt: whitespace-aligned process listing (runs of spaces, not commas) for awk/column/cut contrast
r2 = random.Random(7)
cmds = ["bash", "sshd", "python3", "nginx", "postgres", "cron", "node", "java", "rsyslogd", "systemd"]
users = ["root", "www", "alice", "bob", "postgres"]
pl = ["USER       PID  CPU  MEM COMMAND"]
for i in range(24):
    pl.append(f"{r2.choice(users):<8} {1000 + i * 37:>6} {r2.randint(0, 95):>4} {r2.randint(1, 60):>4} {r2.choice(cmds)}")
wt(d / "procs.txt", "\n".join(pl) + "\n")

# events.json: one JSON array for jq labs (fixed seed)
import json
r3 = random.Random(11)
acts = ["login", "logout", "upload", "delete", "view"]
who = ["alice", "bob", "carol", "dave", "erin"]
tags = ["admin", "mobile", "web", "api", "beta"]
ev = [{"id": 100 + i, "user": r3.choice(who), "action": r3.choice(acts), "ok": r3.random() > 0.3, "tags": r3.sample(tags, r3.randint(0, 2))} for i in range(12)]
wt(d / "events.json", json.dumps(ev, indent=2) + "\n")

# users_old.txt and users_new.txt: two unsorted name lists with overlap and a few repeats, for comm/join/uniq labs (fixed seed)
r4 = random.Random(13)
pool = ["alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi", "ivan", "judy", "mallory", "niaj", "olivia", "peggy", "rupert", "sybil", "trent", "victor", "walter", "zoe"]
old = r4.sample(pool, 14)
old += [old[1], old[5]]
r4.shuffle(old)
keep = r4.sample(old[:], 10)
new = list(dict.fromkeys(keep)) + r4.sample([n for n in pool if n not in old], 3)
new += [new[0], new[3]]
r4.shuffle(new)
wt(d / "users_old.txt", "\n".join(old) + "\n")
wt(d / "users_new.txt", "\n".join(new) + "\n")
