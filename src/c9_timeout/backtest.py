"""Which scouting reads hold up in the next match? A walk-forward test on the whole corpus.

For every team, map and series, we look only at that team's previous 180 days on the map,
flag the habits the app would show (strong and well above the league), and then check what
the team actually did in that next series in the same situation.

For each kind of read we report:
  history   - average rate of the flagged habit in the history window
  next      - rate of the same habit in the next series
  league    - league rate in the same situation
  carryover - share of the edge over the league that survived: (next - league) / (history - league)

The app labels each read with its kind's carryover, so a coach sees "this kind of read usually
repeats" versus "teams usually change this between matches".

We also compare plain predictors (league / team / situation) for the plant site and the
Operator buy, as a sanity check on conditioning by buy type.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict

import pandas as pd

from .analysis import rank_tells, tell_cues
from .config import BACKTEST_FILE, OPENING_UTILITY_SECONDS

WINDOW_DAYS = 180
SMOOTH = 20.0
FALLBACK_N = 6
MIN_HISTORY = 10

# kind -> (min history rounds, min share, min lift over league)
FLAG_RULES = {
    "site": (8, 0.55, 0.12),
    "tempo": (8, 0.50, 0.12),
    "contact": (8, 0.25, 0.10),
    "operator": (8, 0.0, 0.12),
    "fold": (10, 0.50, 0.10),
    "danger": (8, 0.30, 0.12),
    "utility": (8, 0.40, 0.20),
    "retake": (5, 0.0, 0.12),
}

KIND_LABELS = {
    "site": "Site choice",
    "tempo": "Execute tempo",
    "contact": "First-duel location",
    "operator": "Operator buy",
    "fold": "Losing after the first death",
    "danger": "Round win rate in the situation",
    "utility": "Opening utility",
    "retake": "Retake",
    "tell": "Early tell",
}


def _check(rows: pd.DataFrame, key: str, by: tuple[str, ...], kind: str, values: set | None = None) -> dict:
    """Generic walk-forward check of 'team does <key = value> more than the league' habits."""
    min_n, min_share, min_lift = FLAG_RULES[kind]
    league = rows.groupby(["map", *by])[key].value_counts(normalize=True).to_dict()
    acc = {"flags": 0, "rounds": 0, "next_hits": 0, "hist_sum": 0.0, "league_sum": 0.0}
    for _, g in rows.groupby(["team_id", "map"]):
        mp = g["map"].iloc[0]
        for _, nxt in g.groupby("series_id"):
            day = nxt["dt"].iloc[0]
            hist = g[(g["dt"] < day) & (g["dt"] >= day - pd.Timedelta(days=WINDOW_DAYS))]
            if len(hist) < min_n:
                continue
            for k, hb in hist.groupby(list(by)):
                if len(hb) < min_n:
                    continue
                k = k if isinstance(k, tuple) else (k,)
                target = nxt
                for col, v in zip(by, k):
                    target = target[target[col] == v]
                if target.empty:
                    continue
                for val, share in hb[key].value_counts(normalize=True).items():
                    if values is not None and val not in values:
                        continue
                    base = league.get((mp, *k, val), 0.0)
                    if share >= min_share and share - base >= min_lift:
                        n = len(target)
                        acc["flags"] += 1
                        acc["rounds"] += n
                        acc["next_hits"] += int((target[key] == val).sum())
                        acc["hist_sum"] += share * n
                        acc["league_sum"] += base * n
    return _finish(acc)


def _finish(acc: dict) -> dict:
    n = max(acc["rounds"], 1)
    hist, nxt, league = acc["hist_sum"] / n, acc["next_hits"] / n, acc["league_sum"] / n
    edge = hist - league
    return {
        "flags": acc["flags"],
        "rounds": acc["rounds"],
        "history": round(hist, 4),
        "next": round(nxt, 4),
        "league": round(league, 4),
        "carryover": round((nxt - league) / edge, 3) if edge > 0 and acc["rounds"] else None,
    }


def _utility_check(rounds: pd.DataFrame, utility: pd.DataFrame) -> dict:
    """Signature opening utility: agent + ability cast from the same zone in >= 40% of the team's
    rounds with that agent, at least 20 pp above other players of the agent."""
    min_n, min_share, min_lift = FLAG_RULES["utility"]
    cols = ["series_id", "game_id", "round", "team_id", "map", "side", "date", "comp"]
    r = rounds[cols]
    u = utility[utility["t"] <= OPENING_UTILITY_SECONDS].drop_duplicates(
        ["series_id", "game_id", "round", "team_id", "agent", "ability", "zone"])
    u = u.merge(r.drop(columns="comp"), on=["series_id", "game_id", "round", "team_id"])
    ar = r.assign(agent=r["comp"].str.split(",")).explode("agent")
    ar["dt"] = pd.to_datetime(ar["date"])
    u["dt"] = pd.to_datetime(u["date"])
    lden = ar.groupby(["map", "side", "agent"]).size()
    lnum = u.groupby(["map", "side", "agent", "ability", "zone"]).size()
    lshare = (lnum / lden.reindex(lnum.index.droplevel([3, 4])).values).to_dict()

    acc = {"flags": 0, "rounds": 0, "next_hits": 0, "hist_sum": 0.0, "league_sum": 0.0}
    ar_groups = {k: g for k, g in ar.groupby(["team_id", "map", "side"])}
    for (team, mp, side), g in u.groupby(["team_id", "map", "side"]):
        a = ar_groups.get((team, mp, side))
        if a is None:
            continue
        for sid, na in a.groupby("series_id"):
            day = na["dt"].iloc[0]
            window = (a["dt"] < day) & (a["dt"] >= day - pd.Timedelta(days=WINDOW_DAYS))
            ha = a[window]
            if ha.empty:
                continue
            hu = g[(g["dt"] < day) & (g["dt"] >= day - pd.Timedelta(days=WINDOW_DAYS))]
            den = ha.groupby("agent").size()
            nden = na.groupby("agent").size()
            nu = g[g["series_id"] == sid].groupby(["agent", "ability", "zone"]).size()
            for (ag, ab, z), k in hu.groupby(["agent", "ability", "zone"]).size().items():
                n = int(den.get(ag, 0))
                if n < min_n or not nden.get(ag, 0):
                    continue
                share, base = k / n, lshare.get((mp, side, ag, ab, z), 0.0)
                if share >= min_share and share - base >= min_lift:
                    nn = int(nden[ag])
                    acc["flags"] += 1
                    acc["rounds"] += nn
                    acc["next_hits"] += int(nu.get((ag, ab, z), 0))
                    acc["hist_sum"] += share * nn
                    acc["league_sum"] += base * nn
    return _finish(acc)


def _tell_check(rounds: pd.DataFrame, utility: pd.DataFrame) -> dict:
    """Early tells: a cue in the first 15 s flagged in the team's history; next series, does the cue
    still point to the same plant site? The league baseline is the league's share of that site."""
    att = rounds[(rounds["side"] == "attacker") & rounds["planted"] & rounds["plant_site"].ne("")]
    cues = tell_cues(att, utility)
    league = att.groupby("map")["plant_site"].value_counts(normalize=True).to_dict()
    acc = {"flags": 0, "rounds": 0, "next_hits": 0, "hist_sum": 0.0, "league_sum": 0.0}
    cue_groups = {k: g for k, g in cues.groupby(["team_id", "map"])}
    for (team, mp), g in att.groupby(["team_id", "map"]):
        tc = cue_groups.get((team, mp))
        if tc is None:
            continue
        for sid, nxt in g.groupby("series_id"):
            day = nxt["dt"].iloc[0]
            lo = day - pd.Timedelta(days=WINDOW_DAYS)
            hist = g[(g["dt"] < day) & (g["dt"] >= lo)]
            if hist.empty:
                continue
            tells = rank_tells(tc[(tc["dt"] < day) & (tc["dt"] >= lo)],
                               hist["plant_site"].value_counts(normalize=True).to_dict())
            if tells.empty:
                continue
            nc = tc[tc["series_id"] == sid]
            for r in tells.itertuples():
                hit = nc[(nc["cue_type"] == r.cue_type) & (nc["agent"] == r.agent)
                         & (nc["ability"] == r.ability) & (nc["zone"] == r.zone)]
                if hit.empty:
                    continue
                n = len(hit)
                acc["flags"] += 1
                acc["rounds"] += n
                acc["next_hits"] += int((hit["plant_site"] == r.site).sum())
                acc["hist_sum"] += r.rate * n
                acc["league_sum"] += league.get((mp, r.site), 0.0) * n
    return _finish(acc)


