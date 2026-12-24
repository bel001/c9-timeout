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

## Demo video

https://www.youtube.com/watch?v=E2rq9wgL-0Y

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

## Video script — 2:45 max

Demo case: Start here, **Cloud9 GC on Lotus, attacking, full buy**. Scene texts are also saved to `videos/narration.json` (not committed) for `scripts/make_video.py`.

**0:00–0:20 · Problem**
You have sixty seconds in a tactical timeout. Your opponent just lost two rounds. They are probably forcing. The scouting report says they like B. Does that hold right now? And is it a habit you can trust? That is the question behind C9 TIMEOUT.

**0:20–1:35 · Demo**
*Start here, Timeout card:* I open Start here and pick the Cloud9 GC case: Lotus, attacking, full buy. The Timeout card compares the team with the league in this exact situation. The tiles show the counts. Each read has a rate, an interval, and a counter-plan.
*Early tells:* Early tells watch the first fifteen seconds. If you see Omen dark cover from C Mound around nine seconds, they plant C. It happened twelve times out of twelve.
*What changed recently:* What changed recently compares their last two series with the rest of the window. A new habit may mean a new strategy or roster.
*Tactical map:* On the Tactical map I switch the heat layer, then turn on routes. The map is drawn from match positions. The arrows link observed events. They are not tracked footsteps.
*Replay:* Replay shows when the opening casts and duels happen.
*Operator:* The Operator tab shows how often they buy an Op, who holds it, and where that player takes the opening duel.

**1:35–2:05 · Can I trust this?**
Now, can I trust this? We flag a habit from the previous one hundred eighty days, then check the next series. Carryover is the share of the edge over the league that survives. Site choice kept only 10.5 percent. Early tells kept 52.9 percent. Opening utility kept 45.4. Operator buys kept 42. So prepare for the utility, the Op, and the early cues. Verify sites in the server.

**2:05–2:35 · How it was built**
The first version was built with Kiro. Then came PyCharm Pro, JetBrains Air and Junie. PyCharm gave us shared run configurations and code inspections. In Air, I gave Junie the tasks you see in the git log: the Operator tab, parser tests, generated maps, early tells. Each one was checked with synthetic tests, and GitHub Actions runs them on every push.

**2:35–2:45 · Close**
C9 TIMEOUT gives you a read, a counter, and a reason to trust it, or not. Try a Start here case and see what you would call.