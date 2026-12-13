#!/usr/bin/env python3
"""Fetch Kingshot kingdom data from the MightPulse API into data/mightpulse/.

Auth is injected by the sandbox proxy, no key needed here. Stdlib only.
Resumable: re-running skips what is already on disk.

Stages:
  kingdoms  all kingdoms with aggregate stats  -> kingdoms.json, kingdoms.csv
  top100    top 100 personal power per kingdom -> top100_power.jsonl (raw, gitignored)
                                                 top100_summary.csv (aggregates)
Respects the free tier: 60/min, 5000/day. Stops when the daily budget gets low.
"""
import csv, json, os, sys, time, urllib.request, urllib.error, ssl

BASE = "https://api.mightpulse.com/v1"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "mightpulse")
MIN_DAY_REMAINING = int(os.environ.get("MP_RESERVE", "1500"))
os.makedirs(OUT, exist_ok=True)
state = {"day_remaining": None}


def get(path, tries=5):
    url = BASE + path
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "curl/8.5.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                rem = r.headers.get("X-RateLimit-Remaining-Day")
                if rem is not None:
                    state["day_remaining"] = int(rem)
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(int(e.headers.get("Retry-After", "30")) + 1)
                continue
            if e.code == 404:
                return {"ok": False, "status": e.code}
            if e.code == 403:
                raise RuntimeError(f"403 on {url}: {e.read()[:200]!r}")
            if e.code >= 500:
                time.sleep(3 * (i + 1))
                continue
            raise
        except Exception:
            time.sleep(3 * (i + 1))
    raise RuntimeError("giving up on " + url)


def stage_kingdoms():
    p = os.path.join(OUT, "kingdoms.json")
    if os.path.exists(p):
        print("kingdoms.json exists, skipping")
        return json.load(open(p))
    ks, page = [], 1
    while True:
        d = get(f"/kingdoms?page={page}&size=96")
        ks += d["kingdoms"]
        print(f"kingdoms page {page}/{d['pages']}", flush=True)
        if page >= d["pages"]:
            break
        page += 1
        time.sleep(1.1)
    json.dump(ks, open(p, "w"))
    flat = [k for k in ks]
    cols = [c for c in flat[0] if c != "board_totals"]
    with open(os.path.join(OUT, "kingdoms.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for k in sorted(flat, key=lambda k: k["kid"]):
            w.writerow([k.get(c) for c in cols])
    return ks


def stage_top100(kids):
    raw = os.path.join(OUT, "top100_power.jsonl")
    done = set()
    if os.path.exists(raw):
        for line in open(raw):
            try:
                done.add(json.loads(line)["kid"])
            except Exception:
                pass
    todo = [k for k in kids if k not in done]
    print(f"top100: {len(done)} done, {len(todo)} to go", flush=True)
    with open(raw, "a") as f:
        for n, kid in enumerate(todo):
            if state["day_remaining"] is not None and state["day_remaining"] < MIN_DAY_REMAINING:
                print("daily reserve reached, stopping. Re-run tomorrow.")
                break
            d = get(f"/kingdoms/{kid}/ranks?board=personal_power&limit=100")
            b = (d.get("board") or {}) if d.get("ok") else {}
            rows = [
                {"rank": r["rank"], "uid": r["uid"], "gid": r["governor_id"],
                 "power": r["score"], "aid": r.get("aid"), "ally": r.get("alliance_abbr")}
                for r in b.get("rows", [])
            ]
            f.write(json.dumps({"kid": kid, "captured_at": b.get("captured_at"),
                                "status": 200 if d.get("ok") else d.get("status"),
                                "rows": rows}) + "\n")
            f.flush()
            if n % 50 == 0:
                print(f"{n}/{len(todo)} kid={kid} day_remaining={state['day_remaining']}", flush=True)
            time.sleep(1.1)  # stay under 60/min
    summarize()


def summarize():
    raw = os.path.join(OUT, "top100_power.jsonl")
    rows = []
    for line in open(raw):
        d = json.loads(line)
        p = [r["power"] for r in d["rows"]]
        rows.append([d["kid"], d["status"], len(p), sum(p), (p[0] if p else ""),
                     (p[9] if len(p) > 9 else ""), (p[-1] if p else ""),
                     d["captured_at"]])
    rows.sort()
    with open(os.path.join(OUT, "top100_summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["kid", "status", "n", "top100_power_sum", "rank1", "rank10", "rank_last", "captured_at"])
        w.writerows(rows)
    print("wrote top100_summary.csv", len(rows))


if __name__ == "__main__":
    ks = stage_kingdoms()
    kids = sorted(k["kid"] for k in ks)
    if len(sys.argv) > 1 and sys.argv[1] == "kingdoms":
        sys.exit()
    stage_top100(kids)
