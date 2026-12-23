"""Situational scouting: what does this team do in *this* round situation, compared with the league?

A situation is map + side + buy type + momentum (last results) + score pressure. Every number is
reported with its sample size and compared with every other team in the same situation, so a
coach can tell a real habit from something every team does.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

MIN_ROUNDS = 8           # below this, the situation is widened (see match_situation)
OPENING_SECONDS = 40


@dataclass
class Situation:
    team_id: str
    map: str
    side: str                       # side of the scouted team: attacker / defender
    buy: str | None = None          # None = any
    momentum: str | None = None
    pressure: str | None = None
    since: str | None = None        # ISO date; only rounds on or after it

    def label(self) -> str:
        parts = [self.map.title(), self.side.title()]
        parts += [p for p in (self.buy, self.momentum, self.pressure) if p]
        return " · ".join(parts)


@dataclass
class Match:
    team: pd.DataFrame
    league: pd.DataFrame
    situation: Situation
    widened: list[str] = field(default_factory=list)


def _apply(df: pd.DataFrame, s: Situation, team: bool) -> pd.DataFrame:
    m = (df["map"] == s.map) & (df["side"] == s.side)
    if team:
        m &= df["team_id"] == s.team_id
        if s.since:
            m &= df["date"] >= s.since
    else:
        m &= df["team_id"] != s.team_id
    if s.buy:
        m &= df["buy"] == s.buy
    if s.momentum:
        m &= df["momentum"] == s.momentum
    if s.pressure:
        m &= df["pressure"] == s.pressure
    return df[m]


def match_situation(df: pd.DataFrame, s: Situation, min_rounds: int = MIN_ROUNDS) -> Match:
    """Select the team's rounds in the situation. If there are too few, drop the least important
    filter first (pressure, then momentum, then buy) and say so."""
    cur = Situation(**vars(s))
    widened = []
    team = _apply(df, cur, True)
    for attr, label in (("pressure", "score pressure"), ("momentum", "momentum"), ("buy", "buy type")):
        if len(team) >= min_rounds or getattr(cur, attr) is None:
            continue
        setattr(cur, attr, None)
        widened.append(label)
        team = _apply(df, cur, True)
    return Match(team, _apply(df, cur, False), cur, widened)


# ---------------------------------------------------------------- profile


def _rate(mask: pd.Series) -> float:
    return float(mask.mean()) if len(mask) else float("nan")


def _shares(series: pd.Series) -> dict[str, float]:
    s = series[series.astype(bool)]
    return (s.value_counts(normalize=True)).to_dict() if len(s) else {}


def profile(rows: pd.DataFrame, side: str) -> dict:
    """Plain metrics for a set of team-rounds."""
    n = len(rows)
    out: dict = {"n": n}
    if not n:
        return out
    out["win"] = _rate(rows["won"])
    out["buy"] = rows["buy"].value_counts(normalize=True).to_dict()
    out["op_rate"] = _rate(rows["n_op"] > 0)
    holders = rows.loc[rows["n_op"] > 0, "op_holder"].str.split(",").explode()
    out["op_holders"] = holders.value_counts().to_dict()
    op_rounds = rows[rows["n_op"] > 0]
    out["op_rounds"] = len(op_rounds)
    out["op_died_first"] = _rate(op_rounds["op_died_first"]) if len(op_rounds) else float("nan")
    fk = rows[rows["fk_known"]]
    out["fk_won"] = _rate(fk["fk_won"])
    out["fk_time"] = float(fk["fk_time"].median()) if len(fk) else float("nan")
    out["fk_zones"] = fk["fk_zone"].value_counts().to_dict()
    out["fk_n"] = len(fk)
    with_fk, without_fk = fk[fk["fk_won"]], fk[~fk["fk_won"]]
    out["win_with_fk"] = _rate(with_fk["won"])
    out["win_without_fk"] = _rate(without_fk["won"])
    out["n_with_fk"], out["n_without_fk"] = len(with_fk), len(without_fk)
    if side == "attacker":
        planted = rows[rows["planted"]]
        out["plant_rate"] = _rate(rows["planted"])
        out["n_planted"] = len(planted)
        out["sites"] = planted["plant_site"].value_counts().to_dict()
        out["site_share"] = _shares(planted["plant_site"])
        out["plant_time"] = float(planted["plant_time"].median()) if len(planted) else float("nan")
        out["fast_exec"] = _rate(planted["plant_time"] < 40) if len(planted) else float("nan")
    else:
        hit = rows[rows["enemy_planted"]]
        out["n_enemy_planted"] = len(hit)
        out["enemy_sites"] = hit["plant_site"].value_counts().to_dict()
        out["retake_win"] = {
            site: (int(g["won"].sum()), len(g)) for site, g in hit.groupby("plant_site") if site
        }
        out["no_plant_win"] = _rate(rows.loc[~rows["enemy_planted"], "won"])
    return out


# ---------------------------------------------------------------- situation matrix


def situation_matrix(df: pd.DataFrame, team_id: str, mp: str, side: str, since: str | None,
                     by: tuple[str, ...] = ("buy", "momentum"), min_n: int = 4) -> pd.DataFrame:
    """One row per situation with the team's numbers next to the league's."""
    from .config import BUY_ORDER, MOMENTUM_ORDER

    base = df[(df["map"] == mp) & (df["side"] == side)]
    team = base[base["team_id"] == team_id]
    if since:
        team = team[team["date"] >= since]
    league = base[base["team_id"] != team_id]
    rows = []
    for key, g in team.groupby(list(by)):
        key = key if isinstance(key, tuple) else (key,)
        if len(g) < min_n:
            continue
        lg = league
        for col, v in zip(by, key):
            lg = lg[lg[col] == v]
        row = dict(zip(by, key))
        row["Rounds"] = len(g)
        row["Win %"] = g["won"].mean()
        row["League win %"] = lg["won"].mean() if len(lg) else float("nan")
        row["Op %"] = (g["n_op"] > 0).mean()
        row["League Op %"] = (lg["n_op"] > 0).mean() if len(lg) else float("nan")
        row["First kill %"] = g.loc[g["fk_known"], "fk_won"].mean()
        if side == "attacker":
            planted = g[g["planted"]]
            row["Plant %"] = g["planted"].mean()
            for s in ("A", "B", "C"):
                if (base["plant_site"] == s).any():
                    row[f"{s} %"] = (planted["plant_site"] == s).mean() if len(planted) else float("nan")
        else:
            hit = g[g["enemy_planted"]]
            row["Retake win %"] = hit["won"].mean() if len(hit) else float("nan")
        rows.append(row)
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    order = {"buy": BUY_ORDER, "momentum": MOMENTUM_ORDER}
    for col in by:
        if col in order:
            out[col] = pd.Categorical(out[col], categories=order[col], ordered=True)
    return out.sort_values(list(by)).reset_index(drop=True)


# ---------------------------------------------------------------- opening utility


def opening_utility(rounds: pd.DataFrame, utility: pd.DataFrame, seconds: int = OPENING_SECONDS) -> pd.DataFrame:
    """Per (agent, ability, zone): in how many of these team-rounds it was cast in the opening seconds."""
    if utility.empty or rounds.empty:
        return pd.DataFrame(columns=["agent", "ability", "zone", "rounds", "agent_rounds", "share"])
    keys = rounds[["series_id", "game_id", "round", "team_id"]].drop_duplicates()
    u = utility[(utility["t"] <= seconds)].merge(keys, on=["series_id", "game_id", "round", "team_id"])
    if u.empty:
        return pd.DataFrame(columns=["agent", "ability", "zone", "rounds", "agent_rounds", "share"])
    u = u.drop_duplicates(["series_id", "game_id", "round", "team_id", "agent", "ability", "zone"])
    combos = u.groupby(["agent", "ability", "zone"]).size().rename("rounds").reset_index()
    # Denominator: rounds in which the team had that agent.
    comp = rounds[["comp"]].assign(agent=rounds["comp"].str.split(",")).explode("agent")
    agent_rounds = comp["agent"].value_counts().rename("agent_rounds")
    combos = combos.merge(agent_rounds, left_on="agent", right_index=True, how="left")
    combos["share"] = combos["rounds"] / combos["agent_rounds"].clip(lower=1)
    return combos.sort_values(["share", "rounds"], ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------- routes


def player_tracks(rounds: pd.DataFrame, utility: pd.DataFrame, seconds: int = OPENING_SECONDS) -> pd.DataFrame:
    """Time-ordered positions of each player in the opening seconds: utility casts plus the opening duel.

    The feed has no continuous movement, so these are the moments we know where a player stood.
    """
    keys = rounds[["series_id", "game_id", "round", "team_id"]].drop_duplicates()
    cols = ["series_id", "game_id", "round", "team_id", "player", "t", "x", "y", "zone"]
    casts = utility[utility["t"] <= seconds].merge(keys, on=["series_id", "game_id", "round", "team_id"])[cols]
    fk = rounds[rounds["fk_known"] & rounds["fk_x"].notna() & (rounds["fk_time"] <= seconds)]
    duels = pd.DataFrame({
        "series_id": fk["series_id"], "game_id": fk["game_id"], "round": fk["round"], "team_id": fk["team_id"],
        "player": fk["fk_player"], "t": fk["fk_time"], "x": fk["fk_x"], "y": fk["fk_y"], "zone": fk["fk_zone"],
    })
    tracks = pd.concat([casts, duels], ignore_index=True)
    tracks = tracks[tracks["zone"].astype(bool)]
    return tracks.sort_values(["series_id", "game_id", "round", "player", "t"]).reset_index(drop=True)


def routes(rounds: pd.DataFrame, utility: pd.DataFrame, min_rounds: int = 2, top: int = 14) -> pd.DataFrame:
    """Most common moves between callouts (zone A -> zone B) by one player in the opening seconds.

    rounds = in how many of the team's rounds the move appears; share = rounds / team rounds.
    Coordinates are the average game position of the team's points in each zone.
    """
    empty = pd.DataFrame(columns=["from", "to", "rounds", "share", "fx", "fy", "tx", "ty", "t"])
    if rounds.empty:
        return empty
    tr = player_tracks(rounds, utility)
    if tr.empty:
        return empty
    rk = ["series_id", "game_id", "round", "team_id", "player"]
    tr = tr[tr["zone"] != tr.groupby(rk)["zone"].shift()]  # collapse repeats in the same zone
    nxt = tr.groupby(rk).shift(-1)
    moves = tr.assign(to=nxt["zone"], t_to=nxt["t"]).dropna(subset=["to"]).rename(columns={"zone": "from"})
    moves = moves.drop_duplicates(["series_id", "game_id", "round", "team_id", "from", "to"])
    agg = moves.groupby(["from", "to"]).agg(rounds=("round", "size"), t=("t_to", "median")).reset_index()
    agg = agg[agg["rounds"] >= min_rounds].sort_values("rounds", ascending=False).head(top)
    if agg.empty:
        return empty
    centre = tr.groupby("zone")[["x", "y"]].mean()
    agg["share"] = agg["rounds"] / rounds[["series_id", "game_id", "round", "team_id"]].drop_duplicates().shape[0]
    agg[["fx", "fy"]] = centre.loc[agg["from"]].to_numpy()
    agg[["tx", "ty"]] = centre.loc[agg["to"]].to_numpy()
    return agg.reset_index(drop=True)


# ---------------------------------------------------------------- reads


@dataclass
class Read:
    kind: str
    headline: str
    evidence: str
    counter: str
    k: int
    n: int
    team_rate: float
    league_rate: float

    @property
    def lift(self) -> float:
        return self.team_rate - self.league_rate

    @property
    def confidence(self) -> str:
        lo = wilson_low(self.k, self.n)
        if self.n >= 15 and lo > self.league_rate:
            return "High"
        if self.n >= 8:
            return "Medium"
        return "Low"

    @property
    def score(self) -> float:
        return abs(self.lift) * math.sqrt(self.n)


def wilson_low(k: int, n: int, z: float = 1.64) -> float:
    if n == 0:
        return 0.0
    p = k / n
    den = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - margin) / den


def pct(x: float) -> str:
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{round(100 * x)}%"


def _top_holder(holders: dict[str, int]) -> str:
    return next(iter(holders), "")


# Reads whose kind was not tested directly borrow the closest tested kind.
TRUST_KIND = {"weak": "danger", "retake": None}


def carryover_for(kind: str, carryover: dict | None) -> float | None:
    if not carryover:
        return None
    key = TRUST_KIND.get(kind, kind)
    return (carryover.get(key) or {}).get("carryover") if key else None


def rank_reads(reads: list[Read], carryover: dict | None) -> list[Read]:
    """Order by evidence strength weighted by how often that kind of read repeats next match."""
    def weight(r: Read) -> float:
        c = carryover_for(r.kind, carryover)
        return r.score * (0.25 if c is None else max(c, 0.05))
    return sorted(reads, key=weight, reverse=True)


def build_reads(
    m: Match, utility: pd.DataFrame | None = None, min_n: int = 5, min_lift: float = 0.12
) -> list[Read]:
    """Turn a matched situation into ranked, evidence-backed reads with a counter for each."""
    side = m.situation.side
    tp, lp = profile(m.team, side), profile(m.league, side)
    reads: list[Read] = []
    if not tp.get("n"):
        return reads
    n = tp["n"]

    # 1. Site preference (attack)
    if side == "attacker" and tp.get("n_planted", 0) >= min_n:
        for site, k in tp["sites"].items():
            share, base = k / tp["n_planted"], lp.get("site_share", {}).get(site, 0.0)
            if share >= 0.45 and share - base >= min_lift:
                others = [s for s in lp.get("site_share", {}) if s != site]
                reads.append(Read(
                    "site", f"They go {site}",
                    f"{k}/{tp['n_planted']} plants on {site} ({pct(share)}; league {pct(base)})",
                    f"Shade your setup toward {site}: an extra player or early rotate on first {site} contact. "
                    f"Keep retake utility for {site}; {'/'.join(others) or 'the other site'} is the lower-risk gamble.",
                    k, tp["n_planted"], share, base))

        ft, lft = tp.get("fast_exec", float("nan")), lp.get("fast_exec", float("nan"))
        if not math.isnan(ft) and ft - lft >= min_lift:
            k = round(ft * tp["n_planted"])
            reads.append(Read(
                "tempo", "Fast executes",
                f"Spike down before 0:40 in {k}/{tp['n_planted']} plants ({pct(ft)}; league {pct(lft)}); "
                f"median plant at {tp['plant_time']:.0f}s",
                "Don't play for late info. Hold utility for the first 20 seconds and stack contact on entry.",
                k, tp["n_planted"], ft, lft))
        elif not math.isnan(ft) and lft - ft >= min_lift:
            k = round((1 - ft) * tp["n_planted"])
            reads.append(Read(
                "tempo", "Slow, default-heavy rounds",
                f"Plants after 0:40 in {k}/{tp['n_planted']} rounds ({pct(1 - ft)}; league {pct(1 - lft)}); "
                f"median plant at {tp['plant_time']:.0f}s",
                "Use early info utility and take map control yourself; their late hit gives you time to rotate.",
                k, tp["n_planted"], 1 - ft, 1 - lft))

    # 2. Retake weakness (defense)
    if side == "defender":
        for site, (w, k) in tp.get("retake_win", {}).items():
            lw, lk = lp.get("retake_win", {}).get(site, (0, 0))
            if k >= min_n and lk:
                rate, base = w / k, lw / lk
                if base - rate >= min_lift:
                    reads.append(Read(
                        "retake", f"Weak {site} retake",
                        f"Won {w}/{k} rounds after a {site} plant ({pct(rate)}; league {pct(base)})",
                        f"Commit to {site}: get the plant down and play post-plant crossfires and lineups.",
                        k - w, k, 1 - rate, 1 - base))

    # 3. Operator
    op, lop = tp.get("op_rate", 0.0), lp.get("op_rate", 0.0)
    k_op = int((m.team["n_op"] > 0).sum())
    if k_op >= 3 and op - lop >= min_lift / 2:
        holder = _top_holder(tp["op_holders"])
        zones = m.team[(m.team["n_op"] > 0) & m.team["fk_player"].eq(holder)]["fk_zone"].value_counts()
        where = f" Their {holder} usually takes first contact at {zones.index[0]}." if len(zones) else ""
        died = tp.get("op_died_first", float("nan"))
        reads.append(Read(
            "operator", f"Operator likely ({holder})",
            f"Op bought in {k_op}/{n} rounds ({pct(op)}; league {pct(lop)})." + where,
            "Don't dry-peek long angles. Flash or smoke the Op angle before you swing; "
            "trading the Op player first breaks their setup"
            + (f" (the Op died first in {pct(died)} of their Op rounds)." if not math.isnan(died) else "."),
            k_op, n, op, lop))
    elif n >= 10 and lop - op >= min_lift and lop >= 0.15:
        reads.append(Read(
            "operator", "No Operator here",
            f"Op bought in {k_op}/{n} rounds ({pct(op)}; league {pct(lop)})",
            "Long angles are safer than usual: rifles can contest them with standard peeks.",
            n - k_op, n, 1 - op, 1 - lop))

    # 4. Opening duel location
    if tp.get("fk_n", 0) >= min_n:
        league_zone = m.league.loc[m.league["fk_known"], "fk_zone"].value_counts(normalize=True)
        for zone, k in list(tp["fk_zones"].items())[:3]:
            share, base = k / tp["fk_n"], float(league_zone.get(zone, 0.0))
            if share >= 0.25 and share - base >= min_lift * 0.8 and k >= 3:
                t = m.team.loc[m.team["fk_zone"] == zone, "fk_time"].median()
                reads.append(Read(
                    "contact", f"First duel at {zone}",
                    f"Their opening duel happens at {zone} in {k}/{tp['fk_n']} rounds "
                    f"({pct(share)}; league {pct(base)}), around {t:.0f}s into the round",
                    f"Pre-set a crossfire or utility on {zone} before {max(t - 3, 0):.0f}s; "
                    "don't give them the first trade there for free.",
                    k, tp["fk_n"], share, base))

    # 5. Opening-duel dependence
    if tp.get("n_without_fk", 0) >= min_n and lp.get("n_without_fk", 0):
        r, base = tp["win_without_fk"], lp["win_without_fk"]
        if base - r >= min_lift * 0.8:
            losses = tp["n_without_fk"] - round(r * tp["n_without_fk"])
            reads.append(Read(
                "fold", "Fold after losing the first duel",
                f"Without the first kill they win only {pct(r)} of rounds (league {pct(base)}); "
                f"with it, {pct(tp['win_with_fk'])}",
                "Invest utility in winning the opening fight. One early pick decides most of these rounds.",
                losses, tp["n_without_fk"], 1 - r, 1 - base))

    # 6. Situation win rate (e.g. dangerous ecos)
    w, lw = tp["win"], lp.get("win", float("nan"))
    if n >= min_n and not math.isnan(lw) and abs(w - lw) >= min_lift:
        k = int(m.team["won"].sum())
        if w > lw:
            reads.append(Read(
                "danger", "They over-perform here",
                f"Won {k}/{n} rounds in this situation ({pct(w)}; league {pct(lw)})",
                "Respect it: no hero peeks, trade in pairs, take the fights they are forced into.",
                k, n, w, lw))
        else:
            reads.append(Read(
                "weak", "They under-perform here",
                f"Won {k}/{n} rounds in this situation ({pct(w)}; league {pct(lw)})",
                "Play your standard round with confidence; this is a spot to take, not to gamble on.",
                n - k, n, 1 - w, 1 - lw))

    # 7. Signature opening utility
    if utility is not None and not utility.empty:
        team_u = opening_utility(m.team, utility)
        league_u = opening_utility(m.league, utility)
        lookup = {(r.agent, r.ability, r.zone): r.share for r in league_u.itertuples()}
        for r in team_u.head(15).itertuples():
            base = lookup.get((r.agent, r.ability, r.zone), 0.0)
            if r.agent_rounds >= min_n and r.share >= 0.4 and r.share - base >= 0.2:
                reads.append(Read(
                    "utility", f"{r.agent.title()} {r.ability.replace('-', ' ')} from {r.zone}",
                    f"Cast from {r.zone} in the first {OPENING_SECONDS}s in {r.rounds}/{r.agent_rounds} of "
                    f"their {r.agent.title()} rounds ({pct(r.share)}; other {r.agent.title()} players "
                    f"{pct(base)})",
                    f"The {r.agent.title()} player stands in {r.zone} early: pre-aim or punish the cast "
                    "position, and plan your entry around that utility.",
                    int(r.rounds), int(r.agent_rounds), float(r.share), float(base)))
                if sum(1 for x in reads if x.kind == "utility") >= 3:
                    break

    reads.sort(key=lambda r: r.score, reverse=True)
    return reads
