# Devpost submission

## Inspiration

A VALORANT coach has 60 seconds in a tactical timeout. A scouting report might say an opponent favors B, but not whether that holds on a force buy after two losses, or whether the pattern survives to the next match. We wanted the coach to see both the read and its track record before sending the team back in.

## What it does

C9 TIMEOUT compares the selected opponent with the league in the same round situation. The Timeout card shows counts, reads and counter-plans. Tactical map and Replay show where and when opening activity happens on an original map drawn from aggregate match positions. The Operator tab compares buy patterns, holders and opening outcomes; the sidebar shows the map pool. Opening utility and the Situation matrix support deeper prep. **Can I trust this?** shows how much of each read's edge over the league held up in the next series.

## How we built it

The first version was built with Kiro, before the JetBrains licenses arrived. In the JetBrains phase, PyCharm Pro supplied shared run configurations for the cache builder and Streamlit app, plus code inspections. We used JetBrains Air to give Junie repository tasks and refine the requirements. Junie implemented the Operator profile and weapon buys, map pool, retake backtest, generated maps and synthetic tests. The app is written in Python with pandas, Streamlit and Plotly. The hosted demo reads a checked, aggregates-only bundle instead of the licensed match feed.

## Challenges

The GRID feed can undo kills, rounds and whole games. The parser handles those reversals before producing round summaries. There isn't a continuous record of movement, so the map shows inferred routes, not player tracks. Sparse situations are widened on the Timeout card, and the app says which filters it relaxed.

## Accomplishments

The full build has **817 series with usable rounds**, **81,190 team-rounds**, **1,011,046 recorded utility casts** and **160 teams**. The hosted bundle includes **25 teams**. Across the walk-forward test, opening utility retained **45.4%** of its historical edge and Operator buys **42.0%**, and the new in-round early tells (a cue in the first 15 seconds that predicts the plant site) **52.9%**, compared with **10.5%** for site choice, **3.6%** for first-duel location and **2.9%** for losing after an enemy plant.

## What we learned

An edge in historical data is not a prediction by itself. The next-series test made it clear which reads are worth preparing for and which are better checked in the first few rounds.

## What's next

Try the card with coaches during scrims, measure how quickly they find a useful counter, and check how the reads hold across roster changes.

## Methodology

C9 TIMEOUT reduces the GRID event feed to one row per team-round after applying reversals for kills, round wins, plants and games. End-of-freeze-time inventories and loadout values identify primary weapons and buy classes. Opening duels, Spike plants and ability casts are assigned to map callouts. We compare the selected team's rounds with other teams' rounds in the same map and side, conditioning the Timeout card on buy type, momentum and score pressure. The card reports sample sizes and tells the user if it relaxes filters. Opening utility is normalized by rounds in which the agent was played. Weapon-buy and Operator tables show team and league rates by buy type rather than mixing economies.

The walk-forward backtest flags tendencies using the team's prior 180 days and tests them in its next series. Carryover reports the fraction of the historical edge over the league that survives. This separates relatively repeatable utility, Operator and in-round early-tell habits (the tell baseline is the league's site share, a looser bar) from less stable site choices and duel locations, giving coaches a way to prioritize counters. The hosted demo ships only aggregates, including map silhouettes drawn from combined position occupancy, not event rows or player tracks.

## Testing instructions

1. Open `https://c9-timeout.streamlit.app` directly; no password is needed. If Streamlit shows "This app has gone to sleep", click "Yes, get this app back up" and wait about 30 seconds.
2. Open **Start here** and click one of the cases. Follow the video path below or explore the six tabs independently.
3. To run the full version: install Git and `uv` (Python 3.12+), then run the same commands as in the [README](../README.md#run-it).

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

## Video script — 2:40

**0:00–0:20 · Problem**
You have 60 seconds in a tactical timeout. The opponent just lost two rounds. They're probably forcing. Your scouting report says they like B. Does that apply right now? And is it a pattern you can trust? That's the question behind C9 TIMEOUT.

**0:20–1:30 · Demo**
I'll open Start here and choose a case. This Timeout card compares the team with other teams in the same situation. It gives me a short list of reads, with counts and a counter for each. Now I change the buy. Then I change the momentum. Notice what changed on the card. If the sample is too small, it says which filter it dropped. Next, Tactical map. I'll switch the heat layer and turn the routes on. These arrows connect observed events. They're not tracked footsteps. Now I'll switch to Replay and press Play. This shows when the opening casts and duels happen across the matching rounds. On the Operator tab I can see how often the team buys an Op, who holds it, and where those players take their opening duels. Weapon buys also shows double-sniper and shotgun rounds next to the league.

**1:30–2:00 · Can I trust this?**
Here is the next-match check. We flag a habit from the previous 180 days and see what happens in the next series. Opening utility kept about 45 percent of its edge. Operator buys kept 42 percent. Site choice kept about 11 percent. But in-round cues in the first 15 seconds kept about 53 percent. First-duel spots kept about 4 percent. I'd prepare for the utility and the Op. I'd verify sites and duel spots in the server.

**2:00–2:30 · JetBrains workflow**
The first version was built with Kiro, before the JetBrains licenses arrived. In the JetBrains phase, I shared PyCharm Pro run configurations for the app and cache builder. I gave Junie tasks in JetBrains Air, including PyCharm inspections, the Operator tab, parser regression tests and the generated maps. We checked the logic with synthetic tests and started the demo with just the aggregate bundle.

**2:30–2:40 · Close**
C9 TIMEOUT gives you a read, a counter, and a reason to trust it—or not. Try a Start here case and see what you would call.