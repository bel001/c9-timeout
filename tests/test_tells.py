"""Early tells: in-round cues in the first 15 s that point to the plant site (synthetic data only)."""

import pandas as pd

from c9_timeout.analysis import early_tells, tell_cues
from c9_timeout.backtest import KIND_LABELS, _tell_check
from c9_timeout.i18n import kind_label
from c9_timeout.ui import tell_parts


def _series(sid: str, date: str, n_c: int, n_b: int, team: str = "T"):
    """n_c rounds plant C after an Omen cast from C Door (t=9); n_b plant B after a B Main opening duel (t=10).

    Every round also has a Viper cast from Mid at t=5 (no site signal) and a late Sova cast (t=20, too late)."""
    rows, casts = [], []
    for i in range(n_c + n_b):
        c = i < n_c
        key = dict(series_id=sid, game_id=sid, round=i + 2, team_id=team)
        rows.append({**key, "map": "test", "side": "attacker", "date": date, "planted": True,
                     "plant_site": "C" if c else "B", "fk_known": True,
                     "fk_zone": "Mid Top" if c else "B Main", "fk_time": 20.0 if c else 10.0})
        if c:
            casts.append({**key, "agent": "omen", "ability": "dark-cover", "zone": "C Door", "t": 9.0})
        casts.append({**key, "agent": "viper", "ability": "snake-bite", "zone": "Mid", "t": 5.0})
        casts.append({**key, "agent": "sova", "ability": "recon", "zone": "C Door", "t": 20.0})
    return rows, casts


def _data():
    rows, casts = _series("s1", "2026-01-01", 12, 8)
    return pd.DataFrame(rows), pd.DataFrame(casts)


def test_early_tells_flags_cues_that_beat_the_teams_site_share():
    df, ut = _data()
    out = early_tells(df, ut)
    omen = out[out["agent"] == "omen"].iloc[0]
    assert (omen["site"], omen["k"], omen["n_cue"], omen["rate"]) == ("C", 12, 12, 1.0)
    assert omen["base"] == 0.6 and round(omen["lift"], 6) == 0.4 and omen["median_t"] == 9.0
    duel = out[out["cue_type"] == "duel"].iloc[0]
    assert (duel["zone"], duel["site"], duel["k"], duel["n_cue"]) == ("B Main", "B", 8, 8)
    # Viper from Mid happens in every round (P(C)=0.6 < 0.65); the late Sova cast is past 15 s;
    # the Mid Top duels are at 20 s, so neither becomes a cue.
    assert set(out["agent"]) == {"omen", ""}
    assert list(out["lift"] * out["n_cue"] ** 0.5) == sorted(out["lift"] * out["n_cue"] ** 0.5, reverse=True)


def test_early_tells_respects_thresholds_side_and_empty_inputs():
    df, ut = _data()
    few = early_tells(df.iloc[:5], ut)  # 5 cue rounds < 6
    assert few.empty
    assert early_tells(df.assign(side="defender"), ut).empty
    assert early_tells(df.iloc[0:0], ut).empty
    assert len(tell_cues(df, ut, seconds=4)) == 0
    assert "dark-cover" in tell_cues(df, ut)["ability"].tolist()


def test_tell_text_is_localized():
    df, ut = _data()
    row = early_tells(df, ut).query("agent == 'omen'").iloc[0].to_dict()
    head, ev, counter = tell_parts(row, "en")
    assert "Omen dark cover from C Door around 0:09" in head and "plant C" in head
    assert ev == "12/12 (100%) · usually 60%" and "Rotate toward C" in counter
    assert "plantan C" in tell_parts(row, "es")[0]
    assert KIND_LABELS["tell"] and kind_label("es", "tell") == "Señal temprana"


def test_tell_backtest_checks_the_next_series_against_the_league():
    h_rows, h_casts = _series("s1", "2026-01-01", 12, 8)
    n_rows, n_casts = _series("s2", "2026-02-01", 8, 0)
    n_rows[0]["plant_site"] = "B"  # one round breaks the pattern
    rounds = pd.DataFrame(h_rows + n_rows)
    rounds["dt"] = pd.to_datetime(rounds["date"])
    out = _tell_check(rounds, pd.DataFrame(h_casts + n_casts))
    assert out["flags"] == 1 and out["rounds"] == 8
    assert out["next"] == 7 / 8 and out["history"] == 1.0
    assert out["league"] == round(19 / 28, 4)  # league share of C among attack plants
    assert out["carryover"] == round((7 / 8 - 19 / 28) / (1 - 19 / 28), 3)
