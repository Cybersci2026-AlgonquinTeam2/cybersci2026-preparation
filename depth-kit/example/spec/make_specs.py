#!/usr/bin/env python3
"""Write the next topic specs (one JSON file each) next to this script. Run: python make_specs.py
Every spec has the same keys as K-LOG01.json. Data files come from example/data/make_sample.py. Unreviewed lab draft.
The questions are deliberately answerable with the allowed tools on the sample data; the gate runs every lab command, so a bad question shows up as a failed lab."""
import json
from pathlib import Path

HERE = Path(__file__).parent

D = {
    "sales.csv": "comma-separated table, a header line then 60 data rows; columns date,region,item,qty,price (no quotes); regions north, south, east, west; items apple, banana, cherry, date, elderberry; price is per unit.",
    "messy.csv": "9 lines of deliberately awkward CSV with the header date,region,item,qty,price: one blank line, a second copy of the header line, a quoted field containing a comma (\"cherry, dark\"), a leading space before ' south', a mixed-case region 'North', and one row with an empty qty.",
    "procs.txt": "whitespace-aligned process listing, a header line USER PID CPU MEM COMMAND then 24 rows; fields are separated by runs of spaces, not commas; users root, www, alice, bob, postgres.",
    "access.log": "web server access log in the combined format, 300 lines, one request per line. Whitespace-separated fields: $1 client IP, $4 start of the timestamp such as [26/Nov/2026:09:00:15, $6 the quoted method such as \"GET, $7 the path, $9 the HTTP status code, $10 the response size in bytes.",
    "events.json": "one JSON array of 12 event objects, each with the keys id (number), user (string), action (one of login, logout, upload, delete, view), ok (true or false) and tags (an array of strings).",
    "users_old.txt": "one user name per line, 16 lines, not sorted, a few names appear twice; the list as it was last month.",
    "users_new.txt": "one user name per line, 15 lines, not sorted, a few names appear twice; the list as it is now. Most names are in users_old.txt too; some are new and some are gone.",
}
OTHERS = lambda keep: [n for n in D if n not in keep]
BASE_AVOID = ["any security tool", "any attack technique: this page is about reading and reshaping text data only", "network access"]

