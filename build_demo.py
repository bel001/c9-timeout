"""Build demo/bundle.json.gz: the aggregates-only file behind the hosted demo.

    uv run python build_demo.py            # after build_cache.py
    uv run python build_demo.py --teams 30

What goes in: per team, map and side, the Timeout card for every input combination (rates, counts,
reads), early tells (cue, site, counts, rates), blurred heat grids, zone-level routes and replay counts, the opening-utility table and the
situation matrix, plus the league-wide backtest summary. What never goes in: round rows, event
timestamps, raw positions, or anything else that could rebuild the GRID data. `check_bundle`
enforces that before the file is written.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import pandas as pd

from c9_timeout.analysis import Situation, match_situation
from c9_timeout.backtest import carryover_for_kinds, load_backtest
from c9_timeout.config import (
    BUY_ORDER, CALLOUTS_FILE, CLOUD9_TEAM_NAMES, MOMENTUM_ORDER, OPENING_UTILITY_SECONDS, ROUNDS_FILE, UTILITY_FILE,
)
from c9_timeout.mapdata import load_maps
from c9_timeout.silhouette import build_all_shapes
from c9_timeout.source import BUNDLE_FILE, LiveSource, card_to_json, layers_to_json, sit_key
from scripts.case_studies import build_case_studies, write_markdown

MIN_GAMES = 3
BUYS = [None] + [b for b in BUY_ORDER if b != "Pistol"]
MOMS = [None] + [m for m in MOMENTUM_ORDER if m != "Half start"]
PRESSURES = [None, "Map point", "Overtime"]
FORBIDDEN_KEYS = {"fk_x", "fk_y", "plant_x", "plant_y", "series_id", "game_id", "occurredAt", "x", "y"}


def pick_teams(src: LiveSource, n: int) -> list[str]:
    teams = src.teams()
    c9 = teams[teams["name"].isin(CLOUD9_TEAM_NAMES)]["team_id"].tolist()
    opp = teams[teams["team_id"].isin(src.cloud9_opponents())].sort_values("series", ascending=False)["team_id"]
    rest = teams.sort_values("series", ascending=False)["team_id"]
    out = []
    for t in c9 + opp.tolist() + rest.tolist():
        if t not in out:
            out.append(t)
    return out[:n]


_W: dict = {}


def _init() -> None:
    df = pd.read_parquet(ROUNDS_FILE)
    ut = pd.read_parquet(UTILITY_FILE)
    ut = ut[ut["t"] <= OPENING_UTILITY_SECONDS]
    keys = ["series_id", "game_id", "round", "team_id"]
    ut = ut.merge(df[keys + ["map", "side"]], on=keys)
    maps = load_maps(str(CALLOUTS_FILE))
    _W["df"] = df
    _W["maps"] = maps
    # One source per map and side, each with only that map/side's utility: much faster joins.
    _W["src"] = {(mp, sd): LiveSource(df, g.drop(columns=["map", "side"]), maps)
                 for (mp, sd), g in ut.groupby(["map", "side"])}
    _W["all"] = LiveSource(df, ut.iloc[0:0].drop(columns=["map", "side"]), maps)


def team_block(tid: str) -> dict:
    df, base = _W["df"], _W["all"]
    maps = base.team_maps(tid)
    since = base.window(tid, maps.index[0])["default_since"]
    out = {"window": {}, "data": {}, "maps": {}, "map_pool": base.map_pool(tid, since)}
    inputs = [(b, m, p) for b in BUYS for m in MOMS for p in PRESSURES] + [("Pistol", "Half start", None)]
    for mp, games in maps.items():
        w = base.window(tid, mp, since)
        if w["maps"] < MIN_GAMES:
            continue
        out["maps"][mp] = int(games)
        out["window"][f"{tid}|{mp}"] = w
        for side in ("attacker", "defender"):
            src = _W["src"].get((mp, side), base)
            cards, combo, layers = {}, {}, {}
            for b, m, p in inputs:
                mt = match_situation(df, Situation(tid, mp, side, b, m, p, since))
                s = mt.situation
                key = sit_key(s.buy, s.momentum, s.pressure)
                if key not in cards:
                    cards[key] = card_to_json(src.card(s))
                combo[sit_key(b, m, p)] = [key, mt.widened]
            for b in BUYS + ["Pistol"]:
                lay = src.layers(Situation(tid, mp, side, b, "Half start" if b == "Pistol" else None, None, since))
                layers[b or "-"] = layers_to_json(lay)
            tells = src.early_tells(tid, mp, since) if side == "attacker" else None
            out["data"][f"{tid}|{mp}|{side}"] = {
                "cards": cards, "combo": combo, "layers": layers,
                **({"tells": tells.to_dict("records")} if tells is not None else {}),
                "changes": src.recent_changes(tid, mp, side, since).to_dict("records"),
                "operator": src.operator_profile(tid, mp, side, since),
                "weapon_buys": src.weapon_buy_profile(tid, mp, side, since),
                "utility": src.utility_table(tid, mp, side, since).to_dict("records"),
                "matrix": {"|".join(by): src.matrix(tid, mp, side, since, by).astype(object)
                           .where(lambda x: x.notna(), None).to_dict("records")
                           for by in (("buy",), ("buy", "momentum"))},
            }
    return out


def build(n_teams: int, workers: int) -> dict:
    _init()
    src = _W["all"]
    team_ids = pick_teams(src, n_teams)
    teams = src.teams().set_index("team_id")
    c9_opp = src.cloud9_opponents()
    bundle: dict[str, Any] = {"version": 1, "teams": [], "c9_opponents": [], "team_maps": {}, "map_pool": {},
                              "window": {}, "data": {}}
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers, initializer=_init) as pool:
        for i, (tid, blk) in enumerate(zip(team_ids, pool.map(team_block, team_ids)), 1):
            if blk["maps"]:
                r = teams.loc[tid]
                bundle["teams"].append({"team_id": tid, "name": r["name"], "last_date": r["last_date"],
                                        "series": int(r["series"])})
                bundle["team_maps"][tid] = blk["maps"]
                bundle["map_pool"][tid] = blk["map_pool"]
                bundle["window"].update(blk["window"])
                bundle["data"].update(blk["data"])
                if tid in c9_opp:
                    bundle["c9_opponents"].append(tid)
            print(f"  {i}/{len(team_ids)} {teams.loc[tid, 'name']}: {len(blk['maps'])} maps, {time.time() - t0:.0f}s")
    map_names = {entry["map"] for pool in bundle["map_pool"].values() for entry in pool}
    maps = {name: info for name, info in _W["maps"].items() if name in map_names}
    utility = pd.read_parquet(UTILITY_FILE, columns=["series_id", "game_id", "x", "y"])
    bundle["shapes"] = build_all_shapes(_W["df"], utility, maps)
    bundle["callout_labels"] = {
        name: [[c.name, c.super_region, *info.to_minimap(c.x, c.y)] for c in info.callouts]
        for name, info in maps.items()
    }
    bundle["backtest"] = load_backtest()
    bundle["scenarios"] = pick_scenarios(bundle)
    bundle["case_studies"] = build_case_studies(_W["df"], pd.concat([s.ut for s in _W["src"].values()]), bundle)
    return bundle


MIN_TELLS, STRONG_CUE = 2, 8


def pick_scenarios(bundle: dict) -> list[dict]:
    """Three one-click demo cases with several reads, at least one of a kind that holds up next match.

    Attack and self-scout cases also need at least MIN_TELLS early tells (preferably with n_cue >= STRONG_CUE)."""
    carry = (bundle.get("backtest") or {}).get("carryover") or {}
    holds = carryover_for_kinds(carry, min_carry=0.4)
    names = {t["team_id"]: t["name"] for t in bundle["teams"]}
    c9 = {t["team_id"] for t in bundle["teams"] if t["name"] in CLOUD9_TEAM_NAMES}
    cands = []
    for key, tm in bundle["data"].items():
        tid, mp, side = key.split("|")
        for combo, ck in tm["combo"].items():
            b, m, p = combo.split("|")
            if p != "-" or m != "-" or b in ("-", "Pistol"):
                continue
            c = tm["cards"][ck[0]]
            kinds = {r["kind"] for r in c["reads"]}
            if ck[1] or c["tp"].get("n", 0) < 20 or len(c["reads"]) < 3 or not kinds & holds:
                continue
            if sum(ch.isalnum() for ch in names[tid]) < 3:
                continue  # names like ":3" make a Start here button look like a bug
            played = bundle["window"][f"{tid}|{mp}"]["maps"]
            if played < 4:
                continue
            tells = tm.get("tells") or []
            if side == "attacker" and len(tells) < MIN_TELLS:
                continue  # the attack cases must always show Early tells
            strong = sum(1 for x in tells if x["n_cue"] >= STRONG_CUE)
            score = len(c["reads"]) + len(kinds) + (2 if "operator" in kinds else 0) + min(played, 10) / 2
            cands.append((score, tid, mp, side, b, strong))
    cands.sort(key=lambda x: x[0], reverse=True)
    # Prefer cases whose tells are well sampled, and Cloud9 on Lotus attacking for the self-scout case.
    cands.sort(key=lambda x: (x[2] == "Lotus" and x[3] == "attacker" and x[1] in c9, min(x[5], 3)), reverse=True)
    cands = [x[:5] for x in cands]
    out, used = [], set()
    wanted = [("scout", "attacker"), ("scout", "defender"), ("self", None)]
    for mode, side in wanted:
        for score, tid, mp, sd, b in cands:
            is_c9 = tid in c9
            if (mode == "self") != is_c9 or (side and sd != side) or tid in used or (mode == "self" and sd != "attacker"):
                continue
            out.append({"mode": mode, "team_id": tid, "team": names[tid], "map": mp, "side": sd, "buy": b})
            used.add(tid)
            break
    return out


def check_bundle(obj: object, path: str = "bundle") -> None:
    """Fail loudly if anything event-level slipped in."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_KEYS:
                raise ValueError(f"forbidden key {k!r} at {path}")
            check_bundle(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:50]):
            check_bundle(v, f"{path}[{i}]")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--teams", type=int, default=30)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()
    bundle = build(args.teams, args.workers)
    check_bundle(bundle)
    write_markdown(bundle["case_studies"])
    BUNDLE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(BUNDLE_FILE, "wt", encoding="utf-8") as f:
        json.dump(bundle, f, separators=(",", ":"))
    size_mb = float(BUNDLE_FILE.stat().st_size / 1e6)
    print(f"Wrote {BUNDLE_FILE} ({size_mb:.1f} MB): {len(bundle['teams'])} teams, "
          f"{len(bundle['data'])} team-map-sides, scenarios: {bundle['scenarios']}")


if __name__ == "__main__":
    main()
