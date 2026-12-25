"""Synthetic checks for held-out match scoring; never reads GRID files."""

import pandas as pd

from c9_timeout.analysis import Read
from c9_timeout.source import LiveSource
from scripts.case_studies import (
    _outcome_summary, build_case_studies, evaluate_change, evaluate_read, evaluate_tell,
)

KEYS = ["series_id", "game_id", "round", "team_id"]


def _round(round_id: int, *, team_id: str = "c9", series_id: str = "target", game_id: str = "game",
           date: str = "2026-06-15", plant_site: str = "A", planted: bool = True,
           side: str = "attacker", won: bool = True, n_op: int = 0, fk_known: bool = False,
           fk_zone: str = "", fk_time: float = 20, opp_id: str = "opp") -> dict:
    return {
        "series_id": series_id, "game_id": game_id, "round": round_id, "team_id": team_id,
        "team": "Cloud9 GC" if team_id == "c9" else "Opponent", "opp_id": opp_id, "opp": "Opponent",
        "map": "Lotus", "side": side, "date": date, "buy": "Full buy", "won": won, "n_op": n_op,
        "op_holder": "", "op_died_first": False, "fk_known": fk_known, "fk_won": False,
        "fk_time": fk_time, "fk_zone": fk_zone, "fk_player": "", "planted": planted,
        "plant_site": plant_site if planted else "", "plant_time": 30.0 if planted else float("nan"),
        "enemy_planted": False, "comp": "omen",
    }


def test_read_evaluation_uses_observed_site_rounds_only() -> None:
    rows = pd.DataFrame([_round(i, plant_site="A" if i < 4 else "B") for i in range(6)])
    read = Read("site", "site", {"site": "A"}, 8, 10, 0.8, 0.3)

    assert evaluate_read(read, rows, pd.DataFrame())["status"] == "hit"
    assert evaluate_read(read, rows, pd.DataFrame()) == {
        "status": "hit", "hits": 4, "misses": 2, "rounds": 6, "rate": 4 / 6,
    }

    no_plants = rows.assign(planted=False, plant_site="")
    assert evaluate_read(read, no_plants, pd.DataFrame())["status"] == "not_observed"


def test_tell_evaluation_separates_misses_and_unplanted_cues() -> None:
    rows = pd.DataFrame([
        _round(1, plant_site="A", fk_known=True, fk_zone="C Mound", fk_time=8),
        _round(2, plant_site="B", fk_known=True, fk_zone="C Mound", fk_time=10),
        _round(3, planted=False, fk_known=True, fk_zone="C Mound", fk_time=11),
        _round(4, fk_known=True, fk_zone="A Lobby", fk_time=8),
    ])
    result = evaluate_tell({"cue_type": "duel", "zone": "C Mound", "site": "A"}, rows, pd.DataFrame())

    assert result == {"status": "miss", "cue_rounds": 3, "planted_rounds": 2, "hits": 1,
                     "misses": 1, "unplanted": 1, "rate": 0.5}


def test_change_evaluation_checks_whether_match_is_closer_to_recent_rate() -> None:
    rows = pd.DataFrame([_round(i, n_op=int(i < 4)) for i in range(6)])
    change = {"kind": "operator", "k_recent": 8, "n_recent": 10, "k_prior": 1, "n_prior": 10}

    assert evaluate_change(change, rows, pd.DataFrame()) == {
        "status": "hit", "hits": 4, "rounds": 6, "rate": 4 / 6,
    }
    assert evaluate_change({**change, "k_recent": 1, "k_prior": 9}, rows.assign(n_op=0),
                           pd.DataFrame())["status"] == "hit"


def test_case_study_report_summarizes_hits_and_misses_excluding_unobserved():
    cases = [{
        "pre_match_reads": [
            {"evaluation": {"status": "hit"}}, {"evaluation": {"status": "miss"}},
            {"evaluation": {"status": "not_observed"}},
        ],
        "early_tells": [{"evaluation": {"status": "hit"}}, {"evaluation": {"status": "miss"}}],
        "changes": [{"evaluation": {"status": "hit"}}],
    }]

    summary = _outcome_summary(cases)

    assert "reads 1 hit / 1 miss" in summary
    assert "Early tells 1 hit / 1 miss" in summary
    assert "recent changes 1 hit / 0 misses" in summary
    assert "not observed" in summary


