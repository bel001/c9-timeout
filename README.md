**English** · [Español](README.es.md)

[![tests](https://github.com/bel001/c9-timeout/actions/workflows/tests.yml/badge.svg)](https://github.com/bel001/c9-timeout/actions/workflows/tests.yml)

# C9 TIMEOUT

**The 30-second opponent read for a tactical timeout, and an honest answer to "will it still be true next match?"**

Built for the Cloud9 x JetBrains *Sky's The Limit* Hackathon 2026, Category 1: VALORANT Tactical Scouting, Utility
Placement & Operator Profiler. The full GRID build contains 817 VALORANT series with usable rounds,
81,190 team-rounds and 160 teams across VCT Americas, Masters and Game Changers (2025–2026).

![Timeout card with the round situation, league comparisons and ranked scouting reads](docs/img/1-card.png)

## The problem

Scouting reports describe what a team did on average. But a coach calls a timeout in a specific spot: round 8, the
opponent is on a force buy after losing two in a row, and the coach has 60 seconds. "They hit B 55% of the time"
doesn't help much in that spot.

There is also a second problem. Habits that look strong in a report often disappear in the next match. Nobody tells
the coach which ones to trust.

## What TIMEOUT does

1. **Timeout Card.** (When the opponent attacks, an **Early tells** section lists first-15-second cues that
   predict their plant site, also marked on the Tactical map. A **What changed recently** section flags habits that shifted by 20+ points in the
   team's last 2 series on the map versus the rest of the window, which may mean a new strategy or roster.) Enter what you see at the timeout: their side, round, score, buy type and recent results. The
   card shows what this team does *in that exact situation*: win rate, Operator chance and holder, first-duel
   result, plant site split or weakest retake. Below that are up to four ranked reads, each with a counter-plan.
   Every number shows its sample size and the league rate in the same situation. If there are too few rounds, the card
   widens the situation and says which filter it dropped.
2. **Tactical map.** Map view shows heat for opening duels, utility or plants, plus inferred routes between
   callouts. The full version can show individual opening duels and plants. Replay view animates matching rounds
   together in five-second steps.
3. **Operator.** Compare Op rounds by buy type with the league, see who holds the Op, and see opening-duel zones
   and the team's win rate when a holder dies first. Weapon buys compare primary weapons, second snipers and shotguns.
4. **Opening utility.** See which agent casts which ability from where in the first 40 seconds, against other
   players of the same agent on the same map and side.
5. **Situation matrix.** Compare buy types and momentum side by side, team against league.
6. **Can I trust this?** See the next-match track record for each read type. The same evidence informs the card ranking.

The sidebar's **Map pool** shows games and map win rate in the selected date window, marking maps with fewer than
three games. You can also self-scout Cloud9 and Cloud9 GC, export a printable HTML card, or switch to Spanish
(`?lang=es`).

![Tactical map with opening-duel heat and routes on the generated Ascent silhouette](docs/img/2-tactical-map.png)

<details>
<summary>More demo screenshots</summary>

![Start here with ready-made scouting cases](docs/img/0-start-here.png)

![Round replay with the opening utility and duel timeline](docs/img/3-round-replay.png)

![Operator buy rates, holders and first-death impact](docs/img/7-operator.png)

![Opening utility by agent, ability and cast zone](docs/img/4-opening-utility.png)

![Situation matrix comparing team and league rates by buy](docs/img/5-situation-matrix.png)

</details>

## The finding: which reads hold up

For every team, map and series in the corpus, we flagged the habits the app would show using only the previous 180
days, then checked the team's next series in the same situation. *Carryover* is the share of the edge over the league
that survived.

![Can I trust this? Chart comparing historical, next-series and league rates](docs/img/6-can-i-trust-this-.png)

| Read type | Flags tested | Last 180 days | Next series | League | Carryover |
|---|---:|---:|---:|---:|---:|
| Early tell (cue in the first 15 s → plant site) | 1,372 | 81.3% | 64.7% | 46.1% | **52.9%** |
| Opening utility (agent + ability + cast zone) | 5,780 | 55.9% | 37.2% | 21.7% | **45.4%** |
| Operator buy (by side and buy type) | 964 | 56.4% | 39.4% | 27.1% | **42.0%** |
| Execute tempo (plant before 0:40) | 613 | 74.5% | 57.2% | 52.6% | 20.9% |
| Round win rate in the situation | 2,266 | 72.5% | 54.4% | 51.8% | 12.7% |
| Site choice (by buy type) | 606 | 66.2% | 49.0% | 47.0% | 10.5% |
| Losing after the first death | 556 | 87.9% | 72.8% | 71.1% | 10.3% |
| First-duel location | 2,071 | 30.1% | 10.7% | 10.0% | 3.6% |
| Losing after an enemy plant (by site) | 786 | 91.8% | 72.0% | 71.5% | 2.9% |

**What this means for a coach.** Utility setups and Operator habits carry over, so plan lineups and Op counters
around them. Site choice and first-duel spots mostly regress to the league average in the next match. Teams vary
them, so check those early in the map instead of building the game plan on them. In-round cues do better: the
**Early tells** on the Timeout card (an ability cast or first-duel zone in the first 15 seconds that points to the
plant site) kept 52.9% of their edge. The baseline for that row is the league's share of the site, which is looser than
the other rows, so read it as a strong signal, not a guarantee.

The numbers above come from `cache/backtest.json` after a full build. They are aggregates, not GRID data.

## Evidence

In the 180-day walk-forward, **1,372 early-tell flags** retained **52.9%** of their historical edge; opening utility
retained **45.4%** (5,780 flags), Operator buys **42.0%** (964), site choice **10.5%** (606), and first-duel
location **3.6%** (2,071). Carryover is retained edge over the league, not raw prediction accuracy.

Across the three held-out cases, observed outcomes (excluding not observed) were: reads **6 hits / 6 misses**;
Early tells **4 hits / 1 miss**; recent changes **5 hits / 3 misses**.

Three held-out same-map, same-side match checks show the limits as well as the hits:
- **Cloud9 GC vs. SEN Otters**, Summit attack, 2026-08-17: the no-Op read held in **12/12** rounds; the A-site read missed (**3/9** plants); both early tells hit (**4/5** and **2/2** planted cue rounds). No recent-change item qualified.
- **Cloud9 vs. NRG**, Haven attack, 2025-08-30: the C-site read hit (**4/7** plants); the Viper cue hit (**4/4** planted cue rounds, plus one cue round without a plant); three other tells were not observed. Recent utility changes were mixed (**2 hits, 2 misses**).
- **Cloud9 vs. 100 Thieves**, Haven attack, 2025-08-25: the C-site read hit (**6/11** plants); a Viper tell hit (**3/3**), while the opening-duel tell missed (**0/2**). Recent utility changes included **3 hits and 1 miss**.

These three cases are examples, not a general accuracy estimate. The full aggregate counts, including every miss and
not-observed result, are in [docs/CASE_STUDIES.md](docs/CASE_STUDIES.md).

## Try it

**Demo video:** <https://www.youtube.com/watch?v=E2rq9wgL-0Y>

**Hosted demo (no install):** <https://c9-timeout.streamlit.app>. No password is needed. If Streamlit shows
"This app has gone to sleep", click "Yes, get this app back up" and wait about 30 seconds. The demo runs on
`demo/bundle.json.gz`, an aggregates-only file for 25 teams (Cloud9, Cloud9 GC and the teams with the most data):
rates, round counts, blurred heat grids, original silhouettes and zone-level routes. It contains no event-level data
(`tests/test_demo.py` and `build_demo.py` check that). Open **Start here** and click one of the three cases.
GitHub Actions requests the demo every six hours as a best-effort keepalive; remove that workflow after
February 8, 2027.

**Full version (local, all 160 teams, any date window, individual duel and plant markers):** follow the steps below.

## Run it

Requirements: [uv](https://docs.astral.sh/uv/) (it installs Python for you; 3.12 or newer), git, about 3 GB of disk.

```bash
# 1. Clone this project and the official data side by side
git clone https://github.com/bel001/c9-timeout.git
git clone --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
cd stl-hackathon-2026-grid-starter && git sparse-checkout set val val-ability-supplements meta && cd ..

# 2. Build the local cache and run the backtest (several minutes)
cd c9-timeout
uv sync
uv run python build_cache.py

# 3. Start the app at http://localhost:8501
uv run streamlit run app.py
```

To rebuild the hosted-demo bundle after a full build: `uv run python build_demo.py`.
If your local cache predates Weapon buys, rerun `uv run python build_cache.py` to record primary weapons.
The map silhouettes alone can be generated from the existing cache without reparsing the feed.

Options: `--cloud9` builds only the events Cloud9 played in (faster), `--limit 20` is a smoke test,
`--skip-backtest` skips the trust test. If the data lives elsewhere, set `STL_DATA_DIR`.

Tests (no local GRID data needed): `uv run pytest -q`.

## How it works

```
GRID feed (.jsonl.zst) ──► parse.py ──► one row per team per round ──► cache/rounds.parquet
ability supplement ─────►            ──► opening casts with zone   ──► cache/utility.parquet
valorant-api.com callouts ─► mapdata.py (position → "B Main", plant → site letter)
rounds + utility ──► backtest.py (walk-forward carryover) ──► cache/backtest.json
                 ──► silhouette.py (league-wide map silhouettes) ──► cache/map_shapes.json
                 ──► analysis.py (situation match, profile, reads) ──► app.py (Streamlit)
```

- **Streaming parse.** Lines are filtered with a byte-substring check before JSON parsing to reduce processing time.
- **Reversals handled.** Rolled-back maps (`series-!started-game`), undone round wins, kills and plants, restarted
  rounds, and series GRID marked invalid are removed.
- **Buy type** comes from the team's loadout value at the end of the buy phase: eco < 5k, semi-eco < 10k,
  force < 20k, full buy ≥ 20k. Rounds 1 and 13 are pistol rounds.
- **Momentum** is the team's streak going into the round. **Pressure** marks map point and overtime.
- **Reads** need a minimum sample and a minimum lift over the league in the same situation. Confidence uses a Wilson
  lower bound. Ranking multiplies evidence strength by the read type's carryover.

Full detail: [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Limitations

- Utility positions are the **caster's** position at the cast. The data has no landing positions, so the app never
  claims them.
- Zones are the nearest public callout point, which is accurate on sites and main lanes and coarser in open areas.
- Who called a timeout is not in the feed, so "after a timeout" can't be split by team.
- Small samples are common for a single opponent in one situation. The card widens the situation and says so.

## JetBrains tools

See [docs/JETBRAINS_WORKFLOW.md](docs/JETBRAINS_WORKFLOW.md).

View the [Junie session in JetBrains Air](AI_SHOWCASE.md#screenshots).

## Data and license

- Code: MIT, see [LICENSE](LICENSE).
- Match data provided by GRID under the Sky's The Limit 2026 hackathon data license. **No GRID data, extract or cache
  is in this repository.** The app reads a local clone of the official starter repository and writes derived
  tables to the git-ignored `cache/` folder.
- Maps are original drawings generated from aggregated player positions across the league. No Riot artwork is used or downloaded;
  only callout names and coordinates come from valorant-api.com. The demo bundles the silhouettes and static label
  positions, not individual player positions.
- The MIT license covers the code only. The GRID match data is not part of this repository and is licensed separately.
- Not endorsed by GRID.
- C9 TIMEOUT isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
