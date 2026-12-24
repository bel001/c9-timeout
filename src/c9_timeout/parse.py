"""Stream one GRID VALORANT series and turn it into round-level rows.

Output: one row per team per round ("team-round"), holding what a coach needs to describe
the round situation (side, score, economy, streak) and what the team did in it (buy,
Operator, first duel, plant site, result). Opening utility casts come from the ability
supplement and are returned as a second table.

The feed is large (up to ~1 GB uncompressed per series), so lines are filtered by a cheap
substring check before JSON parsing, and only the events listed in WANTED are read.
"""

from __future__ import annotations

import io
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

import orjson

try:
    from compression import zstd  # Python 3.14+
except ImportError:  # older Python: same API from the zstandard package
    import zstandard as zstd

from .config import BUY_ECO_MAX, BUY_FORCE_MAX, BUY_SEMI_MAX
from .mapdata import MapInfo, site_of, zone_name

WANTED = (
    b"game-started-round",
    b"round-ended-freezetime",
    b"player-killed-player",
    b"player-completed-plantBomb",
    b"team-won-round",
    b"freezetime-started-timeout",
    b"-!",  # reversal events, e.g. series-!started-game
)

SNIPERS = {"operator"}
PRIMARY_WEAPONS = {
    "vandal", "phantom", "operator", "outlaw", "marshal", "guardian", "bulldog", "spectre",
    "stinger", "judge", "bucky", "ares", "odin",
}


def ts(value: str) -> float:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def buy_class(round_no: int, loadout: float) -> str:
    if round_no in (1, 13):
        return "Pistol"
    if loadout < BUY_ECO_MAX:
        return "Eco"
    if loadout < BUY_SEMI_MAX:
        return "Semi-eco"
    if loadout < BUY_FORCE_MAX:
        return "Force"
    return "Full buy"


def read_jsonl_zst(path: Path, wanted: tuple[bytes, ...] | None = None) -> Iterator[dict]:
    # BufferedReader: the zstandard package's raw reader can't iterate lines (the 3.14 stdlib one can).
    with zstd.open(path, "rb") as raw, io.BufferedReader(raw) as fh:
        for line in fh:
            if wanted is not None and not any(w in line for w in wanted):
                continue
            yield orjson.loads(line)


@dataclass
class RoundState:
    game_id: str
    round_no: int
    sides: dict[str, str] = field(default_factory=dict)        # team_id -> attacker/defender
    score_before: dict[str, int] = field(default_factory=dict)
    freeze_end: float | None = None
    start: float | None = None
    teams: dict[str, dict] = field(default_factory=dict)       # team_id -> economy and players
    first_kill: dict | None = None
    plant: dict | None = None
    winner: str | None = None
    win_type: str = ""
    timeout_before: bool = False
    end: float | None = None


def _game_from_state(state: dict, game_id: str | None) -> dict | None:
    games = (state or {}).get("games") or []
    if not games:
        return None
    if game_id:
        for g in games:
            if g.get("id") == game_id:
                return g
    return games[-1]


def _delta_game_id(e: dict) -> str | None:
    games = (e.get("seriesStateDelta") or {}).get("games") or []
    return games[0].get("id") if games else None


def _delta_round_no(e: dict) -> int | None:
    games = (e.get("seriesStateDelta") or {}).get("games") or []
    if not games:
        return None
    for seg in games[0].get("segments") or []:
        if seg.get("type") == "round" and seg.get("sequenceNumber"):
            return int(seg["sequenceNumber"])
    return None


@dataclass
class SeriesResult:
    rounds: list[dict]
    utility: list[dict]
    stats: Counter


