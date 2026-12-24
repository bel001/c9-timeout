"""Unit tests on synthetic data: they never need the licensed GRID files."""

import gzip
import json
import math

import pandas as pd

from c9_timeout.analysis import (
    Situation, build_reads, match_situation, operator_profile, profile, situation_matrix, wilson_low,
)
from c9_timeout.backtest import carryover_table, trust_key
from c9_timeout.mapdata import Callout, MapInfo, _label, site_of, zone_name
from c9_timeout.parse import _streak, buy_class
from c9_timeout.source import DemoSource, LiveSource

INFO = MapInfo("test", (
    Callout("A Site", "Site", "A", 1000, 0),
    Callout("B Site", "Site", "B", -1000, 0),
    Callout("Mid Top", "Top", "Mid", 0, 500),
), 0, 0, 0, 0)


def test_buy_class_thresholds():
    assert buy_class(1, 30000) == "Pistol"
    assert buy_class(13, 0) == "Pistol"
    assert buy_class(2, 4999) == "Eco"
    assert buy_class(2, 9999) == "Semi-eco"
    assert buy_class(2, 19999) == "Force"
    assert buy_class(2, 20000) == "Full buy"


def test_streak():
    assert _streak([True, False, False], False) == 2
    assert _streak([True, False, True], True) == 1
    assert _streak([], True) == 0


def test_zones_and_sites():
    assert zone_name(INFO, 900, 10) == "A Site"
    assert zone_name(INFO, 0, 450) == "Mid Top"
    assert site_of(INFO, 50, 450) == "A"  # nearest *site* callout, Mid is ignored
    assert site_of(None, 1, 1) == ""
    assert _label("Spawn", "Attacker Side") == "Attacker Spawn"


def _rows(team_id, n, site, op, won, side="attacker", buy="Full buy"):
    return [{
        "series_id": f"s{team_id}{i // 12}", "game_id": f"g{team_id}{i // 12}", "round": i % 12 + 2,
        "team_id": team_id, "team": team_id, "map": "test", "side": side, "buy": buy, "momentum": "After win",
        "pressure": "Normal", "date": "2026-06-01", "comp": "viper,sova,jett,omen,kayo",
        "n_op": 1 if op(i) else 0, "op_holder": "sniper" if op(i) else "", "op_died_first": False,
        "fk_known": True, "fk_won": i % 2 == 0, "fk_player": "sniper", "fk_zone": "Mid Top", "fk_time": 20.0,
        "fk_x": 0, "fk_y": 500, "fk_weapon": "vandal",
        "planted": True, "enemy_planted": False, "plant_site": site(i), "plant_time": 50.0,
        "plant_x": 1000, "plant_y": 0, "won": won(i),
    } for i in range(n)]


def _df():
    team = _rows("T", 24, site=lambda i: "A" if i % 6 else "B", op=lambda i: i % 2 == 0, won=lambda i: i % 3 != 0)
    league = []
    for k in range(6):
        league += _rows(f"L{k}", 24, site=lambda i: "A" if i % 2 else "B", op=lambda i: i % 10 == 0,
                        won=lambda i: i % 2 == 0)
    return pd.DataFrame(team + league)


def test_match_and_profile():
    df = _df()
    m = match_situation(df, Situation("T", "test", "attacker", buy="Full buy"))
    assert len(m.team) == 24 and not m.widened
    p = profile(m.team, "attacker")
    assert math.isclose(p["site_share"]["A"], 20 / 24)
    assert math.isclose(p["op_rate"], 0.5)


def _operator_rows(team_id, specs, date="2026-06-10"):
    rows = _rows(team_id, len(specs), site=lambda i: "A", op=lambda i: specs[i]["n_op"] > 0,
                 won=lambda i: specs[i]["won"])
    for row, spec in zip(rows, specs):
        row.update(spec)
        row["date"] = spec.get("date", date)
    return rows


