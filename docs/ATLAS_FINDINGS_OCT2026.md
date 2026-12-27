# Atlas KvK history: findings, October 2026

Source: ks-atlas admin export received 2026-10-24, KvK 1 to 19, 23,436
kingdom-side rows, 2,368 kingdoms, 72 byes. No power data. The raw file is
kept out of git (`data/atlas/`, gitignored) because this repo is public and
the dataset belongs to the admin. Everything below is reproducible with:

```
python3 scripts/ingest_atlas.py     # -> data/matchups.csv (gitignored)
python3 scripts/era_leak.py         # era aware leak test
python3 scripts/derive_pools.py     # -> data/pools_by_kvk.json
python3 scripts/pool_tests.py       # pool sizes, mixing, rematch gaps, record
python3 scripts/backtest_record.py  # Stage 2 backtest, record only
python3 scripts/score_kvk19.py      # scores the pre-registered predictions
```

## Data quality

Clean. Every matchup appears from both sides with mirrored W/L, no
duplicates, no self matches. `kvk_date` is blank for KvK 12 to 17, but every
present date fits KvK n = 2025-05-24 + 28(n-1), so dates are filled from
that. `kvk_date` is the matchmaking Saturday.

## 1. The published groups are not the matchmaking pools

The decisive era aware test (CLAUDE.md section 7 step 2) **failed as
stated**. Scored against the boundaries in force on each date, leak is not
near zero. It is exactly zero in some KvKs and around 40 to 65% in others.

Deriving each KvK's real pools directly from the matchups (a cut wherever no
matchup crosses a kingdom number, no group map assumed) shows why:

- Every pool is a **union of adjacent cohort blocks**. The published groups
  and blocks are the building units, plus unpublished blocks of a similar
  size (for example 116-175, 176-235, 418-463, 464-505, 506-545, 546-587).
- **Which neighbours get pooled together changes every KvK.** K377's pool:

| KvK | Date | Pool containing K377 |
|---|---|---|
| 15 | 2026-06-20 | K26 to K417 |
| 16 | 2026-07-18 | K116 to K587 |
| 17 | 2026-08-15 | K236 to K758 |
| 18 | 2026-09-12 | K236 to K417 (group alone) |
| 19 | 2026-10-10 | K116 to K417 |

- Pools hold a median of 50 to 75 kingdoms. The oldest cohorts get pools of
  up to about 520.
- The published Neighboring Kingdom Leaderboard merges change the **smallest
  unit**: after a merge, the two blocks are never split again. They do not
  fix the pool.

So Stage 1 becomes two layers. The unit (published group) is known. Which
neighbouring units join it in a given KvK is **the new open problem**. The
earlier "walls exist but move" conclusion was half right. The walls are
real, but they move every cycle, not only when a merge is announced.

The distance decay model is still wrong. Pools are hard edged, and the
smooth curve came from pooling across many pool layouts.

## 2. Inside a pool, cohort barely matters

Across 17 pools spanning two or more published units, 598 of 1,289 pairings
crossed units, against 633 expected under uniform pairing (94% of uniform).
In KvK 19, 26 of 55 pairings inside K236 to K417 crossed 309/310, against
48.5% uniform. Age or cohort inside a pool is close to irrelevant.

## 3. Rematch cooldown confirmed

284 rematches. The smallest gap is **exactly 3 KvKs** (15 cases), and there
are none at 1 or 2. A kingdom cannot meet the same opponent in the 2 KvKs
after a meeting. From the 3rd it can.

## 4. Battle record sorts pairings, weakly

Correlation of the two sides' prior battle win rate: **r = +0.34** across
8,175 pairings, against a within pool permutation null of -0.01 +/- 0.01
(p < 0.002). The value is stable from KvK 14 to 19 (0.26 to 0.36).

As a predictor it is weak. Ranking pool candidates by win rate closeness
(actual pool given, cooldown applied) gives top 5 accuracy of 6.8% against
5.3% for uniform, and top 10 of 13.4% against 10.6%. Record is either a
small input to Matchmaking Points or a noisy shadow of power. The two cannot
be separated without power data.

## 5. Corrections to the earlier handoff

- **The optimizer opponent lists were never frozen at KvK 16.** They show a
  kingdom's **first 10 KvKs**. K377's baseline list is exactly its KvK 5 to
  14 opponents. Its KvK 15 to 19 opponents (K303, K222, K658, K254, K273)
  were never in it.
- K455 is not one of K377's oldest opponents. It was KvK 14, the last cycle
  before the 2026-06-03 merge.
- The 8.8% leak for K236 to K417 in the baseline only measured KvK 14 and
  earlier.

## 6. KvK 19 pre-registered predictions, scored

