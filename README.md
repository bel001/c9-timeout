# C9 TIMEOUT

**The 30-second opponent read for a tactical timeout, and an honest answer to "will it still be true next match?"**

Built for the Cloud9 x JetBrains *Sky's The Limit* Hackathon 2026, Category 1: VALORANT Tactical Scouting, Utility
Placement & Operator Profiler. Runs on the official GRID data (857 VALORANT series, VCT Americas, Masters and
Game Changers, 2025–2026).

![Timeout Card](docs/img/1-card.png)

## The problem

Scouting reports describe what a team did on average. But a coach calls a timeout in a specific spot: round 8, the
opponent is on a force buy after losing two in a row, and the coach has 60 seconds. "They hit B 55% of the time"
doesn't help much in that spot.

There is also a second problem. Habits that look strong in a report often disappear in the next match. Nobody tells
the coach which ones to trust.

## What TIMEOUT does

1. **Timeout Card.** Enter what you see at the timeout: their side, round, score, buy type and recent results. The
   card shows what this team does *in that exact situation*: win rate, Operator chance and holder, first-duel
   result, plant site split or weakest retake. Below that are up to four ranked reads, each with a counter-plan.
   Every number shows its sample size and the league rate in the same situation. If there are too few rounds, the card
   widens the situation and says which filter it dropped.
2. **Next-match track record on every read.** Each read carries a label from the walk-forward test
   below ("Holds up", "Partly holds up", "Rarely holds up"), and the ranking uses it.
3. **Tactical map** on the in-game minimap: smoothed heat zones (opening duels, opening utility or plants),
   **probable routes** drawn as arrows between callouts (width = how often), and every opening duel and plant.
   Routes come from the time order of each player's utility casts and opening duel in the first 40 s, because the
   feed has no continuous movement.
4. **Round replay**: all matching rounds played back together in 5-second steps, with a Play button and a time
   slider, showing where utility lands in the round clock and where the first duel breaks out.
5. **Opening utility** profiler: which agent casts which ability from where in the first 40 s, against other players
   of the same agent, on the same map and side.
6. **Situation matrix** for match prep: every buy type (and momentum) side by side, team against league.
7. **Self-scout** mode for Cloud9 and Cloud9 GC: what opponents can read about us.
8. **Printable HTML card** to hand to the staff.
9. **English and Spanish.** One switch in the sidebar translates the interface, the reads, the maps and the
   exported card (`?lang=es` in the URL opens it in Spanish).

![Tactical map](docs/img/2-tactical-map.png)

## The finding: which reads hold up

For every team, map and series in the corpus, we flagged the habits the app would show using only the previous 180
days, then checked the team's next series in the same situation. *Carryover* is the share of the edge over the league
that survived.

![Can I trust this?](docs/img/6-can-i-trust-this-.png)

| Read type | Flags tested | Last 180 days | Next series | League | Carryover |
|---|---:|---:|---:|---:|---:|
| Opening utility (agent + ability + cast zone) | 5,780 | 56% | 37% | 22% | **45%** |
| Operator buy (by side and buy type) | 964 | 56% | 39% | 27% | **42%** |
| Execute tempo (plant before 0:40) | 613 | 74% | 57% | 53% | 21% |
| Round win rate in the situation | 2,266 | 73% | 54% | 52% | 13% |
| Site choice (by buy type) | 606 | 66% | 49% | 47% | 11% |
| Losing after the first death | 556 | 88% | 73% | 71% | 10% |
| First-duel location | 2,071 | 30% | 11% | 10% | 4% |

**What this means for a coach.** Utility setups and Operator habits carry over, so plan lineups and Op counters
around them. Site choice and first-duel spots mostly regress to the league average in the next match. Teams vary
them, so check those early in the map instead of building the game plan on them.

The numbers above come from `cache/backtest.json` after a full build. They are aggregates, not GRID data.

## Try it

**Hosted demo (no install):** see the link and password in the Devpost testing instructions. The demo runs on
`demo/bundle.json.gz`, an aggregates-only file for 25 teams (Cloud9, Cloud9 GC and the teams with the most data):
rates, round counts, blurred heat grids and zone-level routes. It contains no event-level data
(`tests/test_demo.py` and `build_demo.py` check that). Open **Start here** and click one of the three cases.

**Full version (local, all 160 teams, any date window, individual duel and plant markers):** follow the steps below.

## Run it

Requirements: [uv](https://docs.astral.sh/uv/) (it installs Python for you; 3.12 or newer), git, about 3 GB of disk.

```bash
# 1. Clone this project and the official data side by side
git clone https://github.com/<your-user>/c9-timeout.git
git clone --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
cd stl-hackathon-2026-grid-starter && git sparse-checkout set val val-ability-supplements meta && cd ..

# 2. Build the local cache (about 3 min for 857 series on 8 cores, plus 2 min for the backtest)
cd c9-timeout
uv sync
uv run python build_cache.py

# 3. Start the app at http://localhost:8501
uv run streamlit run app.py
```

To rebuild the hosted-demo bundle after a full build: `uv run python build_demo.py`.

Options: `--cloud9` builds only the events Cloud9 played in (faster), `--limit 20` is a smoke test,
`--skip-backtest` skips the trust test. If the data lives elsewhere, set `STL_DATA_DIR`.

Tests (synthetic data, no GRID files needed): `uv run pytest`.

## How it works

```
GRID feed (.jsonl.zst) ──► parse.py ──► one row per team per round ──► cache/rounds.parquet
ability supplement ─────►            ──► opening casts with zone   ──► cache/utility.parquet
valorant-api.com callouts ─► mapdata.py (position → "B Main", plant → site letter)
rounds + utility ──► backtest.py (walk-forward carryover) ──► cache/backtest.json
                 ──► analysis.py (situation match, profile, reads) ──► app.py (Streamlit)
```

- **Streaming parse.** Lines are filtered with a byte-substring check before JSON parsing, so the ~160 GB of
  uncompressed events is processed in about 2.5 minutes on 8 cores.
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

## Data and license

- Code: MIT, see [LICENSE](LICENSE).
- Match data provided by GRID under the Sky's The Limit 2026 hackathon data license. **No GRID data, extract or cache
  is in this repository.** The app reads a local clone of the official starter repository and writes derived
  tables to the git-ignored `cache/` folder.
- Callout names, coordinates, minimaps and map splash art are downloaded at run time from the community API at
  valorant-api.com into the ignored `cache/` folder; none of it is committed. The art belongs to Riot Games and is
  used under Riot's fan-content policy for this free, non-commercial project. The sidebar toggle "Game map art"
  switches to a callout-only board.
- The MIT license covers the code only. The GRID match data is not part of this repository and is licensed separately.
- Not endorsed by GRID.
- C9 TIMEOUT isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
