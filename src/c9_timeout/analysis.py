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

    def label(self, lang: str = "en") -> str:
        from .i18n import val

        parts = [self.map.title(), val(lang, self.side) if lang != "en" else self.side.title()]
        parts += [val(lang, p) for p in (self.buy, self.momentum, self.pressure) if p]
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


def operator_profile(rows: pd.DataFrame, league_rows: pd.DataFrame) -> dict:
    """Aggregate Operator usage, holder shares, opening deaths and holder opening-duel zones."""
    if rows.empty:
        return {"rounds": 0, "op_rounds": 0, "buys": [], "holders": [],
                "death": {"known_rounds": 0, "first_rounds": 0, "first_rate": None,
                          "first_wins": 0, "first_win_rate": None, "other_rounds": 0,
                          "other_wins": 0, "other_win_rate": None}, "zones": []}

    from .config import BUY_ORDER

    op_mask = rows["n_op"].fillna(0) > 0
    op_rows = rows[op_mask]
    buy_values = rows["buy"].dropna().unique().tolist()
    buy_order = {buy: i for i, buy in enumerate(BUY_ORDER)}
    buys = []
    for buy in sorted(buy_values, key=lambda buy_value: (buy_order.get(buy_value, len(buy_order)), str(buy_value))):
        team_buy = rows[rows["buy"] == buy]
        league_buy = league_rows[league_rows["buy"] == buy] if not league_rows.empty else league_rows
        team_op = int((team_buy["n_op"].fillna(0) > 0).sum())
        league_op = int((league_buy["n_op"].fillna(0) > 0).sum()) if len(league_buy) else 0
        buys.append({"buy": buy, "rounds": len(team_buy), "op_rounds": team_op,
                     "rate": team_op / len(team_buy) if len(team_buy) else None,
                     "league_rounds": len(league_buy), "league_op_rounds": league_op,
                     "league_rate": league_op / len(league_buy) if len(league_buy) else None})

    holder_rounds: dict[str, int] = {}
    holders_by_round: list[set[str]] = []
    for value in op_rows["op_holder"].fillna(""):
        names = {name.strip() for name in str(value).split(",") if name.strip()}
        holders_by_round.append(names)
        for name in names:
            holder_rounds[name] = holder_rounds.get(name, 0) + 1
    holders = [{"player": player, "rounds": count, "share": count / len(op_rows)}
               for player, count in sorted(holder_rounds.items(), key=lambda item: (-item[1], item[0]))]

    known_op = op_rows[op_rows["fk_known"].fillna(False).astype(bool)]
    first = known_op[known_op["op_died_first"].fillna(False).astype(bool)]
    other = known_op[~known_op["op_died_first"].fillna(False).astype(bool)]
    death = {
        "known_rounds": len(known_op), "first_rounds": len(first),
        "first_rate": len(first) / len(known_op) if len(known_op) else None,
        "first_wins": int(first["won"].fillna(False).sum()),
        "first_win_rate": float(first["won"].mean()) if len(first) else None,
        "other_rounds": len(other), "other_wins": int(other["won"].fillna(False).sum()),
        "other_win_rate": float(other["won"].mean()) if len(other) else None,
    }

    zone_results: dict[str, list[int]] = {}
    for row, holders_this_round in zip(op_rows.itertuples(), holders_by_round):
        zone = row.fk_zone
        player = row.fk_player
        if (pd.isna(row.fk_known) or not bool(row.fk_known) or pd.isna(zone) or not str(zone).strip()
                or pd.isna(player) or str(player) not in holders_this_round):
            continue
        counts = zone_results.setdefault(str(zone).strip(), [0, 0, 0])
        counts[0] += 1
        if bool(row.fk_won):
            counts[1] += 1
        else:
            counts[2] += 1
    zones = [{"zone": zone, "rounds": counts[0], "won": counts[1], "lost": counts[2]}
             for zone, counts in sorted(zone_results.items(), key=lambda item: (-item[1][0], item[0]))]

    return {"rounds": len(rows), "op_rounds": len(op_rows), "buys": buys, "holders": holders,
            "death": death, "zones": zones}