| # | Prediction | Result |
|---|---|---|
| 1 | K377 opponent inside K236 to K417 | Hit, K273 |
| 2 | Not a KvK 16 to 18 opponent | Hit |
| 4 | Opponent from K236 to K309 (41.6% null) | Yes, K273 |
| 5 | At most 1 pairing leaves the group | **Miss**: 72 of 127 left, all to K116 to K234 |
| 6 | No rematches within cooldown | Hit, 0 |
| 7 | No byes | Hit, 0 of 182 |
| 8 | Crossing 309/310 near 48.5% if uniform | 47.3%, consistent with uniform |

Prediction 5 failed because the group was pooled with K116 to K235 that
cycle. The hit on prediction 1 was luck: under that pool, an inside
opponent had about a 60% chance.

## Next

1. **Pool rotation rule.** Work out from KvK 10 to 19 how units are combined
   each cycle: pool size targets, alternating neighbours, kingdom count
   balance, or random. This is now the biggest lever for the predictor.
2. **Power.** The top 100 power snapshot, if it is still coming, is the only
   way to tell power sorting apart from record sorting.
3. Republish the predictor after 1, with pool uncertainty shown.

---

# Update 2026-12-13: Kingshot.net public API, KvK 20 and 21

**Source.** Kingshot.net publishes a read-only API on its developer docs page
(no key, rate limited per IP, `https://kingshot.net/api`). Its robots.txt
disallows `/api/` for crawlers, but the docs page explicitly invites
programmatic use, so a paced pull is fine. `scripts/fetch_kingshotnet.py`
pulled all 14,255 matches (143 requests at 1 per second) into
`data/kingshotnet/` (gitignored, re-pullable). `scripts/ingest_kingshotnet.py`
writes the same `data/matchups.csv` format as the Atlas ingest, so every
analysis script runs unchanged. To refresh after a KvK, run
`python3 scripts/fetch_kingshotnet.py <season>`, then the ingest.

**Cross-check.** The pools derived from the API are identical to the
Atlas-derived pools for all 19 KvKs. The two sources agree, and the API
also has KvK 20 (2026-11-07) and 21 (2026-12-05). Pairings appear about 6
days before the season date. Clean data: 2,508 kingdoms, 104 byes, no
duplicates, no one-sided matches.

**Results with KvK 20 and 21 added.**
- Rematch gap still at least 3, now across 390 rematches.
- Record sorting stable at r = +0.33 (10,351 pairings).
- The record-only backtest is unchanged in strength: top 5 accuracy 6.6%
  against 5.1% uniform.
- Persistent neighbours (`scripts/neighbour_persistence.py`): a kingdom's
  opponent has met its previous opponent within the last 4 KvKs in 3.2% of
  cases, against 1.6% for a random pool member. Opponents come from a
  persistent strength neighbourhood, but weakly. This fits sorting by a
  slow hidden score such as power.

**K377.**

| KvK | Pool | Opponent | Result (prep, battle) |
|---|---|---|---|
| 19 | K116 to K417 | K273 | L, L |
| 20 | K236 to K587 | K271 | L, L |
| 21 | K1 to K417 | K269 | W, W |

Pools for unit K236 to K417 over KvK 15 to 21: joined lower neighbours 4
times, upper neighbours 3 times (both in KvK 16), alone once (KvK 18). Three
straight opponents in K269 to K273 is striking, but one kingdom's sequence
proves nothing. The persistence test above is the population-level version.

**Still open:** the pool rotation rule (now 9 cycles of evidence) and power.

---

# Update 2026-12-13: the pool rotation rule

**The open/cut pattern between neighbouring units moves up one unit every
KvK.** Write each KvK's state of the edges after K115, 235, 417, 587, 758,
927, 1086, 1221, 1331, 1426, 1558 as a string (o = the two units are pooled,
| = cut):

```
KvK 15: oo|o||o|o||
KvK 16: |oo|o||o|o|
KvK 17: ||oo||||o|o
KvK 18: o||oo||||o|
KvK 19: |o||oo||||o
KvK 20: o|o||oo||||
KvK 21: oo|o||oo|||
```

Each line is the previous one shifted right by one, with a new state at the
left. Over KvK 16 to 21 that is **59 of 60 edges** correct. The one miss
(KvK 17, edge 927) is the 2026-07-29 merge of 759-846 with 847-927. The open
state had shifted onto the finer edge 846, which the merge removed, so 927
inherited a cut. So the full rule is: shift by one unit, then delete merged
edges. If the edge one unit below was open last KvK, this edge is open 89%
of the time across KvK 13 to 21, and 4% if it was cut.

Because each old unit is roughly one month of kingdom launches, shifting the
pattern up one unit per 28 days means that **whether two neighbouring units
are pooled depends on their age**. A given age gap pattern travels down the
cohorts over time.