def _operator_data():
    team = _operator_rows("T", [
        {"buy": "Full buy", "n_op": 1, "op_holder": "Alice,Bob", "fk_known": True,
         "fk_player": "Alice", "fk_zone": "Mid Top", "fk_won": True, "op_died_first": False, "won": True},
        {"buy": "Full buy", "n_op": 1, "op_holder": "Alice", "fk_known": True,
         "fk_player": "Alice", "fk_zone": "Mid Top", "fk_won": False, "op_died_first": True, "won": False},
        {"buy": "Full buy", "n_op": 0, "op_holder": "", "fk_known": True,
         "fk_player": "Alice", "fk_zone": "A Site", "fk_won": True, "op_died_first": False, "won": True},
        {"buy": "Eco", "n_op": 1, "op_holder": "Bob", "fk_known": False,
         "fk_player": "", "fk_zone": "", "fk_won": False, "op_died_first": False, "won": False},
        {"buy": "Eco", "n_op": 1, "op_holder": "Bob", "fk_known": True,
         "fk_player": "Alice", "fk_zone": "A Site", "fk_won": True, "op_died_first": False, "won": True},
        {"buy": "Eco", "n_op": 0, "op_holder": "", "fk_known": False,
         "fk_player": "", "fk_zone": "", "fk_won": False, "op_died_first": False, "won": False},
    ])
    league = _operator_rows("L", [
        {"buy": "Full buy", "n_op": 1, "won": True},
        {"buy": "Full buy", "n_op": 0, "won": False},
        {"buy": "Eco", "n_op": 0, "won": True},
        {"buy": "Eco", "n_op": 1, "won": False},
    ])
    return pd.DataFrame(team), pd.DataFrame(league)


def test_operator_profile_aggregates_counts_holders_deaths_and_zones():
    team, league = _operator_data()
    result = operator_profile(team, league)

    assert result["rounds"] == 6 and result["op_rounds"] == 4
    buys = {row["buy"]: row for row in result["buys"]}
    assert (buys["Full buy"]["op_rounds"], buys["Full buy"]["rounds"]) == (2, 3)
    assert buys["Full buy"]["rate"] == 2 / 3
    assert (buys["Full buy"]["league_op_rounds"], buys["Full buy"]["league_rounds"]) == (1, 2)
    assert buys["Full buy"]["league_rate"] == 0.5

    holders = {row["player"]: row for row in result["holders"]}
    assert holders["Alice"]["rounds"] == 2 and holders["Alice"]["share"] == 0.5
    assert holders["Bob"]["rounds"] == 3 and holders["Bob"]["share"] == 0.75
    assert result["death"] == {
        "known_rounds": 3, "first_rounds": 1, "first_rate": 1 / 3, "first_wins": 0,
        "first_win_rate": 0.0, "other_rounds": 2, "other_wins": 2, "other_win_rate": 1.0,
    }
    assert result["zones"] == [{"zone": "Mid Top", "rounds": 2, "won": 1, "lost": 1}]


def test_operator_profile_empty_inputs_have_no_fabricated_rates():
    result = operator_profile(pd.DataFrame(), pd.DataFrame())
    assert result["rounds"] == result["op_rounds"] == 0
    assert result["buys"] == result["holders"] == result["zones"] == []
    assert result["death"]["first_rate"] is None

    no_op = pd.DataFrame(_operator_rows("T", [{"buy": "Eco", "n_op": 0, "won": False}]))
    result = operator_profile(no_op, pd.DataFrame())
    assert result["op_rounds"] == 0 and result["holders"] == []
    assert result["buys"][0]["rate"] == 0 and result["buys"][0]["league_rate"] is None


def test_live_operator_profile_filters_team_league_map_side_and_date():
    team, league = _operator_data()
    rows = pd.concat([team, league], ignore_index=True)
    old = team.iloc[[0]].copy()
    old["date"] = "2026-06-01"
    wrong_map = team.iloc[[0]].copy()
    wrong_map["map"] = "other"
    wrong_side = team.iloc[[0]].copy()
    wrong_side["side"] = "defender"
    old_league = league.iloc[[0]].copy()
    old_league["date"] = "2026-06-01"
    rows = pd.concat([rows, old, wrong_map, wrong_side, old_league], ignore_index=True)
    src = LiveSource(rows, pd.DataFrame({"t": []}), {})

    result = src.operator_profile("T", "test", "attacker", "2026-06-10")
    assert result["rounds"] == 6
    full_buy = next(row for row in result["buys"] if row["buy"] == "Full buy")
    assert full_buy["rounds"] == 3
    assert full_buy["league_rounds"] == 2