def weapon_buy_profile(rows: pd.DataFrame, league_rows: pd.DataFrame) -> dict | None:
    """Compare primary-weapon player shares and multi-sniper/shotgun rounds by buy type."""
    if "primary_weapons" not in rows:
        return None

    from .config import BUY_ORDER

    sniper_weapons = {"operator", "outlaw", "marshal"}
    shotgun_weapons = {"judge", "bucky"}

    def summarize(group: pd.DataFrame) -> tuple[dict[str, int], int, int, int]:
        counts: dict[str, int] = {}
        sniper_rounds = shotgun_rounds = player_count = 0
        for weapon_value in group["primary_weapons"].fillna(""):
            round_weapons = [weapon.strip().casefold() for weapon in str(weapon_value).split(",") if weapon.strip()]
            player_count += len(round_weapons)
            for weapon in round_weapons:
                counts[weapon] = counts.get(weapon, 0) + 1
            sniper_rounds += sum(weapon in sniper_weapons for weapon in round_weapons) >= 2
            shotgun_rounds += any(weapon in shotgun_weapons for weapon in round_weapons)
        return counts, player_count, sniper_rounds, shotgun_rounds

    buy_order = {buy: i for i, buy in enumerate(BUY_ORDER)}
    buys = []
    buy_values = rows["buy"].dropna().unique().tolist()
    for buy in sorted(buy_values, key=lambda buy_value: (buy_order.get(buy_value, len(buy_order)), str(buy_value))):
        team_buy = rows[rows["buy"] == buy]
        league_buy = league_rows[league_rows["buy"] == buy] if not league_rows.empty else league_rows
        team_counts, team_player_count, team_snipers, team_shotguns = summarize(team_buy)
        if "primary_weapons" in league_buy:
            league_counts, league_player_count, league_snipers, league_shotguns = summarize(league_buy)
        else:
            league_counts, league_player_count, league_snipers, league_shotguns = {}, 0, 0, 0
        weapon_rows = [{
            "weapon": weapon, "players": count, "share": count / team_player_count if team_player_count else None,
            "league_players": league_counts.get(weapon, 0),
            "league_share": league_counts.get(weapon, 0) / league_player_count if league_player_count else None,
        } for weapon, count in sorted(team_counts.items(), key=lambda item: (-item[1], item[0]))[:5]]
        buys.append({
            "buy": buy, "rounds": len(team_buy), "league_rounds": len(league_buy),
            "players": team_player_count, "league_players": league_player_count, "weapons": weapon_rows,
            "second_sniper_rounds": team_snipers,
            "second_sniper_rate": team_snipers / len(team_buy) if len(team_buy) else None,
            "league_second_sniper_rounds": league_snipers,
            "league_second_sniper_rate": league_snipers / len(league_buy) if len(league_buy) else None,
            "shotgun_rounds": team_shotguns,
            "shotgun_rate": team_shotguns / len(team_buy) if len(team_buy) else None,
            "league_shotgun_rounds": league_shotguns,
            "league_shotgun_rate": league_shotguns / len(league_buy) if len(league_buy) else None,
        })
    return {"buys": buys}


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
    template: str
    params: dict
    k: int
    n: int
    team_rate: float
    league_rate: float

    def text(self, lang: str = "en") -> tuple[str, str, str]:
        from .i18n import read_text

        return read_text(lang, self.template, self.params)

    @property
    def headline(self) -> str:
        return self.text()[0]

    @property
    def evidence(self) -> str:
        return self.text()[1]

    @property
    def counter(self) -> str:
        return self.text()[2]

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

    @property
    def interval(self) -> tuple[float, float]:
        """90% Wilson interval of the team rate: shows how loose a small sample really is."""
        return wilson_low(self.k, self.n), wilson_high(self.k, self.n)


def wilson_low(k: int, n: int, z: float = 1.64) -> float:
    if n == 0:
        return 0.0
    p = k / n
    den = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - margin) / den


def wilson_high(k: int, n: int, z: float = 1.64) -> float:
    """Upper end of the Wilson interval; the mirror of wilson_low."""
    if n == 0:
        return 1.0
    p = k / n
    den = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre + margin) / den


def pct(x: float) -> str:
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{round(100 * x)}%"


def _top_holder(holders: dict[str, int]) -> str:
    return next(iter(holders), "")


TELL_SECONDS = 15
TELL_RULES = (6, 0.65, 0.20)  # min cue rounds, min P(site | cue), min lift over the team's site share
TELL_TOP = 5
_KEYS = ["series_id", "game_id", "round", "team_id"]
_CUE = ["cue_type", "agent", "ability", "zone"]
TELL_COLUMNS = [*_CUE, "site", "k", "n_cue", "rate", "base", "lift", "median_t"]


