#!/usr/bin/env python3
"""
Pull KvK matches from the Kingshot.net public API (documented on their
developer docs page, no key, rate limited per IP).

Writes data/kingshotnet/matches.json (gitignored, re-pullable). Requests are
paced and back off on the X-RateLimit headers and on HTTP 429.

  python3 scripts/fetch_kingshotnet.py            # all seasons
  python3 scripts/fetch_kingshotnet.py 20,21      # selected seasons, merged in
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://kingshot.net/api"
OUT = "data/kingshotnet/matches.json"
PAUSE = 1.0  # seconds between requests, well under the stated limit


def get(path):
    while True:
        req = urllib.request.Request(API + path, headers={
            "User-Agent": "kvk-matchmaking-research (one-off pull, paced)"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = json.load(r)
                left = int(r.headers.get("X-RateLimit-Remaining", 99))
                if left < 5:
                    time.sleep(max(int(r.headers.get("X-RateLimit-Reset", 60)), 30))
                return body
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(int(e.headers.get("Retry-After", 60)) + 1)
                continue
            raise


season = sys.argv[1] if len(sys.argv) > 1 else "all"
rows, page = [], 1
while True:
    d = get(f"/kvk/matches?season={season}&limit=100&page={page}")
    rows += d["data"]
    p = d["pagination"]
    print(f"page {page}/{p['totalPages']}  rows {len(rows)}/{p['total']}", flush=True)
    if not p["hasMore"]:
        break
    page += 1
    time.sleep(PAUSE)

old = json.load(open(OUT)) if os.path.exists(OUT) and season != "all" else []
seen = {r["kvk_id"] for r in rows}
rows += [r for r in old if r["kvk_id"] not in seen]
json.dump(rows, open(OUT, "w"))
print(f"saved {len(rows)} matches to {OUT}")