def test_demo_operator_profile_reads_aggregates_and_old_bundle_is_missing(tmp_path):
    team, league = _operator_data()
    expected = operator_profile(team, league)
    bundle_path = tmp_path / "bundle.json.gz"
    bundle = {"data": {"T|test|attacker": {"operator": expected}}}
    with gzip.open(bundle_path, "wt", encoding="utf-8") as f:
        json.dump(bundle, f)
    src = DemoSource(bundle_path)
    assert src.operator_profile("T", "test", "attacker", "2026-06-10") == expected

    legacy_path = tmp_path / "legacy.json.gz"
    with gzip.open(legacy_path, "wt", encoding="utf-8") as f:
        json.dump({"data": {"T|test|attacker": {}}}, f)
    legacy = DemoSource(legacy_path)
    assert legacy.operator_profile("T", "test", "attacker", "2026-06-10") is None


def test_live_weapon_buy_profile_filters_team_map_side_and_date():
    team, league = _operator_data()
    team["primary_weapons"] = ["operator,vandal"] * len(team)
    league["primary_weapons"] = ["phantom,vandal"] * len(league)
    old = team.iloc[[0]].copy()
    old["date"] = "2026-06-01"
    wrong_map = team.iloc[[0]].copy()
    wrong_map["map"] = "other"
    wrong_side = team.iloc[[0]].copy()
    wrong_side["side"] = "defender"
    rows = pd.concat([team, league, old, wrong_map, wrong_side], ignore_index=True)
    src = LiveSource(rows, pd.DataFrame(columns=["t"]), {})

    result = src.weapon_buy_profile("T", "test", "attacker", "2026-06-10")
    full_buy = next(row for row in result["buys"] if row["buy"] == "Full buy")
    assert full_buy["rounds"] == 3 and full_buy["league_rounds"] == 2
    assert full_buy["weapons"][0]["weapon"] == "operator"


def test_weapon_buy_profile_compares_player_shares_and_round_rates():
    import c9_timeout.analysis as analysis

    team = pd.DataFrame({"buy": ["Full buy"] * 3,
                         "primary_weapons": ["operator,vandal,judge", "phantom,vandal", "operator,operator,bucky"]})
    league = pd.DataFrame({"buy": ["Full buy"] * 3,
                           "primary_weapons": ["vandal,vandal", "judge,phantom", "operator,bucky"]})

    result = analysis.weapon_buy_profile(team, league)
    full = result["buys"][0]
    weapons = {row["weapon"]: row for row in full["weapons"]}
    assert full["players"] == 8 and full["league_players"] == 6
    assert weapons["operator"]["share"] == 3 / 8
    assert weapons["operator"]["league_share"] == 1 / 6
    assert full["second_sniper_rounds"] == 1 and full["second_sniper_rate"] == 1 / 3
    assert full["league_second_sniper_rounds"] == 0 and full["league_second_sniper_rate"] == 0
    assert full["shotgun_rounds"] == 2 and full["shotgun_rate"] == 2 / 3
    assert full["league_shotgun_rate"] == 2 / 3


def test_live_map_pool_counts_final_round_results_and_date_window():
    rows = []
    for mp, game, results, date in (
        ("test", "g1", [False, True], "2026-06-10"),
        ("test", "g2", [True], "2026-06-11"),
        ("test", "g3", [False], "2026-06-12"),
        ("other", "g4", [True], "2026-06-13"),
        ("other", "g5", [False], "2026-06-01"),
    ):
        for round_no, won in enumerate(results, 1):
            rows.append({"team_id": "T", "map": mp, "game_id": game, "round": round_no,
                         "won": won, "date": date})
    src = LiveSource(pd.DataFrame(rows), pd.DataFrame(columns=["t"]), {})

    result = src.map_pool("T", "2026-06-10")
    assert result == [
        {"map": "test", "games": 3, "wins": 2, "win_rate": 2 / 3},
        {"map": "other", "games": 1, "wins": 1, "win_rate": 1.0},
    ]


def test_demo_map_pool_reads_bundle_aggregates(tmp_path):
    pool = [{"map": "test", "games": 2, "wins": 1, "win_rate": 0.5}]
    bundle_path = tmp_path / "bundle.json.gz"
    with gzip.open(bundle_path, "wt", encoding="utf-8") as f:
        json.dump({"data": {}, "map_pool": {"T": pool}}, f)
    src = DemoSource(bundle_path)
    assert src.map_pool("T", "2026-06-10") == pool


