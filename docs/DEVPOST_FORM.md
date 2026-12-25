# Devpost form — paste each section into its field

## Project name

C9 TIMEOUT

## Elevator pitch (max 200 characters)

In a 60-second VALORANT timeout, C9 TIMEOUT shows what an opponent does in this exact round situation versus the league, and whether that habit held up in the next match.

## About the project

### Inspiration

A VALORANT coach has 60 seconds in a tactical timeout. A scouting report might say an opponent favors B, but not whether that holds on a force buy after two losses, or whether the pattern survives to the next match. We wanted the coach to see both the read and its track record before sending the team back in.

### What it does

C9 TIMEOUT compares the selected opponent with the league in the same round situation. The Timeout card shows counts, reads with 90% intervals, counter-plans, **Early tells** (in-round cues in the first 15 seconds that predict the attackers' plant site) and **What changed recently** (the last 2 series against the rest of the window). Tactical map and Replay show where and when opening activity happens on an original map drawn from aggregate match positions. The Operator tab compares buy patterns, holders and opening outcomes; the sidebar shows the map pool. Opening utility and the Situation matrix support deeper prep. **Can I trust this?** shows how much of each read's edge over the league held up in the next series.

### How we built it

The first version was built with Kiro, before the JetBrains licenses arrived. In the JetBrains phase, PyCharm Pro supplied shared run configurations for the cache builder and Streamlit app, plus code inspections. We used JetBrains Air to give Junie repository tasks and refine the requirements. Junie implemented the Operator profile and weapon buys, map pool, retake backtest, generated maps, interval display, Early tells, recent changes, CI and synthetic tests. The app is written in Python with pandas, Streamlit and Plotly. The hosted demo reads a checked, aggregates-only bundle instead of the licensed match feed.

### Challenges

The GRID feed can undo kills, rounds and whole games. The parser handles those reversals before producing round summaries. There isn't a continuous record of movement, so the map shows inferred routes, not player tracks. Sparse situations are widened on the Timeout card, and the app says which filters it relaxed.

### Accomplishments

The full build has **817 series with usable rounds**, **81,190 team-rounds**, **1,011,046 recorded utility casts** and **160 teams**. The hosted bundle includes **25 teams**. Across the walk-forward test, opening utility retained **45.4%** of its historical edge and Operator buys **42.0%**, and the in-round early tells **52.9%**, compared with **10.5%** for site choice, **3.6%** for first-duel location and **2.9%** for losing after an enemy plant.

### Evidence

Across **1,372 early-tell flags**, tells retained **52.9%** of their historical edge; opening utility retained **45.4%** (5,780 flags), Operator buys **42.0%** (964), site choice **10.5%** (606), and first-duel location **3.6%** (2,071). The three held-out checks use only the team's prior 180 days on the same map and side. Cloud9 GC vs. SEN Otters (Summit attack, 2026-08-17): no-Op held **12/12**, while the A-site read missed (**3/9**); both early tells hit (**4/5** and **2/2** planted cue rounds). Cloud9 vs. NRG (Haven attack, 2025-08-30): C-site hit **4/7**, the Viper tell hit **4/4** planted cue rounds plus one unplanted cue, and three tells were not observed; recent utility changes split **2 hits / 2 misses**. Cloud9 vs. 100 Thieves (Haven attack, 2025-08-25): C-site hit **6/11**, the Viper tell hit **3/3**, and the opening-duel tell missed **0/2**; recent utility changes included **3 hits and 1 miss**. These cases are examples, not an overall accuracy estimate; [full aggregate results](CASE_STUDIES.md) include all misses and unobserved outcomes.

Across the three cases, observed outcomes (excluding not observed): reads **6 hits / 6 misses**; Early tells **4 hits / 1 miss**; recent changes **5 hits / 3 misses**.

### What we learned

An edge in historical data is not a prediction by itself. The next-series test made it clear which reads are worth preparing for and which are better checked in the first few rounds.

### What's next

Try the card with coaches during scrims, measure how quickly they find a useful counter, and check how the reads hold across roster changes.

## Built with

python, streamlit, pandas, plotly, numpy, pycharm, jetbrains-air, junie, grid, github-actions

## Try it out links

- https://c9-timeout.streamlit.app
- https://github.com/bel001/c9-timeout

## Video link

https://www.youtube.com/watch?v=E2rq9wgL-0Y

## Category

Category 1 (VAL/GC)

## JetBrains tools used and how

- **PyCharm Pro:** shared run configurations (`.run`) for the cache builder and the Streamlit app, shared project settings (`.idea`), and code inspections on `src/`, `app.py`, `build_cache.py` and `build_demo.py`. The real warnings (unused imports, shadowed names, missing type hints) were fixed without changing behavior.
- **JetBrains Air:** where the tasks were written and reviewed. Each Junie commit message ends with "(built with Junie in JetBrains Air)".
- **Junie:** implemented the tasks in the git log: Operator tab, weapon buys, map pool, retake carryover, generated original maps, intervals on reads, Early tells, What changed recently, CI workflow, and the synthetic tests. Project rules live in `.junie/guidelines.md` (no GRID data in commits, English and Spanish texts, both data sources, synthetic tests only).
- **Before the JetBrains licenses arrived:** the first version was built with Kiro.

## Testing instructions

1. Open https://c9-timeout.streamlit.app directly; no password is needed. If Streamlit shows "This app has gone to sleep", click "Yes, get this app back up" and wait about 30 seconds.
2. Open **Start here** and click one of the cases. Then explore the Timeout card, Tactical map (Map and Replay), Operator, Opening utility, Situation matrix and **Can I trust this?**.
3. To run the full version locally, install Git and `uv` (Python 3.12+), then:

```bash
git clone https://github.com/bel001/c9-timeout.git
git clone --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
cd stl-hackathon-2026-grid-starter
git sparse-checkout set val val-ability-supplements meta
cd ../c9-timeout
uv sync
uv run python build_cache.py
uv run streamlit run app.py
```

Open `http://localhost:8501`. The test suite runs with `uv run pytest -q` and doesn't need the local GRID feed.

## Methodology write-up

C9 TIMEOUT reduces the GRID event feed to one row per team-round after applying reversals for kills, round wins, plants and games. End-of-freeze-time inventories and loadout values identify primary weapons and buy classes. Opening duels, Spike plants and ability casts are assigned to map callouts. We compare the selected team's rounds with other teams' rounds in the same map and side, conditioning the Timeout card on buy type, momentum and score pressure. The card reports sample sizes and tells the user if it relaxes filters.

A walk-forward backtest flags tendencies using the team's prior 180 days and tests them in its next series. Carryover reports the fraction of the historical edge over the league that survives. Opening utility (45.4%), Operator buys (42.0%) and in-round early tells (52.9%) repeat; site choice (10.5%) and first-duel locations (3.6%) mostly don't. Coaches can prioritize counters accordingly. The hosted demo ships only aggregates.

## Bonus prize link

https://github.com/bel001/c9-timeout/blob/main/AI_SHOWCASE.md
