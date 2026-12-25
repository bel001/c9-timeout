"""Build aggregate-only pre-match case studies from the local round cache.

Run with `uv run python scripts/case_studies.py` after building the cache and demo bundle.
The output deliberately contains no round identifiers, player positions, or round-level records.
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from c9_timeout.analysis import Match, Read, Situation, build_reads, early_tells, recent_changes
from c9_timeout.config import OPENING_UTILITY_SECONDS, ROUNDS_FILE, UTILITY_FILE
from c9_timeout.i18n import kind_label

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_FILE = ROOT / "demo" / "bundle.json.gz"
REPORT_FILE = ROOT / "docs" / "CASE_STUDIES.md"
HISTORY_DAYS = 180
MIN_HISTORY_ROUNDS = 8
MIN_MATCH_ROUNDS = 6
TELL_SECONDS = 15
KEYS = ["series_id", "game_id", "round", "team_id"]


def _json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(v) for v in value]
    if hasattr(value, "item"):
        value = value.item()
    if pd.isna(value):
        return None
    return value


def _scored(hits: int, rounds: int) -> dict[str, Any]:
    status = "not_observed" if rounds == 0 else "hit" if hits * 2 > rounds else "miss"
    return {"status": status, "hits": int(hits), "misses": int(rounds - hits), "rounds": int(rounds),
            "rate": float(hits / rounds) if rounds else None}


def _matching_casts(rows: pd.DataFrame, utility: pd.DataFrame, agent: str, ability: str, zone: str,
                    seconds: int) -> set[tuple]:
    if rows.empty or utility.empty:
        return set()
    casts = utility[(utility["t"] <= seconds) & utility["agent"].astype(str).str.lower().eq(agent.lower())
                    & utility["ability"].eq(ability) & utility["zone"].eq(zone)]
    if casts.empty:
        return set()
    return set(map(tuple, casts.merge(rows[KEYS].drop_duplicates(), on=KEYS)[KEYS].drop_duplicates().itertuples(
        index=False, name=None)))


def evaluate_read(read: Read, rows: pd.DataFrame, utility: pd.DataFrame) -> dict[str, Any]:
    """Check one pre-match read on later same-map, same-side rounds using its relevant denominator."""
    template, params = read.template, read.params
    eligible = rows
    successes = pd.Series(False, index=rows.index)
    if template == "site":
        eligible = rows[rows["planted"] & rows["plant_site"].ne("")]
        successes = eligible["plant_site"].eq(params["site"])
    elif template in {"tempo_fast", "tempo_slow"}:
        eligible = rows[rows["planted"] & rows["plant_time"].notna()]
        successes = eligible["plant_time"].lt(40) if template == "tempo_fast" else eligible["plant_time"].ge(40)
    elif template == "retake":
        eligible = rows[rows["enemy_planted"] & rows["plant_site"].eq(params["site"])]
        successes = ~eligible["won"]
    elif template in {"op_yes", "op_no"}:
        has_op = rows["n_op"].gt(0)
        successes = has_op if template == "op_yes" else ~has_op
    elif template == "contact":
        eligible = rows[rows["fk_known"] & rows["fk_zone"].astype(bool)]
        successes = eligible["fk_zone"].eq(params["zone"])
    elif template == "fold":
        eligible = rows[rows["fk_known"] & ~rows["fk_won"]]
        successes = ~eligible["won"]
    elif template in {"danger", "weak"}:
        successes = rows["won"] if template == "danger" else ~rows["won"]
    elif template == "utility":
        agent = params["agent"].lower()
        eligible = rows[rows["comp"].str.lower().str.split(",").apply(lambda agents: agent in agents)]
        signature = _matching_casts(eligible, utility, agent, params["ability_id"], params["zone"],
                                    int(params["secs"]))
        success_keys = set(map(tuple, eligible[KEYS].itertuples(index=False, name=None))) & signature
        hits = len(success_keys)
        return _scored(hits, len(eligible))
    else:
        return _scored(0, 0)
    return _scored(int(successes.sum()), len(eligible))


def evaluate_tell(tell: dict, rows: pd.DataFrame, utility: pd.DataFrame) -> dict[str, Any]:
    """Check a predicted plant-site cue on all later cue rounds; unplanted rounds stay explicit."""
    if rows.empty:
        return {"status": "not_observed", "cue_rounds": 0, "planted_rounds": 0, "hits": 0, "misses": 0,
                "unplanted": 0, "rate": None}
    attack = rows[rows["side"].eq("attacker")]
    cue_type, zone = tell["cue_type"], tell["zone"]
    if cue_type == "utility":
        cues = utility[(utility["t"] <= TELL_SECONDS) & utility["zone"].astype(bool)
                       & utility["agent"].astype(str).str.lower().eq(str(tell["agent"]).lower())
                       & utility["ability"].eq(tell["ability"])
                       & utility["zone"].eq(zone)].merge(attack[KEYS].drop_duplicates(), on=KEYS)
        keys = cues[KEYS].drop_duplicates()
    else:
        keys = attack[attack["fk_known"] & attack["fk_time"].le(TELL_SECONDS)
                      & attack["fk_zone"].eq(zone)][KEYS].drop_duplicates()
    if keys.empty:
        return {"status": "not_observed", "cue_rounds": 0, "planted_rounds": 0, "hits": 0, "misses": 0,
                "unplanted": 0, "rate": None}
    observed = keys.merge(attack[KEYS + ["planted", "plant_site"]], on=KEYS, how="left")
    planted = observed[observed["planted"] & observed["plant_site"].ne("")]
    hits = int(planted["plant_site"].eq(tell["site"]).sum())
    misses = len(planted) - hits
    unplanted = len(observed) - len(planted)
    scored = _scored(hits, len(planted))
    return {"status": scored["status"], "cue_rounds": int(len(observed)), "planted_rounds": int(len(planted)),
            "hits": hits, "misses": int(misses), "unplanted": int(unplanted), "rate": scored["rate"]}


def evaluate_change(change: dict, rows: pd.DataFrame, utility: pd.DataFrame) -> dict[str, Any]:
    """Call a change a hit when the match rate is closer to its recent level than its prior level."""
    kind, site = change["kind"], change.get("site", "")
    eligible = rows
    hits = 0
    if kind == "operator":
        hits = int(rows["n_op"].gt(0).sum())
    elif kind == "site":
        eligible = rows[rows["planted"] & rows["plant_site"].ne("")]
        hits = int(eligible["plant_site"].eq(site).sum())
    elif kind == "retake":
        eligible = rows[rows["enemy_planted"] & rows["plant_site"].eq(site)]
        hits = int(eligible["won"].sum())
    elif kind == "utility":
        casts = _matching_casts(rows, utility, change["agent"], change["ability"], change["zone"],
                                OPENING_UTILITY_SECONDS)
        round_keys = set(map(tuple, rows[KEYS].itertuples(index=False, name=None)))
        hits = len(casts & round_keys)
    rounds = len(eligible)
    if not rounds:
        status = "not_observed"
        rate = None
    else:
        rate = hits / rounds
        recent_rate = change["k_recent"] / change["n_recent"]
        prior_rate = change["k_prior"] / change["n_prior"]
        status = "hit" if abs(rate - recent_rate) < abs(rate - prior_rate) else "miss"
    return {"status": status, "hits": int(hits), "rounds": int(rounds), "rate": rate}


def _utility_for(rows: pd.DataFrame, utility: pd.DataFrame) -> pd.DataFrame:
    if rows.empty or utility.empty:
        return utility.iloc[0:0]
    relevant_utility = utility[utility["team_id"].isin(rows["team_id"].unique())]
    return relevant_utility.merge(rows[KEYS].drop_duplicates(), on=KEYS, how="inner")


def _case_for(team_id: str, map_name: str, side: str, target: pd.DataFrame, history: pd.DataFrame,
              league: pd.DataFrame, utility: pd.DataFrame) -> dict[str, Any]:
    target_rows = target.drop(columns="_case_date", errors="ignore")
    history_rows = history.drop(columns="_case_date", errors="ignore")
    team_history_utility = _utility_for(history_rows, utility)
    full_history_utility = _utility_for(pd.concat([history_rows, league], ignore_index=True), utility)
    target_utility = _utility_for(target_rows, utility)
    date = pd.to_datetime(target["_case_date"]).min()
    since = (date - pd.Timedelta(days=HISTORY_DAYS)).date().isoformat()
    situation = Situation(team_id, map_name, side, since=since)
    reads = build_reads(Match(history_rows, league, situation), full_history_utility)
    tells_frame = early_tells(history_rows, team_history_utility) if side == "attacker" else pd.DataFrame()
    changes_frame = recent_changes(history_rows, team_history_utility)
    read_results = []
    for read in reads:
        record = {
            "kind": read.kind, "template": read.template, "params": read.params, "k": read.k, "n": read.n,
            "team_rate": read.team_rate, "league_rate": read.league_rate,
            "evaluation": evaluate_read(read, target_rows, target_utility),
        }
        read_results.append(_json_value(record))
    tell_results = []
    for tell in tells_frame.to_dict("records"):
        tell_results.append(_json_value({**tell, "evaluation": evaluate_tell(tell, target_rows, target_utility)}))
    change_results = []
    for change in changes_frame.to_dict("records"):
        change_results.append(_json_value({**change, "evaluation": evaluate_change(change, target_rows, target_utility)}))
    return {
        "team_id": team_id,
        "team": str(target_rows["team"].iloc[0]),
        "opponent": str(target_rows["opp"].iloc[0]),
        "map": map_name,
        "side": side,
        "match_date": date.date().isoformat(),
        "history_rounds": int(len(history_rows)),
        "match_rounds": int(len(target_rows)),
        "pre_match_reads": read_results,
        "early_tells": tell_results,
        "changes": change_results,
    }


def _case_score(case: dict) -> tuple[bool, int, int, int, int, int, int]:
    observed = sum(row["evaluation"]["rounds"] for row in case["pre_match_reads"])
    observed += sum(row["evaluation"]["planted_rounds"] for row in case["early_tells"])
    observed += sum(row["evaluation"]["rounds"] for row in case["changes"])
    return (len(case["early_tells"]) > 0, len(case["pre_match_reads"]), len(case["early_tells"]),
            len(case["changes"]), observed, case["history_rounds"], case["match_rounds"])


def build_case_studies(rounds: pd.DataFrame, utility: pd.DataFrame, demo_bundle: dict,
                       count: int = 3) -> list[dict[str, Any]]:
    """Choose three prior-only case studies with opponents present in the demo bundle."""
    if rounds.empty or utility.empty:
        return []
    data = rounds.copy()
    data["_case_date"] = pd.to_datetime(data["date"], errors="coerce").dt.normalize()
    data = data[data["_case_date"].notna()]
    demo_teams = {str(team["team_id"]): str(team["name"]) for team in demo_bundle.get("teams", [])}
    demo_ids = set(demo_teams)
    preferred = [team_id for name in ("Cloud9 GC", "Cloud9")
                 for team_id, team_name in demo_teams.items() if team_name == name]
    group_cols = ["team_id", "series_id", "game_id", "map", "side"]
    team_groups = {key: group for key, group in data.groupby(["team_id", "map", "side"], sort=False)}
    league_groups = {key: group for key, group in data.groupby(["map", "side"], sort=False)}
    casts = utility[utility["t"] <= OPENING_UTILITY_SECONDS].drop(columns=["map", "side"], errors="ignore")
    casts = casts.merge(data[KEYS + ["map", "side"]], on=KEYS)
    cast_groups = {key: group.drop(columns=["map", "side"]) for key, group in casts.groupby(["map", "side"])}

    def collect(team_ids: set[str]) -> list[dict[str, Any]]:
        candidates = []
        subset = data[data["team_id"].astype(str).isin(team_ids) & data["opp_id"].astype(str).isin(demo_ids)]
        for (team_id, _series_id, _game_id, map_name, side), target in subset.groupby(group_cols, sort=False):
            day = target["_case_date"].min()
            lo = day - pd.Timedelta(days=HISTORY_DAYS)
            team_rows = team_groups.get((team_id, map_name, side))
            league_rows = league_groups.get((map_name, side))
            if team_rows is None or league_rows is None:
                continue
            history = team_rows[(team_rows["_case_date"] < day) & (team_rows["_case_date"] >= lo)]
            if len(history) < MIN_HISTORY_ROUNDS or len(target) < MIN_MATCH_ROUNDS:
                continue
            league = league_rows[(league_rows["team_id"] != team_id) & (league_rows["_case_date"] < day)
                                 & (league_rows["_case_date"] >= lo)].drop(columns="_case_date")
            map_casts = cast_groups.get((map_name, side), utility.iloc[:0])
            case = _case_for(str(team_id), str(map_name), str(side), target, history, league, map_casts)
            case["_series_key"] = str(target["series_id"].iloc[0])
            candidates.append(case)
        return candidates

    candidates = collect(set(preferred)) if preferred else []
    if len({case["_series_key"] for case in candidates}) < count:
        candidates.extend(collect(demo_ids - set(preferred)))
    candidates.sort(key=_case_score, reverse=True)
    selected = []
    used_series = set()
    for team_id in preferred:
        match = next((case for case in candidates if case["team_id"] == team_id
                      and case["_series_key"] not in used_series), None)
        if match is not None:
            selected.append(match)
            used_series.add(match["_series_key"])
            if len(selected) == count:
                break
    for case in candidates:
        if len(selected) >= count:
            break
        if case["_series_key"] not in used_series:
            selected.append(case)
            used_series.add(case["_series_key"])
    for case in selected:
        case.pop("_series_key", None)
    return selected


def _outcome_summary(cases: list[dict[str, Any]]) -> str:
    """Count observed case outcomes while excluding cases with no measurable result."""
    totals = {"reads": {"hit": 0, "miss": 0}, "Early tells": {"hit": 0, "miss": 0},
              "recent changes": {"hit": 0, "miss": 0}}
    for case in cases:
        for label, key in (("reads", "pre_match_reads"), ("Early tells", "early_tells"),
                           ("recent changes", "changes")):
            for item in case.get(key, []):
                status = item.get("evaluation", {}).get("status")
                if status in totals[label]:
                    totals[label][status] += 1
    case_label = "the three cases" if len(cases) == 3 else f"these {len(cases)} cases"
    outcome_summary = "; ".join(
        f"{label} {counts['hit']} {'hit' if counts['hit'] == 1 else 'hits'} / "
        f"{counts['miss']} {'miss' if counts['miss'] == 1 else 'misses'}"
        for label, counts in totals.items())
    return f"Across {case_label}, observed outcomes (excluding not observed): {outcome_summary}."


def render_markdown(cases: list[dict[str, Any]]) -> str:
    """Render the summary-only report, including each observed miss."""
    lines = [
        "# Real match check",
        "",
        "We preferred Cloud9 teams against demo opponents and ranked examples by available signals and sample "
        "coverage, including observed opportunities, not by wins or hits. These are illustrative, not random. "
        "Each case uses only rounds from the 180 days before the match date, on the same map and side. "
        "The card is built from all buy types; early tells and recent changes use the same pre-match window. "
        "A read or tell is a hit only when a majority of its observed target rounds support it. Unplanted cue "
        "rounds are reported separately. A recent-change item is a hit when the match rate is closer to its "
        "pre-match recent rate than to its earlier rate. Only aggregate counts and rates are included.",
        "",
    ]
    if not cases:
        lines += ["No qualifying cases were found in the current cache and demo-team set.", ""]
        return "\n".join(lines)
    lines += [_outcome_summary(cases), ""]
    for index, case in enumerate(cases, 1):
        lines += [f"## Case {index}: {case['team']} vs. {case['opponent']} · {case['map'].title()} · "
                  f"{case['side']} · {case['match_date']}", "",
                  f"Pre-match window: {case['history_rounds']} team-rounds; observed in match: "
                  f"{case['match_rounds']} same-side rounds.", "", "### Pre-match reads"]
        if not case["pre_match_reads"]:
            lines += ["- No read passed the app's filters."]
        for data in case["pre_match_reads"]:
            read = Read(data["kind"], data["template"], data["params"], data["k"], data["n"],
                        data["team_rate"], data["league_rate"])
            headline, evidence, _ = read.text("en")
            result = data["evaluation"]
            lines.append(f"- **{headline}** — {evidence}. Match: **{result['status'].replace('_', ' ')}**, "
                         f"{result['hits']}/{result['rounds']} observed rounds" +
                         (f" ({result['rate']:.0%})." if result["rate"] is not None else "."))
        lines += ["", "### Early tells"]
        if not case["early_tells"]:
            lines += ["- No tell passed the app's filters."]
        for tell in case["early_tells"]:
            cue = f"{tell['agent'].title()} {tell['ability'].replace('-', ' ')} from {tell['zone']}" \
                if tell["cue_type"] == "utility" \
                else f"opening duel in {tell['zone']}"
            result = tell["evaluation"]
            lines.append(f"- **{cue} predicts plant {tell['site']}** ({tell['k']}/{tell['n_cue']}, "
                         f"{tell['rate']:.0%} pre-match). Match: **{result['status'].replace('_', ' ')}**, "
                         f"{result['hits']}/{result['planted_rounds']} planted cue rounds; "
                         f"cue rounds without a plant: {result['unplanted']}.")
        lines += ["", "### What changed"]
        if not case["changes"]:
            lines += ["- No recent-change item passed the app's filters."]
        for change in case["changes"]:
            if change["kind"] in {"site", "retake"}:
                label = f"{kind_label('en', change['kind'])} on {change['site']}"
            elif change["kind"] == "utility":
                label = f"{change['agent'].title()} {change['ability'].replace('-', ' ')} from {change['zone']}"
            else:
                label = kind_label("en", change["kind"])
            direction = "New" if change["shift"] > 0 else "Dropped"
            result = change["evaluation"]
            match_rate = f"{result['rate']:.0%}" if result["rate"] is not None else "not observed"
            lines.append(f"- **{direction}: {label}** — recent {change['k_recent']}/{change['n_recent']}; "
                         f"earlier {change['k_prior']}/{change['n_prior']}. Match: "
                         f"**{result['status'].replace('_', ' ')}**, {result['hits']}/{result['rounds']} "
                         f"({match_rate}).")
        lines.append("")
    return "\n".join(lines)


def write_markdown(cases: list[dict[str, Any]], path: Path = REPORT_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(cases), encoding="utf-8")


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from build_demo import check_bundle

    rounds = pd.read_parquet(ROUNDS_FILE)
    utility = pd.read_parquet(UTILITY_FILE)
    with gzip.open(BUNDLE_FILE, "rt", encoding="utf-8") as file:
        bundle = json.load(file)
    bundle["case_studies"] = build_case_studies(rounds, utility, bundle)
    check_bundle(bundle)
    with gzip.open(BUNDLE_FILE, "wt", encoding="utf-8") as file:
        json.dump(bundle, file, separators=(",", ":"))
    write_markdown(bundle["case_studies"])
    for case in bundle["case_studies"]:
        print(f"{case['team']} vs {case['opponent']} · {case['map']} · {case['side']} · {case['match_date']} · "
              f"history {case['history_rounds']} · match {case['match_rounds']} · "
              f"reads {len(case['pre_match_reads'])} · tells {len(case['early_tells'])} · "
              f"changes {len(case['changes'])}")


if __name__ == "__main__":
    main()