def carryover_table(df: pd.DataFrame, utility: pd.DataFrame | None = None) -> dict[str, dict]:
    d = df.assign(dt=pd.to_datetime(df["date"]))
    att_planted = d[(d["side"] == "attacker") & d["planted"] & d["plant_site"].ne("")]
    def_planted = d[(d["side"] == "defender") & d["enemy_planted"] & d["plant_site"].ne("")]
    fk = d[d["fk_known"]]
    out = {
        "site": _check(att_planted, "plant_site", ("buy",), "site"),
        "tempo": _check(att_planted.assign(fast=att_planted["plant_time"] < 40), "fast", ("buy",), "tempo"),
        "contact": _check(fk, "fk_zone", ("side", "buy"), "contact"),
        "operator": _check(d.assign(op=d["n_op"] > 0), "op", ("side", "buy"), "operator", {True}),
        "fold": _check(fk[~fk["fk_won"]], "won", ("side",), "fold", {False}),
        "danger": _check(d, "won", ("side", "buy"), "danger"),
        "retake": _check(def_planted, "won", ("plant_site",), "retake", {False}),
    }
    if utility is not None and not utility.empty:
        out["utility"] = _utility_check(df, utility)
        out["tell"] = _tell_check(d, utility)
    return out


# ---------------------------------------------------------------- plain predictors