def test_demo_weapon_buy_profile_reads_aggregates_and_old_bundle_is_missing(tmp_path):
    profile = {"buys": [{"buy": "Full buy", "weapons": []}]}
    bundle_path = tmp_path / "bundle.json.gz"
    with gzip.open(bundle_path, "wt", encoding="utf-8") as f:
        json.dump({"data": {"T|test|attacker": {"weapon_buys": profile}}}, f)
    src = DemoSource(bundle_path)
    assert src.weapon_buy_profile("T", "test", "attacker", "2026-06-10") == profile

    legacy_path = tmp_path / "legacy.json.gz"
    with gzip.open(legacy_path, "wt", encoding="utf-8") as f:
        json.dump({"data": {"T|test|attacker": {}}}, f)
    legacy = DemoSource(legacy_path)
    assert legacy.weapon_buy_profile("T", "test", "attacker", "2026-06-10") is None


def test_retake_carryover_tracks_losing_rounds_after_enemy_plant():
    rows = []
    results = [False, False, False, False, True]
    for series, date in (("old", "2026-01-01"), ("next", "2026-01-02")):
        for round_no, won in enumerate(results, 1):
            rows.append({"team_id": "T", "map": "test", "series_id": series, "date": date,
                         "side": "defender", "buy": "Full buy", "enemy_planted": True,
                         "planted": False, "plant_site": "A", "plant_time": 50.0,
                         "fk_known": False, "fk_won": False, "fk_zone": "", "n_op": 0, "won": won})
    for round_no in range(20):
        rows.append({"team_id": "L", "map": "test", "series_id": "league", "date": "2026-01-02",
                     "side": "defender", "buy": "Full buy", "enemy_planted": True,
                     "planted": False, "plant_site": "A", "plant_time": 50.0,
                     "fk_known": False, "fk_won": False, "fk_zone": "", "n_op": 0,
                     "won": round_no % 2 == 1})

    result = carryover_table(pd.DataFrame(rows))["retake"]
    assert result["flags"] == 1 and result["rounds"] == 5
    assert result["history"] == 0.8 and result["league"] == 0.6
    assert result["next"] == 0.8 and result["carryover"] == 1.0


def test_widening_when_too_few_rounds():
    df = _df()
    m = match_situation(df, Situation("T", "test", "attacker", buy="Eco"))
    assert "buy type" in m.widened and len(m.team) == 24


def test_reads_flag_real_differences():
    df = _df()
    m = match_situation(df, Situation("T", "test", "attacker"))
    kinds = {r.kind for r in build_reads(m)}
    assert "site" in kinds          # 83% A vs league 50%
    assert "operator" in kinds      # 50% vs league 10%


def test_matrix_has_league_columns():
    mx = situation_matrix(_df(), "T", "test", "attacker", None)
    assert {"Rounds", "Win %", "League win %", "A %"} <= set(mx.columns)


def test_wilson_and_trust():
    assert wilson_low(0, 0) == 0
    assert 0 < wilson_low(8, 10) < 0.8
    assert trust_key(0.5) == "holds"
    assert trust_key(0.2) == "partly"
    assert trust_key(0.05) == "rarely"
    assert trust_key(None) == "untested"


def test_wilson_interval_and_evidence_label():
    from c9_timeout.analysis import Read, wilson_high
    from c9_timeout.report import timeout_card_html
    from c9_timeout.ui import evidence_label

    assert wilson_high(0, 0) == 1.0
    assert wilson_low(6, 10) < 0.6 < wilson_high(6, 10)
    assert wilson_high(50, 100) - wilson_low(50, 100) < wilson_high(5, 10) - wilson_low(5, 10)
    assert abs((wilson_low(7, 10) + wilson_high(10 - 7, 10)) - 1) < 1e-9
    rd = Read("site", "site", dict(site="A", k=34, n=56, share="61%", base="40%", others="B"), 34, 56, 34 / 56, 0.4)
    lo, hi = rd.interval
    assert lo < 34 / 56 < hi
    en, es = evidence_label(rd, "en"), evidence_label(rd, "es")
    assert "56 rounds" in en and "61% (" in en and en.endswith("%)")
    assert "56 rondas" in es and "61% (" in es
    assert f"({round(100 * lo)}–{round(100 * hi)}%)" in en
    card = timeout_card_html("C9", "all", 56, [], [], [rd], None, "en")
    assert en in card
