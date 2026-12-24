# Methodology

## 1. From events to team-rounds

`src/c9_timeout/parse.py` streams each series file once. Only these event types are read:

| Event | Used for |
|---|---|
| `game-started-round` (full state) | map, round number, sides, score before the round |
| `round-ended-freezetime` (full state) | each player's loadout value, credits, inventory (Operator), agent |
| `player-killed-player` | first kill of the round: killer, victim, positions, weapon, time after the buy phase |
| `player-completed-plantBomb` | plant position, site, time |
| `team-won-round` | winner and win type |
| `freezetime-started-timeout` | a tactical timeout during the round's buy phase |
| `*-!*` reversals | undo rolled-back games, round wins, kills and plants |

Each round produces two rows, one per team, so every number is from the scouted team's point of view.

| Field | Definition |
|---|---|
| `buy` | Pistol for rounds 1 and 13. Otherwise from the team's total loadout value after the buy phase: Eco < 5,000, Semi-eco < 10,000, Force < 20,000, Full buy ≥ 20,000 |
| `momentum` | Half start (rounds 1, 13), After win, After 2+ wins, After loss, After 2+ losses |
| `pressure` | Overtime (round > 24), Map point (either team on 12), Normal |
| `n_op`, `op_holder` | Operators in the team's inventory after the buy phase and who holds them |
| `fk_*` | The opening duel from this team's side: did it win it, which of its players, where that player stood, when |
| `plant_site` | Site letter (A/B/C) of the nearest site callout to the plant position |

Series that GRID marks invalid (`session_valid = False` in `meta/games.csv`) are skipped.

## 2. Positions to callouts

The public callout list (valorant-api.com, `/v1/maps`) gives named points in the same centimetre frame as GRID.
A position gets the name of the nearest point. A spot check over 12 maps put plant positions on the expected
site callouts (`A Site`, `B Site`, `C Site`). For plots, positions are converted to the minimap frame with the API's
multipliers, so A and B appear where players expect them.

## 3. Opening utility

From the ability supplement, each cast with `in_grid = true` is assigned to the round whose buy phase ended before it
and that had not ended yet. Casts in the first 40 seconds count as opening utility. Positions use the interpolated
caster position when quality is `ok`, `missing_after` or `missing_before`, otherwise the nearest frame within 1.2 s.

Share = rounds with that agent + ability + cast zone, divided by the team's rounds with that agent. The league
comparison uses other teams' players on the same agent, map and side.

## 4. Matching a situation

The card filters the team's rounds by map, side, buy type, momentum and pressure, from the chosen start date (default:
180 days before their latest match). If fewer than 8 rounds match, it drops pressure, then momentum, then buy type, and
reports what it dropped. The league comparison always uses all other teams in the same final situation.

## 5. Reads

| Read | Condition (team vs league, same situation) |
|---|---|
| Site preference | ≥ 5 plants, site share ≥ 45% and ≥ 12 pp above league |
| Tempo | Plant before 0:40 share ≥ 12 pp above or below league |
| Retake weakness | ≥ 5 enemy plants on a site, retake win rate ≥ 12 pp below league |
| Early tell (attack) | Cue in the first 15 s (utility cast zone or opening-duel zone), ≥ 6 rounds, P(site \| cue) ≥ 65% and ≥ 20 pp above the team's share of that site; top 5 by lift × √n |
| Operator | ≥ 3 Op rounds and Op rate ≥ 6 pp above league (or clearly below a league rate ≥ 15%) |
| First-duel location | Zone share ≥ 25%, ≥ 3 rounds, ≥ 9.6 pp above league |
| Folding | Win rate after losing the first duel ≥ 9.6 pp below league |
| Over/under-performance | Round win rate ≥ 12 pp from league |
| Signature utility | ≥ 5 agent rounds, share ≥ 40% and ≥ 20 pp above other players of the agent |

Confidence: **High** if n ≥ 15 and the 90% Wilson lower bound is above the league rate, **Medium** if n ≥ 8,
**Low** otherwise. Reads are ranked by `|lift| × √n × carryover` of their type.

## 6. Walk-forward carryover test

`src/c9_timeout/backtest.py`. For each team, map and series (in date order):

1. Take the team's rounds on that map in the previous 180 days only.
2. Flag habits with the rules in `FLAG_RULES` (by side and buy type where relevant).
3. In the next series, in the same situation, measure how often the habit happened.

Carryover = (next − league) / (history − league). Verdicts: ≥ 40% "Holds up", ≥ 15% "Partly holds up", lower
"Rarely holds up". The test uses only past data for the team's history. The league rate uses the full corpus, which
only helps the baseline.

A sanity check also compares three predictors for the plant site and the Op buy (league, team overall, team in the
same buy type). Conditioning on buy type gives the best Op predictions (Brier 0.0947 against 0.0968 for the league
and 0.1096 for the team overall). For the plant site, none beats the league prior (accuracy 48.7%), which matches the
low carryover of site reads.