SPECS = [
    dict(id="K-CSV01", title="Tables in plain text: CSV analysis with cut, sort, uniq and awk", category="TXT", level="L2",
         audience="a visual learner who finished K-GEN01 (pipes, cut, sort, uniq, grep, awk basics)",
         focus="reading a sales table: totals and counts per region and per item, the biggest sales, and the average price, using only text tools",
         data=["sales.csv"],
         lab_questions=["how many rows per region", "total quantity sold per item, largest first", "total revenue (qty times price) per region",
                        "which five rows have the largest quantity", "the average price per unit for each item"],
         tools=["grep", "awk", "cut", "sort", "uniq", "head", "tail", "wc", "cat", "tr"], keywords=["csv", "field", "awk", "sort", "uniq -c", "revenue", "header", "-F"]),
    dict(id="K-TXT01", title="Cleaning messy text with sed and tr", category="TXT", level="L2",
         audience="a visual learner who finished K-GEN01 and meets awkward real data for the first time",
         focus="turning an awkward CSV into clean data: drop blank and repeated header lines, trim stray spaces, make the case consistent, and find rows with a missing value",
         data=["messy.csv"],
         lab_questions=["remove the blank line", "keep only the first header line", "remove the leading space before ' south'", "make the region column all lower case",
                        "list the rows whose qty is empty"],
         tools=["sed", "tr", "grep", "awk", "sort", "uniq", "wc", "head", "cat", "cut"], keywords=["sed", "tr", "blank line", "header", "trim", "lower case", "empty", "substitute"]),
    dict(id="K-PRC01", title="Reading a process listing with awk and sort", category="TXT", level="L1",
         audience="a visual learner who finished K-GEN01 and wants to read system listings",
         focus="reading a column-aligned process listing: who runs the most processes, which processes use the most CPU and memory, and totals per user",
         data=["procs.txt"],
         lab_questions=["how many processes each user runs", "the five processes with the highest CPU", "total memory used per user", "how many processes are named nginx", "the user with the most total CPU"],
         tools=["awk", "sort", "uniq", "head", "tail", "grep", "cut", "wc", "tr", "column", "cat"], keywords=["process", "column", "awk", "sort -n", "cpu", "memory", "user", "uniq -c"]),
    dict(id="K-RGX01", title="Regular expressions with grep -E and sed", category="TXT", level="L2",
         audience="a visual learner who finished K-GEN01 and K-LOG01 and now wants to write patterns on purpose",
         focus="writing patterns for a web log: match a family of status codes, an address range, a file extension, and pull one piece out of a line",
         data=["access.log"],
         lab_questions=["lines whose status is any 4xx code", "requests from addresses 10.0.1.2 to 10.0.1.9", "requests for paths ending in .js", "print only the path part of each request line", "count requests for /products followed by a number"],
         tools=["grep", "sed", "awk", "sort", "uniq", "cut", "head", "wc", "cat", "tr"], keywords=["regular expression", "grep -E", "anchor", "character class", "sed -n", "group", "escape", "quantifier"]),
    dict(id="K-AWK01", title="awk programs: variables, arrays and END blocks", category="TXT", level="L2",
         audience="a visual learner who finished K-GEN01 and K-CSV01 and wants to write small awk programs",
         focus="writing short awk programs on a table: running totals, sums per key with an array, minimum and maximum, and a formatted report",
         data=["sales.csv"],
         lab_questions=["the sum of qty with a BEGIN and END block", "total qty per region using an array", "the largest single qty and the row it came from", "a report line per item with printf", "the number of rows where price is above 4"],
         tools=["awk", "sort", "head", "tail", "cat", "wc", "cut", "printf"], keywords=["awk", "BEGIN", "END", "array", "NR", "printf", "-F", "variable"]),
    dict(id="K-SET01", title="Comparing lists: sort, uniq, comm and join", category="TXT", level="L2",
         audience="a visual learner who finished K-GEN01 and wants to compare two lists exactly",
         focus="comparing last month's and this month's user lists: who joined, who left, who stayed, who is duplicated, and how to be sure the lists are in the right order first",
         data=["users_old.txt", "users_new.txt"],
         lab_questions=["names that appear only in the new list", "names that appear only in the old list", "names in both lists", "names that appear more than once in one list", "how many distinct names are in each list"],
         tools=["sort", "uniq", "comm", "join", "wc", "head", "cat", "tr", "paste"], keywords=["comm", "sort -u", "uniq -d", "join", "set", "sorted input", "duplicate", "difference"]),
    dict(id="K-JSN01", title="Reading JSON with jq", category="TXT", level="L2",
         audience="a visual learner who finished K-GEN01 and meets structured data for the first time",
         focus="asking a JSON list of events questions: which failed, how many of each action, which users appear, and which events carry a given tag",
         data=["events.json"],
         lab_questions=["the events where ok is false", "how many events per action", "the distinct user names, sorted", "the ids of events that have the tag admin", "each event as one line: user and action"],
         tools=["jq", "sort", "uniq", "wc", "head", "cat", "tr"], keywords=["jq", "json", "filter", "select", "array", "object", "key", "pipe"]),
    dict(id="K-FMT01", title="Building small reports: printf, column, paste, nl, tac and rev", category="TXT", level="L1",
         audience="a visual learner who finished K-GEN01 and wants tidy output",
         focus="shaping output so a person can read it: aligned columns, numbered lines, reversed order, two files side by side, and a header and a footer around a result",
         data=["sales.csv", "procs.txt"],
         lab_questions=["number the lines of a file", "show a file with its last line first", "align the sales table into columns", "put two columns from different commands side by side", "print a result with a header line and a count footer"],
         tools=["printf", "column", "paste", "nl", "tac", "rev", "cut", "sort", "head", "tail", "cat", "echo", "wc"], keywords=["printf", "column -t", "paste", "nl", "tac", "rev", "align", "format"]),
]

for s in SPECS:
    spec = {
        "id": s["id"], "title": s["title"], "category": s["category"], "level": s["level"], "audience": s["audience"], "focus": s["focus"],
        "data": {f: D[f] for f in s["data"]},
        "lab_questions": s["lab_questions"],
        "allowed_tools": s["tools"],
        "avoid": ([t for t in ("jq",) if "jq" not in s["tools"]] + BASE_AVOID),
        "pack_sources": [{"type": "command_help", "tool": t} for t in s["tools"] if t not in ("cat", "echo", "printf")] + [{"type": "command_help", "tool": "printf"}] * (1 if "printf" in s["tools"] else 0),
        "keywords": s["keywords"],
        "must_not_contain": OTHERS(s["data"]),
        "data_script": "example/data/make_sample.py",
    }
    (HERE / f"{s['id']}.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print("wrote", s["id"], "|", len(spec["lab_questions"]), "questions |", len(spec["pack_sources"]), "pack sources")