def parse_series(
    series_id: str,
    feed_path: Path,
    supplement_path: Path | None,
    maps: dict[str, MapInfo],
    meta: dict[str, Any] | None = None,
) -> SeriesResult:
    meta = meta or {}
    stats: Counter = Counter()
    rounds: dict[tuple[str, int], RoundState] = {}
    game_map: dict[str, str] = {}
    team_names: dict[str, str] = {}
    player_team: dict[tuple[str, str], str] = {}     # (game_id, player_id) -> team_id
    player_info: dict[tuple[str, str], dict] = {}    # (game_id, player_id) -> name/agent
    rolled_back: set[str] = set()
    cur_game: str | None = None
    cur_round: int | None = None
    pending_timeout = False

    for env in read_jsonl_zst(feed_path, WANTED):
        at = ts(env["occurredAt"])
        for e in env["events"]:
            t = e["type"]
            if t not in {
                "game-started-round", "round-ended-freezetime", "player-killed-player",
                "player-completed-plantBomb", "team-won-round", "freezetime-started-timeout",
            } and "-!" not in t:
                continue

            if "-!" in t:
                stats[t] += 1
                if t == "series-!started-game":
                    rolled_back.add(e["target"]["id"])
                else:
                    gid = _delta_game_id(e) or cur_game
                    rno = _delta_round_no(e) or cur_round
                    r = rounds.get((gid, rno))
                    if r is None:
                        continue
                    if t == "team-!won-round":
                        r.winner, r.win_type = None, ""
                    elif t == "player-!killed-player" and r.first_kill and (
                        r.first_kill["killer_id"] == e["actor"]["id"]
                        and r.first_kill["victim_id"] == e["target"]["id"]
                    ):
                        r.first_kill = None  # the next kill becomes the opening duel
                        stats["first_kill_undone"] += 1
                    elif t == "player-!completed-plantBomb":
                        r.plant = None
                continue

            if t == "game-started-round":
                g = e["actor"]["state"]
                cur_game = g["id"]
                cur_round = int(e["target"]["state"]["sequenceNumber"])
                game_map[cur_game] = (g.get("map") or {}).get("name", "").lower()
                r = RoundState(cur_game, cur_round, start=at)
                for team in g.get("teams") or []:
                    team_names[team["id"]] = team.get("name", "")
                    r.sides[team["id"]] = team.get("side", "")
                    r.score_before[team["id"]] = int(team.get("score") or 0)
                r.timeout_before = pending_timeout
                pending_timeout = False
                rounds[(cur_game, cur_round)] = r
                continue

            r = rounds.get((cur_game, cur_round)) if cur_game is not None else None
            if r is None:
                continue

            if t == "freezetime-started-timeout":
                # A tactical timeout during this round's buy phase: it shapes this round.
                r.timeout_before = True
                stats["timeouts"] += 1

            elif t == "round-ended-freezetime":
                r.freeze_end = at
                g = _game_from_state(e.get("seriesState") or {}, cur_game)
                if not g:
                    continue
                for team in g.get("teams") or []:
                    players = []
                    for p in team.get("players") or []:
                        items = {i.get("id") for i in (p.get("inventory") or {}).get("items") or []}
                        agent = (p.get("character") or {}).get("name", "")
                        players.append({
                            "id": p["id"], "name": p.get("name", ""), "agent": agent,
                            "loadout": p.get("loadoutValue") or 0, "money": p.get("money") or 0,
                            "op": bool(items & SNIPERS),
                            "primary": next(iter(sorted(items & PRIMARY_WEAPONS)), ""),
                        })
                        player_team[(cur_game, p["id"])] = team["id"]
                        player_info[(cur_game, p["id"])] = {"name": p.get("name", ""), "agent": agent}
                    r.teams[team["id"]] = {
                        "loadout": sum(p["loadout"] for p in players),
                        "bank": sum(p["money"] for p in players),
                        "players": players,
                    }
                    if team.get("side"):
                        r.sides[team["id"]] = team["side"]

            elif t == "player-killed-player":
                if r.first_kill is not None or r.freeze_end is None:
                    continue
                a, v = e["actor"]["state"], e["target"]["state"]
                apos = (a.get("game") or {}).get("position") or {}
                vpos = (v.get("game") or {}).get("position") or {}
                weapons = (((e["actor"].get("stateDelta") or {}).get("round") or {}).get("weaponKills") or {})
                r.first_kill = {
                    "killer_team": a.get("teamId"), "victim_team": v.get("teamId"),
                    "killer": a.get("name", ""), "victim": v.get("name", ""),
                    "killer_id": e["actor"]["id"], "victim_id": e["target"]["id"],
                    "kx": apos.get("x"), "ky": apos.get("y"), "vx": vpos.get("x"), "vy": vpos.get("y"),
                    "weapon": next(iter(weapons), ""), "t": at - r.freeze_end,
                }

            elif t == "player-completed-plantBomb":
                pos = (e["actor"]["state"].get("game") or {}).get("position") or {}
                r.plant = {
                    "team": e["actor"]["state"].get("teamId"), "x": pos.get("x"), "y": pos.get("y"),
                    "t": at - r.freeze_end if r.freeze_end else None,
                }

            elif t == "team-won-round":
                r.winner = e["actor"]["id"]
                r.win_type = ((e["actor"].get("stateDelta") or {}).get("round") or {}).get("winType", "")
                r.end = at

    # Drop rolled-back games and rounds without a known result or buy phase.
    kept = [r for r in rounds.values() if r.game_id not in rolled_back and r.winner and r.teams]
    stats["rounds_total"] += len(rounds)
    stats["rounds_kept"] += len(kept)
    rows = _team_round_rows(series_id, kept, game_map, team_names, maps, meta)
    utility = []
    if supplement_path is not None and supplement_path.exists():
        utility = _utility_rows(series_id, supplement_path, kept, game_map, player_team, player_info, maps, stats)
    return SeriesResult(rows, utility, stats)


