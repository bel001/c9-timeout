"""Synthetic GRID-feed parsing tests; fixtures are generated under pytest's temporary directory."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

try:
    from compression import zstd
except ImportError:
    import zstandard as zstd

from c9_timeout.mapdata import Callout, MapInfo
from c9_timeout.parse import parse_series


INFO = MapInfo("test", (
    Callout("A Site", "Site", "A", 1000, 0),
    Callout("B Site", "Site", "B", -1000, 0),
    Callout("Mid Top", "Top", "Mid", 0, 500),
), 0, 0, 0, 0)

PLAYERS = {
    "alice": {"name": "Alice", "team": "A", "weapon": "operator", "position": (900, 0)},
    "bob": {"name": "Bob", "team": "A", "weapon": "vandal", "position": (0, 450)},
    "carol": {"name": "Carol", "team": "B", "weapon": "phantom", "position": (-900, 0)},
    "dave": {"name": "Dave", "team": "B", "weapon": "judge", "position": (0, 400)},
}


def _player_state(player_id: str) -> dict:
    player = PLAYERS[player_id]
    x, y = player["position"]
    return {"id": player_id, "state": {
        "name": player["name"], "teamId": player["team"],
        "game": {"position": {"x": x, "y": y}},
    }}


def _round_events(game_id: str, round_no: int, scores: dict[str, int], loads: dict[str, int],
                  kill: tuple[str, str] | None = None, undo_first: bool = False,
                  plant_team: str | None = None, winner: str = "A") -> list[dict]:
    game = {"id": game_id, "map": {"name": "test"}, "teams": [
        {"id": "A", "name": "Alpha", "side": "attacker", "score": scores["A"]},
        {"id": "B", "name": "Bravo", "side": "defender", "score": scores["B"]},
    ]}
    events = [{"type": "game-started-round", "actor": {"state": game},
               "target": {"state": {"sequenceNumber": round_no}}}]

    teams = []
    for team_id, player_ids in (("A", ("alice", "bob")), ("B", ("carol", "dave"))):
        players = []
        for player_id in player_ids:
            p = PLAYERS[player_id]
            players.append({
                "id": player_id, "name": p["name"], "character": {"name": "Jett"},
                "loadoutValue": loads[team_id] // 2, "money": 1000,
                "inventory": {"items": [{"id": p["weapon"]}]},
            })
        teams.append({"id": team_id, "side": "attacker" if team_id == "A" else "defender",
                      "players": players})
    events.append({"type": "round-ended-freezetime", "seriesState": {"games": [
        {"id": game_id, "teams": teams},
    ]}})

    if kill:
        first_killer, first_victim = kill
        events.append({"type": "player-killed-player", "actor": {
            **_player_state(first_killer), "stateDelta": {"round": {"weaponKills": {"vandal": 1}}},
        }, "target": _player_state(first_victim)})
        if undo_first:
            events.append({"type": "player-!killed-player", "actor": {"id": first_killer},
                           "target": {"id": first_victim}})
            events.append({"type": "player-killed-player", "actor": {
                **_player_state("bob"), "stateDelta": {"round": {"weaponKills": {"vandal": 1}}},
            }, "target": _player_state("dave")})

    if plant_team:
        player_id = "alice" if plant_team == "A" else "carol"
        events.append({"type": "player-completed-plantBomb", "actor": _player_state(player_id)})
    events.append({"type": "team-won-round", "actor": {"id": winner,
                   "stateDelta": {"round": {"winType": "elimination"}}}})
    return events


def _write_feed(path, rounds: list[dict]) -> None:
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with zstd.open(path, "wb") as stream:
        for index, event in enumerate(rounds):
            envelope = {"occurredAt": (timestamp + timedelta(seconds=index * 5)).isoformat().replace("+00:00", "Z"),
                        "events": [event]}
            stream.write(json.dumps(envelope).encode("utf-8") + b"\n")


def test_parse_series_handles_reversals_buy_holder_plant_and_rolled_back_game(tmp_path):
    events = []
    scores = {"A": 0, "B": 0}
    for round_no, loads, kill, undo, plant, winner in (
        (1, {"A": 0, "B": 0}, ("alice", "carol"), False, "A", "A"),
        (2, {"A": 30000, "B": 10000}, ("alice", "carol"), True, None, "A"),
        (3, {"A": 4000, "B": 25000}, None, False, "B", "B"),
    ):
        events.extend(_round_events("kept", round_no, scores, loads, kill, undo, plant, winner))
        scores[winner] += 1

    events.extend(_round_events("rolled-back", 1, {"A": 0, "B": 0}, {"A": 0, "B": 0},
                                ("alice", "carol"), plant_team="A"))
    events.append({"type": "series-!started-game", "target": {"id": "rolled-back"}})
    feed = tmp_path / "tiny.jsonl.zst"
    _write_feed(feed, events)

    result = parse_series("series", feed, None, {"test": INFO}, meta={"date": "2026-01-01"})
    rows = result.rounds
    alpha = {row["round"]: row for row in rows if row["team_id"] == "A"}

    assert len(rows) == 6
    assert set(row["game_id"] for row in rows) == {"kept"}
    assert [alpha[round_no]["buy"] for round_no in (1, 2, 3)] == ["Pistol", "Full buy", "Eco"]
    assert alpha[1]["op_holder"] == "Alice"
    assert alpha[1]["primary_weapons"] == "operator,vandal"
    assert alpha[1]["plant_site"] == "A"
    assert alpha[2]["fk_player"] == "Bob"
    assert alpha[2]["fk_known"]