**Unknowns.**
1. **The bottom bit.** A new state enters at the oldest edge (after K115)
   each KvK, and nothing found so far predicts it: open in 4 of the last 7
   KvKs (o | | o | o o for KvK 15 to 21). Parity is ruled out, since every
   odd pool just gives 1 bye. No size cap fits. This is exactly the edge
   that decides K14's pool.
2. **Young region (K1559+).** Units there merge at the frontier roughly
   monthly without a published date since 2026-09-23, so the unit list is
   uncertain and the rule is untested there.
3. **Before KvK 16.** The unpublished ranges were split into finer, unknown
   units, so the rule cannot be checked that far back
   (`scripts/pool_shift.py` is the exploratory attempt).

**KvK 22 prediction** is pre-registered in `predictions/kvk22_pools.md`.

---

# Update 2026-12-13: power data (MightPulse API)

**Source.** MightPulse (`https://api.mightpulse.com/v1`) is an authenticated
public API for Kingshot stats. The key comes from a Discord login and is
stored as an environment network secret for api.mightpulse.com, never in
code. Free tier: 60 requests per minute, 5,000 per day. `/v1/kingdoms`
lists all 2,675 kingdoms at 96 per page with every stat, so
`scripts/fetch_mightpulse.py` takes a full snapshot in 28 requests. Only
kingdom totals are kept, no player names (`data/mightpulse/`, gitignored).
`gov_power` equals the Gov power board total, i.e. **the top 100 players'
power**. There is no history, current state only (at most 1 hour old). KvK
matchups need the paid tier, but Kingshot.net covers those.

**Result (`scripts/power_tests.py`).** Top 100 power sorts pairings inside a
pool far more strongly than record:

| KvK | Pair r, log top 100 power (pool null) | Top 5 / top 10 by power | Top 5 / top 10 by record | Uniform top 5 |
|---|---|---|---|---|
| 19 | +0.90 (+0.73) | 8.9% / 18.4% | 6.8% / 12.4% | 5.1% |
| 20 | +0.90 (+0.76) | 8.2% / 15.4% | 6.3% / 13.0% | 4.7% |
| 21 | +0.98 (+0.80) | 14.4% / 25.3% | 6.4% / 12.4% | 4.8% |

The signal is strongest for the most recent KvK, as expected when the
snapshot is newer than the pairing. KvK 21 partners have a median power
rank gap of 8% of the pool, against 29% for random. So pairing is close in
power but not adjacent. That fits a noisy sort, or a composite score
(power plus record plus activity). Activity (`active_7d`) shows no
pairing signal beyond the pool.

**Clean test.** The snapshot predates the KvK 22 pairings. Take a second
snapshot as close to matchmaking as possible (around 2026-12-25/26), then
score KvK 22. A composite score fit belongs after that.

---

## Update 2026-12-13: walk-forward opponent model and backtest

`scripts/model.py` gives every kingdom a probability for every possible opponent
in a KvK, then backtests that on KvK 8 to 21. Each KvK is predicted only from the
KvKs before it. Its own pairings are never used to make its prediction.

**Model.** P(j | i) is proportional to P(i and j share a pool) times a similarity
kernel, with the 2 previous opponents set to zero (cooldown).
- Pool part: unit edges come from the cuts of the previous 3 KvKs, minus published
  merges in force at that date. Each edge's chance of being open is learned from
  earlier KvKs, conditioned on whether the edge below it was open last KvK (the
  shift rule). The bottom edge after K115 has its own base rate (0.65 now).
  Kingdoms new to KvK enter as one batch with a single possible split where they
  meet the roster. An earlier version put a split between every pair of newcomers,
  which gave each of them a fake 25% favourite. Fixed.
- Kernel: uniform, battle record (Gaussian on smoothed win rate) or top 100 power
  (Gaussian on log power). Width fitted by likelihood on the 3 previous KvKs. A 2%
  uniform floor keeps every pool member possible.