def tell_cues(rows: pd.DataFrame, utility: pd.DataFrame, seconds: int = TELL_SECONDS) -> pd.DataFrame:
    """One row per (attack round with a plant, early cue): utility casts and the opening-duel zone.

    Kept separate from the ranking so the backtest can cut the same table by date."""
    plants = rows[(rows["side"] == "attacker") & rows["planted"] & rows["plant_site"].ne("")]
    extra = [c for c in ("map", "dt") if c in plants.columns]
    base = plants[_KEYS + ["plant_site", *extra]]
    cols = _KEYS + [*_CUE, "t", "plant_site", *extra]
    early = utility[(utility["t"] <= seconds) & utility["zone"].astype(bool)]
    casts = early[_KEYS + ["agent", "ability", "zone", "t"]].merge(base, on=_KEYS).assign(cue_type="utility")
    fk = plants[plants["fk_known"] & (plants["fk_time"] <= seconds) & plants["fk_zone"].astype(bool)]
    duels = fk[_KEYS + ["plant_site", *extra]].assign(
        cue_type="duel", agent="", ability="", zone=fk["fk_zone"], t=fk["fk_time"])
    out = pd.concat([casts[cols], duels[cols]], ignore_index=True)
    return out.drop_duplicates(_KEYS + _CUE).reset_index(drop=True)


def rank_tells(cues: pd.DataFrame, site_share: dict[str, float]) -> pd.DataFrame:
    """Flag cues that point to one plant site far more than the team's usual share of that site."""
    min_n, min_rate, min_lift = TELL_RULES
    if cues.empty:
        return pd.DataFrame(columns=TELL_COLUMNS)
    n_cue = cues.groupby(_CUE).agg(n_cue=("t", "size"), median_t=("t", "median"))
    hits = cues.groupby([*_CUE, "plant_site"]).size().rename("k").reset_index()
    out = hits.merge(n_cue.reset_index(), on=_CUE).rename(columns={"plant_site": "site"})
    out["rate"] = out["k"] / out["n_cue"]
    out["base"] = out["site"].map(site_share).fillna(0.0)
    out["lift"] = out["rate"] - out["base"]
    out = out[(out["n_cue"] >= min_n) & (out["rate"] >= min_rate) & (out["lift"] >= min_lift)]
    out = out.assign(score=out["lift"] * out["n_cue"] ** 0.5).sort_values("score", ascending=False)
    return out.head(TELL_TOP)[TELL_COLUMNS].reset_index(drop=True)


def early_tells(rows: pd.DataFrame, utility: pd.DataFrame, seconds: int = TELL_SECONDS) -> pd.DataFrame:
    """In-round cues in the first seconds that predict where the attackers plant.

    Site habits rarely repeat across matches; this tests whether in-round cues do."""
    plants = rows[(rows["side"] == "attacker") & rows["planted"] & rows["plant_site"].ne("")]
    if plants.empty:
        return pd.DataFrame(columns=TELL_COLUMNS)
    share = plants["plant_site"].value_counts(normalize=True).to_dict()
    return rank_tells(tell_cues(rows, utility, seconds), share)


RECENT_SERIES, RECENT_MIN_ROUNDS, RECENT_MIN_SHIFT, RECENT_TOP = 2, 8, 0.20, 4
CHANGE_COLUMNS = ["kind", "agent", "ability", "zone", "site", "k_recent", "n_recent", "k_prior", "n_prior", "shift"]


