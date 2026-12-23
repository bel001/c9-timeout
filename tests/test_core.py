"""Unit tests on synthetic data: they never need the licensed GRID files."""

import math

import pandas as pd

from c9_timeout.analysis import Situation, build_reads, match_situation, profile, situation_matrix, wilson_low
from c9_timeout.backtest import trust_label
from c9_timeout.mapdata import Callout, MapInfo, _label, site_of, zone_name
from c9_timeout.parse import _streak, buy_class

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
    assert trust_label(0.5) == "Holds up"
    assert trust_label(0.2) == "Partly holds up"
    assert trust_label(0.05) == "Rarely holds up"
    assert trust_label(None) == "Untested"
