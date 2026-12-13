#!/usr/bin/env python3
"""
Snapshot per-kingdom stats from the MightPulse API (https://api.mightpulse.com,
authenticated public API, key from a Discord login).

The key is never in code or env: the session's network proxy injects the
Authorization header for api.mightpulse.com. Free tier is 60 requests per
minute and 5,000 per day. A full snapshot is about 28 list pages of 96.

Keeps kingdom-level aggregates only (no player names). Output, gitignored:
  data/mightpulse/kingdoms_<UTC timestamp>.csv

Key fields: gov_power = total power of the kingdom's top 100 players (equals
the personal_power board total), troop_power, power, avg_power, active_7d,
active_30d, power_gain_7d, mystic_trial, opened_on, age_days.
"""
import csv
import json
import time
import urllib.request
from datetime import datetime, timezone

API = "https://api.mightpulse.com/v1"
SIZE = 96
FIELDS = ["kid", "opened_on", "age_days", "gov_power", "troop_power", "power",
          "avg_power", "player_count", "active_players", "active_7d",
          "active_30d", "power_gain_7d", "tc_pushers_7d", "mystic_trial",
          "kills", "alliance_power", "power_rank", "activity_rank", "health",
          "stats_pending"]


def get(path):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    API + path, headers={"User-Agent": "kvk-matchmaking-research"}),
                    timeout=60) as r:
                left = int(r.headers.get("X-RateLimit-Remaining-Minute", 60))
                if left < 3:
                    time.sleep(61)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(int(e.headers.get("Retry-After", 60)) + 1)
                continue
            if e.code >= 500 and attempt < 2:
                time.sleep(5)
                continue
            raise


stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%MZ")
rows, page = [], 1
while True:
    d = get(f"/kingdoms?page={page}&size={SIZE}")
    rows += [{f: k.get(f) for f in FIELDS} for k in d["kingdoms"]]
    print(f"page {page}/{d['pages']}  kingdoms {len(rows)}/{d['count']}", flush=True)
    if page >= d["pages"]:
        break
    page += 1
    time.sleep(1.1)

out = f"data/mightpulse/kingdoms_{stamp}.csv"
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["snapshot_utc"] + FIELDS)
    w.writeheader()
    for r in sorted(rows, key=lambda r: r["kid"]):
        w.writerow({"snapshot_utc": stamp, **r})
print(f"saved {len(rows)} kingdoms to {out}")