def _team_round_rows(series_id, kept, game_map, team_names, maps, meta) -> list[dict]:
    rows = []
    by_game: dict[str, list[RoundState]] = {}
    for r in kept:
        by_game.setdefault(r.game_id, []).append(r)
    for gid, game_rounds in by_game.items():
        game_rounds.sort(key=lambda round_state: round_state.round_no)
        mname = game_map.get(gid, "")
        info = maps.get(mname)
        history: dict[str, list[bool]] = {}
        for r in game_rounds:
            team_ids = [tid for tid in r.teams if tid in r.sides]
            if len(team_ids) != 2:
                continue
            for tid in team_ids:
                opp = team_ids[1] if tid == team_ids[0] else team_ids[0]
                me, them = r.teams[tid], r.teams[opp]
                past = history.get(tid, [])
                streak_w = _streak(past, True)
                streak_l = _streak(past, False)
                if r.round_no in (1, 13):
                    momentum = "Half start"
                elif streak_w >= 2:
                    momentum = "After 2+ wins"
                elif streak_w == 1:
                    momentum = "After win"
                elif streak_l >= 2:
                    momentum = "After 2+ losses"
                else:
                    momentum = "After loss"
                s_me, s_opp = r.score_before.get(tid, 0), r.score_before.get(opp, 0)
                if r.round_no > 24:
                    pressure = "Overtime"
                elif s_me == 12 or s_opp == 12:
                    pressure = "Map point"
                else:
                    pressure = "Normal"
                op_players = [p for p in me["players"] if p["op"]]
                fk = r.first_kill or {}
                got_fk = fk.get("killer_team") == tid if fk else None
                # Where this team's first duel happened: its own player's position.
                if fk:
                    my_x, my_y = (fk["kx"], fk["ky"]) if got_fk else (fk["vx"], fk["vy"])
                    my_player = fk["killer"] if got_fk else fk["victim"]
                else:
                    my_x = my_y = None
                    my_player = ""
                plant = r.plant or {}
                plant_site = site_of(info, plant.get("x"), plant.get("y")) if plant else ""
                rows.append({
                    "series_id": series_id,
                    "event": meta.get("event", ""),
                    "date": meta.get("date", ""),
                    "game_id": gid,
                    "map": mname,
                    "round": r.round_no,
                    "team_id": tid,
                    "team": team_names.get(tid, ""),
                    "opp_id": opp,
                    "opp": team_names.get(opp, ""),
                    "side": r.sides[tid],
                    "score": s_me,
                    "opp_score": s_opp,
                    "loadout": me["loadout"],
                    "opp_loadout": them["loadout"],
                    "bank": me["bank"],
                    "buy": buy_class(r.round_no, me["loadout"]),
                    "opp_buy": buy_class(r.round_no, them["loadout"]),
                    "momentum": momentum,
                    "pressure": pressure,
                    "timeout_before": r.timeout_before,
                    "comp": ",".join(sorted(p["agent"] for p in me["players"])),
                    "n_op": len(op_players),
                    "op_holder": ",".join(p["name"] for p in op_players),
                    "primary_weapons": ",".join(sorted(p["primary"] for p in me["players"] if p["primary"])),
                    "fk_known": bool(fk),
                    "fk_won": bool(got_fk) if fk else False,
                    "fk_player": my_player,
                    "fk_x": my_x,
                    "fk_y": my_y,
                    "fk_zone": zone_name(info, my_x, my_y),
                    "fk_time": fk.get("t"),
                    "fk_weapon": fk.get("weapon", ""),
                    "fk_by_op": bool(fk) and fk.get("weapon") == "operator" and got_fk,
                    "op_died_first": bool(fk) and not got_fk and any(
                        p["name"] == fk.get("victim") for p in op_players),
                    "planted": bool(plant) and plant.get("team") == tid,
                    "enemy_planted": bool(plant) and plant.get("team") == opp,
                    "plant_site": plant_site,
                    "plant_time": plant.get("t"),
                    "plant_x": plant.get("x"),
                    "plant_y": plant.get("y"),
                    "won": r.winner == tid,
                    "win_type": r.win_type,
                })
                history.setdefault(tid, []).append(r.winner == tid)
    return rows


