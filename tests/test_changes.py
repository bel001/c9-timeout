"""What changed recently: last 2 series versus the earlier rounds (synthetic data only)."""

import pandas as pd

from c9_timeout.analysis import recent_changes
from c9_timeout.source import DemoSource, LiveSource
from c9_timeout.ui import change_text


def _rows(side: str = "attacker"):
    """s1: 24 old rounds. s2 + s3: 9 recent rounds (5 + 4). Op in 3/24 old and 7/9 recent."""
    rows, casts = [], []
    parts = [("s1", "2026-01-01", 24, 3, 20), ("s2", "2026-02-01", 5, 4, 2), ("s3", "2026-02-02", 4, 3, 2)]
    for sid, date, n, ops, site_a in parts:
        old = sid == "s1"
        for i in range(n):
            key = dict(series_id=sid, game_id=sid, round=i + 1, team_id="T")
            site = "A" if (i < site_a or side == "defender") else "B"
            rows.append({**key, "map": "test", "side": side, "date": date, "n_op": int(i < ops),
                         "planted": side == "attacker", "enemy_planted": side == "defender", "plant_site": site,
                         "won": (i < 15) if old else (i < 1)})
            if (old and i < 15) or (not old and i < 1):
                casts.append({**key, "agent": "viper", "ability": "poison-cloud", "zone": "A Lobby", "t": 5.0})
    return pd.DataFrame(rows), pd.DataFrame(casts)


def test_recent_changes_flags_operator_site_and_utility_shifts():
    df, ut = _rows()
    out = recent_changes(df, ut)
    op = out[out["kind"] == "operator"].iloc[0]
    assert (op["k_recent"], op["n_recent"], op["k_prior"], op["n_prior"]) == (7, 9, 3, 24)
    assert op["shift"] > 0
    viper = out[out["kind"] == "utility"].iloc[0]
    assert (viper["zone"], viper["k_recent"], viper["n_recent"], viper["k_prior"], viper["n_prior"]) == (
        "A Lobby", 2, 9, 15, 24)
    assert viper["shift"] < 0
    assert set(out["kind"]) <= {"operator", "site", "utility"} and len(out) <= 4


def test_recent_changes_needs_rounds_in_each_part_and_two_series():
    df, ut = _rows()
    few = df[df["series_id"].isin(["s1", "s2"])]
    assert recent_changes(few, ut).empty  # only one series per part: the 5 recent rounds are below 8
    assert recent_changes(df[df["series_id"] == "s1"], ut).empty
    assert recent_changes(df.iloc[0:0], ut).empty


def test_recent_changes_defense_compares_retake_win_rate():
    df, ut = _rows("defender")
    out = recent_changes(df, ut)
    assert "site" not in set(out["kind"]) and "retake" in set(out["kind"])
    row = out[out["kind"] == "retake"].iloc[0]
    assert (row["site"], row["k_recent"], row["n_recent"], row["k_prior"], row["n_prior"]) == ("A", 2, 9, 15, 24)
    assert row["shift"] < 0
    assert change_text(row.to_dict(), "en") == "Dropped: retakes A in 2/9 recent rounds (was 15/24)"


def test_change_text_is_localized():
    df, ut = _rows()
    out = recent_changes(df, ut)
    op = out[out["kind"] == "operator"].iloc[0].to_dict()
    assert change_text(op, "en") == "New: Op bought in 7/9 recent rounds (was 3/24)"
    assert change_text(op, "es").startswith("Nuevo: Op comprado en 7/9")
    viper = out[out["kind"] == "utility"].iloc[0].to_dict()
    assert change_text(viper, "en") == "Dropped: Viper poison cloud from A Lobby (2/9 recent, was 15/24)"
    assert change_text(viper, "es").startswith("Abandonado:")


def test_both_sources_expose_recent_changes():
    assert hasattr(LiveSource, "recent_changes") and hasattr(DemoSource, "recent_changes")
