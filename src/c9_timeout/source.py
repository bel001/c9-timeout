"""Where the app gets its numbers from.

LiveSource computes everything from the local cache (round table + opening utility) built from
the GRID data. DemoSource reads the same answers, precomputed, from demo/bundle.json.gz: an
aggregates-only file (rates, counts, blurred heat grids, zone-level routes) that can be deployed
for the judges without shipping any event-level data.

Both return plain dicts and DataFrames, so the app doesn't care which one it talks to.
"""

from __future__ import annotations

import gzip
import json
import math
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from .analysis import (
    Read, Situation, build_reads, match_situation, opening_utility, profile, routes, situation_matrix,
)
from .config import CLOUD9_TEAM_NAMES, OPENING_UTILITY_SECONDS, PROJECT_DIR
from .geo import heat_grid, pack, unpack
from .mapdata import MapInfo

BUNDLE_FILE = PROJECT_DIR / "demo" / "bundle.json.gz"
REPLAY_STEP, REPLAY_END = 5, 40
TILE_KEYS = ("n", "win", "op_rate", "op_holders", "fk_won", "fk_time", "site_share", "plant_rate", "plant_time",
             "retake_win")
LEAGUE_KEYS = ("n", "win", "op_rate", "fk_won")


def _clean(v):
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, dict):
        return {str(k): _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if hasattr(v, "item"):
        return v.item()
    return v


def _nan(v):
    return float("nan") if v is None else v


def sit_key(buy, momentum, pressure) -> str:
    return f"{buy or '-'}|{momentum or '-'}|{pressure or '-'}"


def default_since(dates: pd.Series) -> str:
    last = pd.to_datetime(dates.max())
    first = pd.to_datetime(dates.min())
    return max(first, last - pd.Timedelta(days=180)).date().isoformat()


# ---------------------------------------------------------------- live


class LiveSource:
    demo = False

    def __init__(self, rounds: pd.DataFrame, utility: pd.DataFrame, maps: dict[str, MapInfo]):
        self.df = rounds
        self.ut = utility[utility["t"] <= OPENING_UTILITY_SECONDS].reset_index(drop=True)
        self.maps = maps

    # who and where
    def teams(self) -> pd.DataFrame:
        return (self.df.sort_values("date").groupby("team_id")
                .agg(name=("team", "last"), last_date=("date", "max"), series=("series_id", "nunique"))
                .reset_index())

    def cloud9_opponents(self) -> set[str]:
        c9 = set(self.teams().query("name in @CLOUD9_TEAM_NAMES")["team_id"])
        return set(self.df.loc[self.df["team_id"].isin(c9), "opp_id"])

    def team_maps(self, team_id: str) -> pd.Series:
        t = self.df[self.df["team_id"] == team_id]
        return t.groupby("map")["game_id"].nunique().sort_values(ascending=False)

    def window(self, team_id: str, mp: str, since: str | None = None) -> dict:
        t = self.df[self.df["team_id"] == team_id]
        since = since or default_since(t["date"])
        w = t[(t["map"] == mp) & (t["date"] >= since)]
        games = w.sort_values("round").groupby("game_id").tail(1)
        return {"since": since, "first": t["date"].min(), "last": t["date"].max(), "default_since": default_since(t["date"]),
                "maps": len(games), "wins": int(games["won"].sum()), "rounds": len(w)}

    # the card
    def card(self, s: Situation) -> dict:
        m = match_situation(self.df, s)
        tp, lp = profile(m.team, s.side), profile(m.league, s.side)
        reads = build_reads(m, self.ut) if tp.get("n") else []
        return {"tp": tp, "lp": lp, "reads": reads, "widened": m.widened, "situation": m.situation, "_match": m}

    # map layers for a situation
    def layers(self, s: Situation, card: dict | None = None) -> dict:
        m = (card or {}).get("_match") or match_situation(self.df, s)
        rows = m.team
        info = self.maps.get(s.map)
        keys = rows[["series_id", "game_id", "round", "team_id"]]
        casts = self.ut.merge(keys, on=["series_id", "game_id", "round", "team_id"])
        fk = rows[rows["fk_known"] & rows["fk_x"].notna()]
        col = "planted" if s.side == "attacker" else "enemy_planted"
        pl = rows[rows[col] & rows["plant_x"].notna()]
        zones = fk["fk_zone"].value_counts()
        league_z = m.league.loc[m.league["fk_known"], "fk_zone"].value_counts(normalize=True)
        return {
            "heat": {"duel": heat_grid(info, fk["fk_x"], fk["fk_y"]),
                     "util": heat_grid(info, casts["x"], casts["y"]),
                     "plant": heat_grid(info, pl["plant_x"], pl["plant_y"])},
            "routes": routes(rows, self.ut),
            "zones": [(z, int(k), k / zones.sum(), float(league_z.get(z, 0))) for z, k in zones.head(6).items()],
            "points": rows,
            "replay": _replay(rows, casts),
        }

    def utility_table(self, team_id: str, mp: str, side: str, since: str) -> pd.DataFrame:
        um = match_situation(self.df, Situation(team_id, mp, side, since=since))
        return _utility_table(um.team, um.league, self.ut)

    def matrix(self, team_id: str, mp: str, side: str, since: str, by: tuple[str, ...]) -> pd.DataFrame:
        return situation_matrix(self.df, team_id, mp, side, since, by=by)


def _replay(rows: pd.DataFrame, casts: pd.DataFrame) -> list[dict]:
    """Zone-level counts per 5 s window: utility casts, opening duels won, opening duels lost."""
    fk = rows[rows["fk_known"] & rows["fk_zone"].astype(bool)]
    out = []
    for t0 in range(0, REPLAY_END, REPLAY_STEP):
        c = casts[(casts["t"] >= t0) & (casts["t"] < t0 + REPLAY_STEP)]
        d = fk[(fk["fk_time"] >= t0) & (fk["fk_time"] < t0 + REPLAY_STEP)]
        out.append({
            "t0": t0,
            "casts": c["zone"].value_counts().head(25).to_dict(),
            "won": d.loc[d["fk_won"], "fk_zone"].value_counts().to_dict(),
            "lost": d.loc[~d["fk_won"], "fk_zone"].value_counts().to_dict(),
        })
    return out


def _utility_table(team: pd.DataFrame, league: pd.DataFrame, ut: pd.DataFrame, top: int = 40) -> pd.DataFrame:
    tu = opening_utility(team, ut)
    if tu.empty:
        return tu
    lu = opening_utility(league, ut)
    lk = {(r.agent, r.ability, r.zone): r.share for r in lu.itertuples()}
    tu["league"] = [lk.get((r.agent, r.ability, r.zone), 0.0) for r in tu.itertuples()]
    tu["lift"] = tu["share"] - tu["league"]
    return tu[tu["agent_rounds"] >= 5].sort_values("lift", ascending=False).head(top).reset_index(drop=True)


# ---------------------------------------------------------------- demo bundle


def card_to_json(card: dict) -> dict:
    s = card["situation"]
    return _clean({
        "tp": {k: card["tp"].get(k) for k in TILE_KEYS if k in card["tp"]} | (
            {"op_holders": dict(list(card["tp"].get("op_holders", {}).items())[:3])} if card["tp"].get("n") else {}),
        "lp": {k: card["lp"].get(k) for k in LEAGUE_KEYS if k in card["lp"]},
        "reads": [asdict(r) for r in card["reads"]],
        "sit": [s.buy, s.momentum, s.pressure],
    })


def layers_to_json(layers: dict) -> dict:
    rt = layers["routes"]
    return _clean({
        "heat": {k: pack(v) for k, v in layers["heat"].items()},
        "routes": rt[["from", "to", "rounds", "share", "t"]].to_dict("records") if len(rt) else [],
        "zones": layers["zones"],
        "replay": layers["replay"],
    })


class DemoSource:
    demo = True

    def __init__(self, path: Path = BUNDLE_FILE):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            self.b = json.load(f)
        self.backtest = self.b.get("backtest")
        self.scenarios = self.b.get("scenarios", [])

    def teams(self) -> pd.DataFrame:
        return pd.DataFrame(self.b["teams"])

    def cloud9_opponents(self) -> set[str]:
        return set(self.b["c9_opponents"])

    def team_maps(self, team_id: str) -> pd.Series:
        return pd.Series(self.b["team_maps"][team_id]).sort_values(ascending=False)

    def window(self, team_id: str, mp: str, since: str | None = None) -> dict:
        return dict(self.b["window"][f"{team_id}|{mp}"])

    def _tm(self, s: Situation) -> dict:
        return self.b["data"][f"{s.team_id}|{s.map}|{s.side}"]

    def card(self, s: Situation) -> dict:
        tm = self._tm(s)
        entry = tm["combo"].get(sit_key(s.buy, s.momentum, s.pressure))
        c = tm["cards"][entry[0]] if entry else {"tp": {"n": 0}, "lp": {}, "reads": [], "sit": [None] * 3}
        widened = entry[1] if entry else []
        tp = {k: _nan(v) if not isinstance(v, dict) else v for k, v in c["tp"].items()}
        tp["retake_win"] = {k: tuple(v) for k, v in (tp.get("retake_win") or {}).items()}
        lp = {k: _nan(v) for k, v in c["lp"].items()}
        buy, mom, pres = c["sit"]
        return {"tp": tp, "lp": lp, "reads": [Read(**r) for r in c["reads"]], "widened": widened,
                "situation": Situation(s.team_id, s.map, s.side, buy, mom, pres, s.since)}

    def layers(self, s: Situation, card: dict | None = None) -> dict:
        tm = self._tm(s)
        lay = tm["layers"].get(s.buy or "-") or tm["layers"]["-"]
        return {
            "heat": {k: unpack(v) for k, v in lay["heat"].items()},
            "routes": pd.DataFrame(lay["routes"], columns=["from", "to", "rounds", "share", "t"]),
            "zones": [tuple(z) for z in lay["zones"]],
            "points": None,
            "replay": lay["replay"],
        }

    def utility_table(self, team_id: str, mp: str, side: str, since: str) -> pd.DataFrame:
        return pd.DataFrame(self.b["data"][f"{team_id}|{mp}|{side}"]["utility"])

    def matrix(self, team_id: str, mp: str, side: str, since: str, by: tuple[str, ...]) -> pd.DataFrame:
        return pd.DataFrame(self.b["data"][f"{team_id}|{mp}|{side}"]["matrix"]["|".join(by)])