def _streak(past: list[bool], value: bool) -> int:
    n = 0
    for x in reversed(past):
        if x != value:
            break
        n += 1
    return n


def _utility_rows(series_id, path, kept, game_map, player_team, player_info, maps, stats) -> list[dict]:
    windows: dict[str, list[tuple[float, float, int]]] = {}
    for r in kept:
        if r.freeze_end is None:
            continue
        windows.setdefault(r.game_id, []).append((r.freeze_end, r.end or r.freeze_end + 140, r.round_no))
    for w in windows.values():
        w.sort()
    out = []
    for c in read_jsonl_zst(path):
        if not c.get("in_grid"):
            continue
        gid = c.get("game_id")
        if gid not in windows:
            continue
        at = ts(c["occurred_at"])
        rnd = next((rn for start, end, rn in windows[gid] if start <= at <= end), None)
        if rnd is None:
            continue
        pos = _cast_position(c)
        if pos is None:
            stats["casts_without_position"] += 1
            continue
        start = next(s for s, _, rn in windows[gid] if rn == rnd)
        pid = c.get("player_id")
        info = maps.get(game_map.get(gid, ""))
        pinfo = player_info.get((gid, pid), {})
        out.append({
            "series_id": series_id,
            "game_id": gid,
            "round": rnd,
            "team_id": player_team.get((gid, pid), ""),
            "player": pinfo.get("name", ""),
            "agent": pinfo.get("agent", ""),
            "ability": c.get("ability") or "",
            "slot": c.get("slot") or "",
            "t": at - start,
            "x": pos[0],
            "y": pos[1],
            "zone": zone_name(info, pos[0], pos[1]),
        })
    return out


def _cast_position(c: dict) -> tuple[float, float] | None:
    q = c.get("quality")
    if q in ("ok", "missing_after", "missing_before") and c.get("interpolated"):
        p = c["interpolated"]["position"]
        return p["x"], p["y"]
    frames = [f for f in (c.get("frame_before"), c.get("frame_after")) if f]
    if not frames:
        return None
    best = min(frames, key=lambda f: abs(f.get("offset_ms") or 0))
    if abs(best.get("offset_ms") or 0) > 1200:
        return None
    return best["position"]["x"], best["position"]["y"]