def _probs(counts: Counter, n: int, prior: dict[str, float]) -> dict[str, float]:
    return {s: (counts.get(s, 0) + SMOOTH * p) / (n + SMOOTH) for s, p in prior.items()}


def predictor_check(df: pd.DataFrame) -> dict:
    att = df[(df["side"] == "attacker") & df["planted"] & df["plant_site"].ne("")]
    prior_map = {m: g["plant_site"].value_counts(normalize=True).to_dict() for m, g in att.groupby("map")}
    site = {k: {"hit": 0, "logloss": 0.0} for k in ("league", "team", "situation")}
    n_site = 0
    for (_, mp), g in att.groupby(["team_id", "map"]):
        prior = prior_map[mp]
        overall, by_buy, n_all, n_buy = Counter(), defaultdict(Counter), 0, Counter()
        for _, series in g.sort_values("date").groupby(["date", "series_id"], sort=True):
            if n_all >= MIN_HISTORY:
                for r in series.itertuples():
                    p_team = _probs(overall, n_all, prior)
                    p_sit = _probs(by_buy[r.buy], n_buy[r.buy], p_team) if n_buy[r.buy] >= FALLBACK_N else p_team
                    for name, p in (("league", prior), ("team", p_team), ("situation", p_sit)):
                        site[name]["hit"] += int(max(p, key=p.get) == r.plant_site)
                        site[name]["logloss"] -= math.log(max(p.get(r.plant_site, 1e-6), 1e-6))
                    n_site += 1
            for r in series.itertuples():
                overall[r.plant_site] += 1
                by_buy[r.buy][r.plant_site] += 1
                n_all += 1
                n_buy[r.buy] += 1

    d = df.assign(op=(df["n_op"] > 0).astype(float))
    prior_side = d.groupby(["map", "side"])["op"].mean().to_dict()
    prior_buy = d.groupby(["map", "side", "buy"])["op"].mean().to_dict()
    sq = {"league": 0.0, "team": 0.0, "situation": 0.0}
    n_op = 0
    for (_, mp, side), g in d.groupby(["team_id", "map", "side"]):
        base_side = prior_side[(mp, side)]
        k_all = n_all = 0.0
        k_buy, n_buy = Counter(), Counter()
        for _, series in g.sort_values("date").groupby(["date", "series_id"], sort=True):
            if n_all >= MIN_HISTORY:
                for r in series.itertuples():
                    league = prior_buy.get((mp, side, r.buy), base_side)
                    team_p = (k_all + SMOOTH * base_side) / (n_all + SMOOTH)
                    sit = ((k_buy[r.buy] + SMOOTH * league) / (n_buy[r.buy] + SMOOTH)
                           if n_buy[r.buy] >= FALLBACK_N else (team_p + league) / 2)
                    for name, p in (("league", league), ("team", team_p), ("situation", sit)):
                        sq[name] += (p - r.op) ** 2
                    n_op += 1
            for r in series.itertuples():
                k_all += r.op
                n_all += 1
                k_buy[r.buy] += r.op
                n_buy[r.buy] += 1

    return {
        "site_rounds": n_site,
        "site_accuracy": {k: round(v["hit"] / n_site, 4) for k, v in site.items()},
        "site_logloss": {k: round(v["logloss"] / n_site, 4) for k, v in site.items()},
        "op_rounds": n_op,
        "op_brier": {k: round(v / n_op, 4) for k, v in sq.items()},
    }


def run_backtest(df: pd.DataFrame, utility: pd.DataFrame | None = None, write: bool = True) -> dict:
    summary = {
        "carryover": carryover_table(df, utility),
        "predictors": predictor_check(df),
        "settings": {"window_days": WINDOW_DAYS, "rules": FLAG_RULES, "smooth": SMOOTH,
                     "fallback_n": FALLBACK_N, "min_history": MIN_HISTORY},
    }
    if write:
        BACKTEST_FILE.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def load_backtest() -> dict | None:
    if BACKTEST_FILE.exists():
        return json.loads(BACKTEST_FILE.read_text(encoding="utf-8"))
    return None


def carryover_for_kinds(carryover: dict, min_carry: float) -> set[str]:
    return {k for k, v in (carryover or {}).items() if (v.get("carryover") or 0) >= min_carry}


def trust_key(carryover: float | None) -> str:
    if carryover is None:
        return "untested"
    if carryover >= 0.4:
        return "holds"
    if carryover >= 0.15:
        return "partly"
    return "rarely"


def trust_label(carryover: float | None, lang: str = "en") -> str:
    from .i18n import trust_text

    return trust_text(lang, trust_key(carryover))
