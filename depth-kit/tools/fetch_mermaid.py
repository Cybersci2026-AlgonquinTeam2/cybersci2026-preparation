#!/usr/bin/env python3
"""Download the pinned Mermaid library once so the learner edition can draw diagrams offline (FIGURE-STANDARD, rendering).

    python tools/fetch_mermaid.py [--version 11.4.1]
Fetches https://cdn.jsdelivr.net/npm/mermaid@VERSION/dist/mermaid.min.js and its LICENSE into depth-kit/vendor/mermaid/, and keeps the file only if its size and
sha256 match what jsDelivr publishes for that exact version (https://data.jsdelivr.com/v1/packages/npm/mermaid@VERSION). Writes vendor/mermaid/SOURCE.txt with
the source, size, hash and date. The library is MIT licensed. It is not committed (vendor/ is git-ignored): run this once per machine; build_edition.py copies it into
each edition and falls back to the public CDN when it is absent.
"""
import argparse
import base64
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--version", default="11.4.1")
a = ap.parse_args()
v = a.version
dest = Path(__file__).resolve().parent.parent / "vendor" / "mermaid"
dest.mkdir(parents=True, exist_ok=True)
get = lambda url: urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "depth-kit-fetch"}), timeout=120).read()  # noqa: E731

idx = json.loads(get(f"https://data.jsdelivr.com/v1/packages/npm/mermaid@{v}?structure=flat"))
meta = next(f for f in idx["files"] if f["name"] == "/dist/mermaid.min.js")
want_size, want_hash = meta["size"], meta["hash"]
data = get(f"https://cdn.jsdelivr.net/npm/mermaid@{v}/dist/mermaid.min.js")
got_hash = base64.b64encode(hashlib.sha256(data).digest()).decode()
if len(data) != want_size or got_hash != want_hash:
    sys.exit(f"REFUSED: size {len(data)} vs {want_size}, sha256 {got_hash} vs {want_hash}. Nothing was kept.")
(dest / "mermaid.min.js").write_bytes(data)
(dest / "LICENSE").write_bytes(get(f"https://cdn.jsdelivr.net/npm/mermaid@{v}/LICENSE"))
(dest / "SOURCE.txt").write_text(
    f"mermaid {v} (MIT)\nsource: https://cdn.jsdelivr.net/npm/mermaid@{v}/dist/mermaid.min.js\nsize: {len(data)} bytes\nsha256 (base64, as published by jsDelivr): {got_hash}\nsha256 (hex): {hashlib.sha256(data).hexdigest()}\nfetched: {time.strftime('%Y-%m-%d %H:%M:%S')}\n",
    encoding="utf-8")
print(f"kept {dest / 'mermaid.min.js'}: {len(data)} bytes, hash matches the CDN's published hash")