**Backtest, top 10 accuracy (real opponent inside the model's top 10):**

| KvK | Uniform | Record | Power |
|---|---|---|---|
| 8 to 15 (mean) | about 11% | about 14% | about 12% |
| 16 to 20 (mean) | about 9% | about 11% | about 14% |
| 21 | 8.8% | 11.5% | 23.4% |

- Record is leak free and beats uniform by about a quarter in every KvK.
- **Power has a leak.** The only power data is today's snapshot. It is close to
  KvK 21's matchmaking and far from KvK 8's, which is exactly the pattern above:
  no gain on old KvKs, a big gain on KvK 21. Its true strength is only measurable
  from KvK 22 on, with a snapshot taken before matchmaking.
- Top 1 accuracy is 1 to 4%. Even the best single guess is wrong about 96% of the
  time, so the honest output is a shortlist with probabilities, not a name.

**Calibration.** No pair gets more than about 2.5%. Stated chances are slightly
cautious at the top: pairs stated around 1.2% came true about 2% of the time.
There are no confident false positives, because the model never makes a
confident call.

**Files.** `data/model/backtest.json` (per KvK and model: accuracy, calibration
bins, false positives at thresholds), `history.json` (KvK 16 to 21, every
kingdom's top 10 against its real opponent), `forecast.json` (KvK 22, top 25 per
kingdom with pool chance). All gitignored. Run `python3 scripts/model.py 8`,
about 20 minutes. The predictor page `web/predictor.html` reads these three files.

## Update 2026-12-26: model v2 and the accuracy ceiling

Goal asked for: over 50% chance of naming the right kingdom. **Not reachable with
the data available.** Evidence:

- KvK 21 with the true pools given and power known afterwards: top 1 is 4.2%, top 10
  23.8%. Eight features fitted on KvK 21 itself: top 1 3.6%, top 10 25.3%.
- Real partners sit a median 7 to 8% of the pool apart in power rank. 13 days of power
  drift moves a kingdom by only about 0.5%, so stale data does not explain the slack.
- No fixed power brackets found. Residual power offset to the opponent barely carries
  over from KvK to KvK (r at most 0.10 into KvK 21). Record and streak: r about 0.1.
- Tightness varies by KvK (power width 0.22, 0.27, 0.10 for KvK 19, 20, 21), so the KvK 21
  jump is probably not just snapshot freshness as assumed earlier.

What v2 fixed: v1 learned shift rates over all history and ended near 0.48 whatever
the edge below did, so the shift rule was unused. v2 uses the 3 latest KvKs, old and
young kingdoms apart, and blends widths. Log loss (power) KvK 19/20/21: 5.72/5.76/5.61
to 5.52/5.40/5.06. Top 10 is unchanged (15.7/14.4/23.6%). The 50% shortlist
(smallest set the model gives half the probability) held the real opponent 60 to 79%
of the time in KvK 19 to 21, with a median of 73 to 128 names.

Design choices were made while looking at KvK 17 to 21, so KvK 22 is the first clean test.
Scripts: `ceiling_tests.py`, `hidden_rule_tests.py`, `kernel_tests.py`, `model.py`.

## Update 2026-12-26 (2): the likely algorithm

`algorithm_tests.py` simulates five simple matchmakers on the KvK 21 pools, one fitted
parameter each. Only one reproduces the real draw: **sort the pool by a score close to
top 100 power, then pair neighbours**. Fit error 0.36 against 0.33 expected from chance.
Random within a power band 1.23, equal brackets 1.25, random among nearest 2.5 to 2.8.
The score differs from our measured power by about 7% per kingdom. The weakest fifth of
each pool fits less well than the rest.

What the 7% is (`score_components.py`, `score_correction.py`, power removed from features first):
- More past wins goes with a weaker partner-relative power, so wins act as a small bonus.
  Consistent in KvK 19, 20, 21 (r -0.17, -0.26, -0.16). Matches the Matchmaking Points
  description from Whiteout Survival (power, record, activity).
- KvK 21 also shows blur from the 13 Dec snapshot being taken after the battle (7 day power
  gain r -0.46, absent in KvK 19 and 20). **This corrects the ceiling section above**, which said
  stale data does not explain the slack. It explains part of it. Correcting for everything moves
  the median rank of the real opponent from 31 to 22 and top 10 from 22% to 28% with true pools,
  top 1 stays near 3 to 4%.
- The rest is unexplained. KvK 22 is the first draw with power saved before it.

`build_archive.py` saves power and all matches to data/archive/ (gitignored) and they are stored
as private files of the Kingdom Draw artifact.

## Update 2026-12-27: KvK 22, the first clean test

Scores in `predictions/kvk22_scoring.md`. First draw with power saved before it (26 Dec).
- Sort by score and pair neighbours is still the best of five candidates: fit error 0.30, random
  within a band 0.50, others 1.4 to 2.3. But one draw's sampling error is 0.13, so it is close, not
  exact. The band alternative is less clearly excluded than in KvK 21. Weak kingdoms again pair
  more loosely than the model says.
- The hidden part is smaller than thought: about 4% per kingdom instead of 7%. Median partner
  gap is 5% of the pool (8% in KvK 21). Whether that is pre-draw power or a tighter draw cannot be
  told apart from one KvK.
- The 7 day gain effect vanished (r -0.46 to -0.04), as expected if it was battle damage.
- Recent wins again look like a small bonus (last 3 KvKs r -0.18, win rate -0.12), fourth KvK in a
  row. It explains only about 7% of the remaining gap and does not improve predictions.
- With true pools and pre-draw power: top 1 3.7%, top 10 30.7%.