def _split_recent(rows: pd.DataFrame, series: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Last `series` series (by date, then id) versus every earlier round of the window."""
    order = rows.groupby("series_id")["date"].min().reset_index().sort_values(["date", "series_id"])
    recent_ids = set(order["series_id"].tail(series))
    mask = rows["series_id"].isin(recent_ids)
    return rows[mask], rows[~mask]


def _shift_items(counts: dict, kind: str, parts: tuple[tuple[int, dict], tuple[int, dict]],
                 min_rounds: int, min_shift: float) -> list[dict]:
    """Compare per-item counts between the recent part and the prior part; keep shifts of at least min_shift."""
    (n_new, new), (n_old, old) = parts
    if n_new < min_rounds or n_old < min_rounds:
        return []
    out = []
    for key in set(new) | set(old):
        k_new, k_old = new.get(key, 0), old.get(key, 0)
        shift = k_new / n_new - k_old / n_old
        if abs(shift) >= min_shift - 1e-9:
            out.append({"kind": kind, **counts[key], "k_recent": k_new, "n_recent": n_new,
                        "k_prior": k_old, "n_prior": n_old, "shift": shift})
    return out


def _count_by(df: pd.DataFrame, cols: list[str]) -> dict:
    return {key if isinstance(key, tuple) else (key,): int(n) for key, n in df.groupby(cols).size().items()}


def recent_changes(rows: pd.DataFrame, utility: pd.DataFrame, series: int = RECENT_SERIES,
                   min_rounds: int = RECENT_MIN_ROUNDS, min_shift: float = RECENT_MIN_SHIFT,
                   top: int = RECENT_TOP) -> pd.DataFrame:
    """What the team does differently in its last `series` series on this map versus the rest of the window.

    A new strategy or roster shows up here before it moves the long-run averages, so a habit that just
    appeared or vanished is a better bet than the window average. `rows` are one team's rounds on one map
    and side. Compares Operator buys, plant-site shares (attack), retake wins by site (defense) and the
    opening-utility combos; each side of a comparison needs `min_rounds` rounds."""
    empty = pd.DataFrame(columns=CHANGE_COLUMNS)
    if rows.empty or rows["series_id"].nunique() < 2:
        return empty
    new, old = _split_recent(rows, series)
    if new.empty or old.empty:
        return empty
    items: list[dict] = []
    op = [(len(p), {(True,): int((p["n_op"] > 0).sum())}) for p in (new, old)]
    items += _shift_items({(True,): {}}, "operator", (op[0], op[1]), min_rounds, min_shift)
    side = rows["side"].iloc[0]
    if side == "attacker":
        pl = [p[p["planted"] & p["plant_site"].ne("")] for p in (new, old)]
        c = [_count_by(p, ["plant_site"]) if len(p) else {} for p in pl]
        meta = {k: {"site": k[0]} for k in set(c[0]) | set(c[1])}
        items += _shift_items(meta, "site", ((len(pl[0]), c[0]), (len(pl[1]), c[1])), min_rounds, min_shift)
    else:
        hit = [p[p["enemy_planted"] & p["plant_site"].ne("")] for p in (new, old)]
        for site in sorted(set(hit[0]["plant_site"]) | set(hit[1]["plant_site"])):
            g = [h[h["plant_site"] == site] for h in hit]
            items += _shift_items({(True,): {"site": site}}, "retake",
                                  ((len(g[0]), {(True,): int(g[0]["won"].sum())}),
                                   (len(g[1]), {(True,): int(g[1]["won"].sum())})), min_rounds, min_shift)
    keys = ["series_id", "game_id", "round", "team_id"]
    combo = ["agent", "ability", "zone"]
    casts = [utility.merge(p[keys], on=keys)[keys + combo].drop_duplicates() for p in (new, old)]
    c = [_count_by(u, combo) if len(u) else {} for u in casts]
    meta = {k: dict(zip(combo, k)) for k in set(c[0]) | set(c[1])}
    items += _shift_items(meta, "utility", ((len(new), c[0]), (len(old), c[1])), min_rounds, min_shift)
    if not items:
        return empty
    out = pd.DataFrame(items).reindex(columns=CHANGE_COLUMNS)
    out[["agent", "ability", "zone", "site"]] = out[["agent", "ability", "zone", "site"]].fillna("")
    out = out.assign(score=out["shift"].abs() * out[["n_recent", "n_prior"]].min(axis=1) ** 0.5)
    return out.sort_values("score", ascending=False).head(top)[CHANGE_COLUMNS].reset_index(drop=True)


# Reads whose kind was not tested directly borrow the closest tested kind.
TRUST_KIND = {"weak": "danger"}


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
                others = "/".join(s for s in lp.get("site_share", {}) if s != site) or "?"
                reads.append(Read("site", "site", dict(site=site, k=k, n=tp["n_planted"], share=pct(share),
                                                       base=pct(base), others=others),
                                  k, tp["n_planted"], share, base))

        ft, lft = tp.get("fast_exec", float("nan")), lp.get("fast_exec", float("nan"))
        tmed = f"{tp['plant_time']:.0f}" if not math.isnan(tp.get("plant_time", float("nan"))) else "?"
        if not math.isnan(ft) and ft - lft >= min_lift:
            k = round(ft * tp["n_planted"])
            reads.append(Read("tempo", "tempo_fast", dict(k=k, n=tp["n_planted"], share=pct(ft), base=pct(lft), t=tmed),
                              k, tp["n_planted"], ft, lft))
        elif not math.isnan(ft) and lft - ft >= min_lift:
            k = round((1 - ft) * tp["n_planted"])
            reads.append(Read("tempo", "tempo_slow",
                              dict(k=k, n=tp["n_planted"], share=pct(1 - ft), base=pct(1 - lft), t=tmed),
                              k, tp["n_planted"], 1 - ft, 1 - lft))

    # 2. Retake weakness (defense)
    if side == "defender":
        for site, (w, k) in tp.get("retake_win", {}).items():
            lw, lk = lp.get("retake_win", {}).get(site, (0, 0))
            if k >= min_n and lk:
                rate, base = w / k, lw / lk
                if base - rate >= min_lift:
                    reads.append(Read("retake", "retake", dict(site=site, w=w, k=k, rate=pct(rate), base=pct(base)),
                                      k - w, k, 1 - rate, 1 - base))

    # 3. Operator
    op, lop = tp.get("op_rate", 0.0), lp.get("op_rate", 0.0)
    k_op = int((m.team["n_op"] > 0).sum())
    if k_op >= 3 and op - lop >= min_lift / 2:
        holder = _top_holder(tp["op_holders"])
        zones = m.team[(m.team["n_op"] > 0) & m.team["fk_player"].eq(holder)]["fk_zone"].value_counts()
        died = tp.get("op_died_first", float("nan"))
        reads.append(Read("operator", "op_yes", dict(
            holder=holder, k=k_op, n=n, share=pct(op), base=pct(lop),
            zone=zones.index[0] if len(zones) else "", died="" if math.isnan(died) else pct(died)),
            k_op, n, op, lop))
    elif n >= 10 and lop - op >= min_lift and lop >= 0.15:
        reads.append(Read("operator", "op_no", dict(k=k_op, n=n, share=pct(op), base=pct(lop)),
                          n - k_op, n, 1 - op, 1 - lop))

    # 4. Opening duel location
    if tp.get("fk_n", 0) >= min_n:
        league_zone = m.league.loc[m.league["fk_known"], "fk_zone"].value_counts(normalize=True)
        for zone, k in list(tp["fk_zones"].items())[:3]:
            share, base = k / tp["fk_n"], float(league_zone.get(zone, 0.0))
            if share >= 0.25 and share - base >= min_lift * 0.8 and k >= 3:
                t = m.team.loc[m.team["fk_zone"] == zone, "fk_time"].median()
                reads.append(Read("contact", "contact", dict(zone=zone, k=k, n=tp["fk_n"], share=pct(share),
                                                             base=pct(base), t=f"{t:.0f}", pre=f"{max(t - 3, 0):.0f}"),
                                  k, tp["fk_n"], share, base))

    # 5. Opening-duel dependence
    if tp.get("n_without_fk", 0) >= min_n and lp.get("n_without_fk", 0):
        r, base = tp["win_without_fk"], lp["win_without_fk"]
        if base - r >= min_lift * 0.8:
            losses = tp["n_without_fk"] - round(r * tp["n_without_fk"])
            reads.append(Read("fold", "fold", dict(r=pct(r), base=pct(base), with_=pct(tp["win_with_fk"])),
                              losses, tp["n_without_fk"], 1 - r, 1 - base))

    # 6. Situation win rate (e.g. dangerous ecos)
    w, lw = tp["win"], lp.get("win", float("nan"))
    if n >= min_n and not math.isnan(lw) and abs(w - lw) >= min_lift:
        k = int(m.team["won"].sum())
        params = dict(k=k, n=n, w=pct(w), lw=pct(lw))
        if w > lw:
            reads.append(Read("danger", "danger", params, k, n, w, lw))
        else:
            reads.append(Read("weak", "weak", params, n - k, n, 1 - w, 1 - lw))

    # 7. Signature opening utility
    if utility is not None and not utility.empty:
        team_u = opening_utility(m.team, utility)
        league_u = opening_utility(m.league, utility)
        lookup = {(r.agent, r.ability, r.zone): r.share for r in league_u.itertuples()}
        for r in team_u.head(15).itertuples():
            base = lookup.get((r.agent, r.ability, r.zone), 0.0)
            if r.agent_rounds >= min_n and r.share >= 0.4 and r.share - base >= 0.2:
                reads.append(Read("utility", "utility", dict(
                    agent=r.agent.title(), ability=r.ability.replace("-", " "), ability_id=r.ability, zone=r.zone,
                    k=int(r.rounds),
                    n=int(r.agent_rounds), share=pct(r.share), base=pct(base), secs=OPENING_SECONDS),
                    int(r.rounds), int(r.agent_rounds), float(r.share), float(base)))
                if sum(1 for x in reads if x.kind == "utility") >= 3:
                    break

    reads.sort(key=lambda read: read.score, reverse=True)
    return reads