def _held_out_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    rounds = []
    utility = []
    for series_index in range(4):
        series_id = f"history-{series_index}"
        date = f"2026-05-{1 + series_index * 10:02d}"
        recent = series_index >= 2
        for round_id in range(8):
            site = "A" if recent else "B"
            rounds.append(_round(round_id, series_id=series_id, game_id=f"game-{series_index}", date=date,
                                 plant_site=site))
            if recent:
                utility.append({"series_id": series_id, "game_id": f"game-{series_index}", "round": round_id,
                                "team_id": "c9", "t": 5.0, "agent": "omen", "ability": "smoke",
                                "zone": "C Mound"})
            rounds.append(_round(round_id, team_id="league", series_id=series_id,
                                 game_id=f"game-{series_index}", date=date, plant_site="B"))
            if series_index == 0 and round_id < 4:
                utility.append({"series_id": series_id, "game_id": f"game-{series_index}", "round": round_id,
                                "team_id": "league", "t": 5.0, "agent": "omen", "ability": "smoke",
                                "zone": "C Mound"})

    target_date = "2026-06-15"
    target_sites = ["A", "A", "B", "", "A", "B"]
    for round_id, site in enumerate(target_sites):
        rounds.append(_round(round_id, series_id="held-out", game_id="held-out-game", date=target_date,
                             plant_site=site, planted=bool(site)))
        if round_id < 4:
            utility.append({"series_id": "held-out", "game_id": "held-out-game", "round": round_id,
                            "team_id": "c9", "t": 5.0, "agent": "omen", "ability": "smoke",
                            "zone": "C Mound"})
    rounds.append(_round(100, team_id="opp", series_id="opponent-only", game_id="opponent-game",
                         date=target_date, opp_id="c9"))

    # Future data is present but must not leak backward into the held-out history window.
    rounds.extend(_round(round_id, series_id="future", game_id="future-game", date="2026-07-01",
                         opp_id="outside-demo")
                  for round_id in range(8))
    return pd.DataFrame(rounds), pd.DataFrame(utility)


def test_builder_uses_only_pre_match_history_and_emits_aggregates() -> None:
    rounds, utility = _held_out_tables()
    bundle_teams = {"teams": [{"team_id": "c9", "name": "Cloud9 GC"},
                              {"team_id": "opp", "name": "Opponent"}]}

    cases = build_case_studies(rounds, utility, bundle_teams, count=1)

    assert len(cases) == 1
    case = cases[0]
    assert case["team"] == "Cloud9 GC"
    assert case["match_date"] == "2026-06-15"
    assert case["history_rounds"] == 32
    assert case["match_rounds"] == 6
    assert case["early_tells"]
    assert case["early_tells"][0]["evaluation"]["cue_rounds"] == 4
    assert case["changes"]
    utility_reads = [read for read in case["pre_match_reads"] if read["template"] == "utility"]
    assert utility_reads
    assert utility_reads[0]["league_rate"] == 0.125

    def keys(value):
        if isinstance(value, dict):
            return set(value) | set().union(*(keys(item) for item in value.values()))
        if isinstance(value, list):
            return set().union(*(keys(item) for item in value)) if value else set()
        return set()

    assert not keys(case) & {"series_id", "game_id", "round", "x", "y", "fk_x", "fk_y", "plant_x", "plant_y"}


def test_live_source_computes_the_aggregate_case_studies():
    rounds, utility = _held_out_tables()
    cases = LiveSource(rounds, utility, {}).case_studies()
    target_case = next(case for case in cases if case["match_date"] == "2026-06-15")

    assert len(cases) == 3
    assert target_case["team"] == "Cloud9 GC"
    assert target_case["early_tells"]