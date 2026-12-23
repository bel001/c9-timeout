"""C9 TIMEOUT: the 30-second opponent read for a tactical timeout.

    uv run streamlit run app.py
"""

from __future__ import annotations

import json
import math

import pandas as pd
import streamlit as st

from c9_timeout.analysis import (
    Situation, build_reads, carryover_for, match_situation, opening_utility, pct, profile, rank_reads,
    situation_matrix,
)
from c9_timeout.backtest import KIND_LABELS, load_backtest, trust_label
from c9_timeout.config import (
    BUILD_INFO_FILE, BUY_ORDER, CALLOUTS_FILE, CLOUD9_TEAM_NAMES, DATA_DIR, MOMENTUM_ORDER, OPENING_UTILITY_SECONDS,
    ROUNDS_FILE, UTILITY_FILE,
)
from c9_timeout.mapdata import load_maps
from c9_timeout.plots import situation_map, trust_chart, utility_map
from c9_timeout.report import timeout_card_html

st.set_page_config(page_title="C9 TIMEOUT", page_icon="🕐", layout="wide")

st.markdown("""
<style>
.block-container{padding-top:1.4rem}
.read{border-left:4px solid #00AEEF;background:#111a2a;border-radius:6px;padding:.7rem 1rem;margin:.5rem 0}
.read h4{margin:0 0 .25rem 0;font-size:1.15rem}
.read .ev{color:#c9d3e3}
.read .ct{font-weight:600;margin-top:.35rem}
.chip{display:inline-block;border-radius:999px;padding:1px 9px;margin:6px 6px 0 0;font-size:.78rem;background:#1f2b40}
.chip.good{background:#123d2e;color:#7ff0bf}.chip.mid{background:#3d3412;color:#ffd77a}.chip.bad{background:#3d1520;color:#ff9fb2}
.brand{font-weight:800;letter-spacing:.04em}.brand span{color:#00AEEF}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ data


@st.cache_data(show_spinner="Loading the round table ...")
def load_rounds() -> pd.DataFrame:
    return pd.read_parquet(ROUNDS_FILE)


@st.cache_data(show_spinner="Loading opening utility ...")
def load_utility() -> pd.DataFrame:
    u = pd.read_parquet(UTILITY_FILE)
    return u[u["t"] <= OPENING_UTILITY_SECONDS].reset_index(drop=True)


@st.cache_data
def team_table(df: pd.DataFrame) -> pd.DataFrame:
    last = df.sort_values("date").groupby("team_id").agg(
        name=("team", "last"), last_date=("date", "max"), series=("series_id", "nunique"), event=("event", "last"))
    return last.reset_index()


def setup_guide() -> None:
    st.title("C9 TIMEOUT")
    st.error("The local cache is missing, so there is nothing to show yet.")
    st.markdown(f"""
1. Clone the official GRID data **next to** this project (never inside it):
   ```
   git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../stl-hackathon-2026-grid-starter
   ```
   Expected at: `{DATA_DIR}` (or set `STL_DATA_DIR`).
2. Build the cache (about 3 minutes for all 857 series, plus 2 for the backtest):
   ```
   uv run python build_cache.py
   ```
3. Reload this page.
""")
    st.stop()


if not ROUNDS_FILE.exists() or not UTILITY_FILE.exists():
    setup_guide()

df = load_rounds()
ut = load_utility()
maps = load_maps(str(CALLOUTS_FILE))
bt = load_backtest() or {}
carry = bt.get("carryover")
teams = team_table(df)

# ------------------------------------------------------------------ sidebar: who and where

st.sidebar.markdown("<div class='brand'>C9 <span>TIMEOUT</span></div>", unsafe_allow_html=True)
st.sidebar.caption("What does the opponent do in *this* round situation, and will it still be true next match?")

c9_ids = set(teams.loc[teams["name"].isin(CLOUD9_TEAM_NAMES), "team_id"])
# Cloud9's opponents first, the ones with the most data in front (better default for a demo).
c9_opp_ids = set(df.loc[df["team_id"].isin(c9_ids), "opp_id"])
c9_opp = teams[teams["team_id"].isin(c9_opp_ids)].sort_values("series", ascending=False)["team_id"].tolist()
ordered = c9_opp + [t for t in teams.sort_values("last_date", ascending=False)["team_id"] if t not in c9_opp]
label_of = {r.team_id: f"{r.name}  ·  {r.series} series" for r in teams.itertuples()}

mode = st.sidebar.segmented_control("Mode", ["Scout opponent", "Self-scout Cloud9"], default="Scout opponent")
if mode == "Self-scout Cloud9":
    options = [t for t in ordered if t in c9_ids]
    help_text = "What opponents can read about Cloud9."
else:
    options = [t for t in ordered if t not in c9_ids]
    help_text = "Teams Cloud9 has played are listed first, most recent first."
team_id = st.sidebar.selectbox("Team", options, format_func=lambda t: label_of.get(t, t), help=help_text)
team_name = teams.set_index("team_id").loc[team_id, "name"]
# For an opponent, lower numbers are good news for us; for self-scout, the opposite.
dc = "inverse" if mode != "Self-scout Cloud9" else "normal"
team_rows = df[df["team_id"] == team_id]

map_counts = team_rows.groupby("map")["game_id"].nunique().sort_values(ascending=False)
mp = st.sidebar.selectbox("Map", map_counts.index.tolist(),
                          format_func=lambda m: f"{m.title()}  ·  {map_counts[m]} maps played")

last_day = pd.to_datetime(team_rows["date"].max())
first_day = pd.to_datetime(team_rows["date"].min())
default_since = max(first_day, last_day - pd.Timedelta(days=180))
since = st.sidebar.date_input("Use matches since", value=default_since.date(), min_value=first_day.date(),
                              max_value=last_day.date(),
                              help="Default: the 180 days before their latest match, to follow the current roster.")
since_s = since.isoformat()
window_rows = team_rows[(team_rows["map"] == mp) & (team_rows["date"] >= since_s)]
st.sidebar.caption(f"{window_rows['game_id'].nunique()} maps · {len(window_rows)} team-rounds on {mp.title()} in the window. "
                   f"Last match: {last_day.date()}.")

with st.sidebar.expander("Data"):
    info = json.loads(BUILD_INFO_FILE.read_text()) if BUILD_INFO_FILE.exists() else {}
    st.caption(f"{info.get('series_with_rounds', '?')} series · {info.get('team_rounds', 0):,} team-rounds · "
               f"{info.get('teams', '?')} teams · {len(ut):,} opening casts. Match data provided by GRID. "
               "Callout names from valorant-api.com.")

# ------------------------------------------------------------------ header

st.markdown(f"## {team_name} on {mp.title()}")
tab_card, tab_matrix, tab_map, tab_util, tab_trust = st.tabs(
    ["Timeout Card", "Situation matrix", "Map", "Opening utility", "Can I trust this?"])

# ------------------------------------------------------------------ Timeout Card


def trust_chip(kind: str) -> str:
    c = carryover_for(kind, carry)
    label = trust_label(c)
    cls = {"Holds up": "good", "Partly holds up": "mid", "Rarely holds up": "bad"}.get(label, "")
    tip = f" · {c:.0%} of the edge repeats next match" if c is not None else ""
    return f"<span class='chip {cls}'>Next match: {label}{tip}</span>"


def conf_chip(conf: str) -> str:
    cls = {"High": "good", "Medium": "mid", "Low": "bad"}[conf]
    return f"<span class='chip {cls}'>Sample: {conf}</span>"


with tab_card:
    st.caption("Fill in what you see at the timeout. The card answers: what do they usually do here, "
               "and how sure can we be?")
    c1, c2, c3, c4, c5 = st.columns([1.1, 1, 1, 1.3, 1.4])
    side_label = c1.segmented_control("They are on", ["Attack", "Defense"], default="Attack")
    side = "attacker" if side_label != "Defense" else "defender"
    rnd = c2.number_input("Round", 1, 40, 8)
    their_score = c3.number_input(f"{team_name} score", 0, 30, 3)
    our_score = c3.number_input("Our score", 0, 30, 4)
    if rnd in (1, 13):
        buy = "Pistol"
        c4.info("Pistol round")
    else:
        buy = c4.selectbox("Their buy", [b for b in BUY_ORDER if b != "Pistol"] + ["Any"], index=3,
                           help="Team loadout after the buy phase. Eco < 5k, semi-eco < 10k, force < 20k, full ≥ 20k.")
        buy = None if buy == "Any" else buy
    if rnd in (1, 13):
        momentum = "Half start"
        c5.info("Half start")
    else:
        momentum = c5.selectbox("Their last rounds", [m for m in MOMENTUM_ORDER if m != "Half start"] + ["Any"],
                                index=4)
        momentum = None if momentum == "Any" else momentum
    pressure = "Overtime" if rnd > 24 else ("Map point" if 12 in (their_score, our_score) else None)

    s = Situation(team_id, mp, side, buy=buy, momentum=momentum, pressure=pressure, since=since_s)
    m = match_situation(df, s)
    tp, lp = profile(m.team, side), profile(m.league, side)

    if not tp.get("n"):
        st.warning("No rounds for this team on this map and side in the selected window. Move the date back.")
    else:
        if m.widened:
            st.info(f"Only a few exact matches, so the card widened: **{', '.join(m.widened)}** ignored. "
                    f"Using {tp['n']} rounds: {m.situation.label()}.")
        else:
            st.caption(f"{tp['n']} matching rounds: {m.situation.label()} · league: {lp.get('n', 0):,} rounds")

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("They win this round", pct(tp["win"]), f"{(tp['win'] - lp.get('win', 0)) * 100:+.0f} pp vs league",
                  delta_color=dc)
        holder = next(iter(tp.get("op_holders", {})), "")
        k2.metric("Operator chance", pct(tp["op_rate"]), f"{(tp['op_rate'] - lp.get('op_rate', 0)) * 100:+.0f} pp vs league",
                  delta_color=dc, help=f"Usual holder: {holder}" if holder else None)
        k3.metric("They win the first duel", pct(tp["fk_won"]),
                  f"{(tp['fk_won'] - lp.get('fk_won', 0)) * 100:+.0f} pp vs league", delta_color=dc)
        if side == "attacker":
            split = " ".join(f"{site}{round(100 * v)}" for site, v in sorted(tp.get("site_share", {}).items()))
            k4.metric("Where they plant (%)", split or "–", f"plant in {pct(tp.get('plant_rate', float('nan')))} of rounds",
                      delta_color="off")
        else:
            rt = tp.get("retake_win", {})
            weakest = min(rt.items(), key=lambda kv: kv[1][0] / kv[1][1]) if rt else None
            k4.metric("Their weakest retake", f"{weakest[0]}: {weakest[1][0]}/{weakest[1][1]}" if weakest else "–",
                      "rounds won after a plant there", delta_color="off")

        reads = rank_reads(build_reads(m, ut), carry)
        st.markdown("#### The read")
        if not reads:
            st.success("Nothing here stands out from the league. Play your default and save the timeout for your own call.")
        for i, r in enumerate(reads[:4], 1):
            st.markdown(
                f"<div class='read'><h4>{i}. {r.headline}</h4><div class='ev'>{r.evidence}</div>"
                f"<div class='ct'>→ {r.counter}</div>{conf_chip(r.confidence)}{trust_chip(r.kind)}</div>",
                unsafe_allow_html=True)
        if len(reads) > 4:
            with st.expander(f"{len(reads) - 4} more reads"):
                for r in reads[4:]:
                    st.markdown(f"**{r.headline}**: {r.evidence}. → {r.counter}")

        stats = [("Win this round", pct(tp["win"])), ("Operator", pct(tp["op_rate"]) + (f" ({holder})" if holder else "")),
                 ("First duel won", pct(tp["fk_won"])), ("Rounds", str(tp["n"]))]
        card = timeout_card_html(team_name, m.situation.label(), tp["n"], m.widened, stats, reads[:4], carry)
        st.download_button("Download printable card (HTML)", card, file_name=f"timeout-card-{team_name}-{mp}.html",
                           mime="text/html")

# ------------------------------------------------------------------ Situation matrix

with tab_matrix:
    st.caption("Every situation at once, for match prep. Cells compare this team with the league in the same situation. "
               "Rows with fewer than 4 rounds are hidden.")
    mside = st.segmented_control("Side", ["Attack", "Defense"], default="Attack", key="matrix_side")
    mside = "defender" if mside == "Defense" else "attacker"
    split_by = st.segmented_control("Split by", ["Buy", "Buy + momentum"], default="Buy", key="matrix_by")
    by = ("buy",) if split_by != "Buy + momentum" else ("buy", "momentum")
    mx = situation_matrix(df, team_id, mp, mside, since_s, by=by)
    if mx.empty:
        st.warning("Not enough rounds in the window.")
    else:
        pct_cols = [c for c in mx.columns if c.endswith("%")]
        st.dataframe(mx, hide_index=True, width="stretch", column_config={
            c: st.column_config.NumberColumn(format="percent") for c in pct_cols})

# ------------------------------------------------------------------ Map

with tab_map:
    st.caption("Opening duels (green: they got the first kill, red: they died first) and plants, for the "
               "situation on the Timeout Card. Positions are their own player's position at the first kill. "
               "Map drawn from callout points, not game art.")
    if tp.get("n"):
        st.plotly_chart(situation_map(m.team, maps.get(mp), side, f"{team_name} · {m.situation.label()}"),
                        width="stretch")
        zones = m.team.loc[m.team["fk_known"], "fk_zone"].value_counts().head(8)
        league_z = m.league.loc[m.league["fk_known"], "fk_zone"].value_counts(normalize=True)
        st.dataframe(pd.DataFrame({
            "Opening duel zone": zones.index, "Rounds": zones.values,
            "Share": (zones / zones.sum()).map(pct).values,
            "League share": [pct(league_z.get(z, 0)) for z in zones.index],
        }), hide_index=True)

# ------------------------------------------------------------------ Opening utility

with tab_util:
    st.caption(f"Abilities cast in the first {OPENING_UTILITY_SECONDS} s after the buy phase, by cast position "
               "(where the player stood). Share = rounds with that cast out of the rounds they had that agent. "
               "League = other teams' players on the same agent, map and side.")
    usit = Situation(team_id, mp, side, since=since_s)
    um = match_situation(df, usit)
    team_u = opening_utility(um.team, ut)
    if team_u.empty:
        st.warning("No opening utility recorded in this window.")
    else:
        league_u = opening_utility(um.league, ut)
        lk = {(r.agent, r.ability, r.zone): r.share for r in league_u.itertuples()}
        team_u["league"] = [lk.get((r.agent, r.ability, r.zone), 0.0) for r in team_u.itertuples()]
        team_u["lift"] = team_u["share"] - team_u["league"]
        show = team_u[team_u["agent_rounds"] >= 5].sort_values("lift", ascending=False).head(25)
        st.dataframe(
            show.assign(agent=show["agent"].str.title(), ability=show["ability"].str.replace("-", " "))
                .rename(columns={"agent": "Agent", "ability": "Ability", "zone": "Cast from", "rounds": "Rounds",
                                 "agent_rounds": "Agent rounds", "share": "Share", "league": "League", "lift": "Lift"}),
            hide_index=True, width="stretch",
            column_config={c: st.column_config.NumberColumn(format="percent") for c in ("Share", "League", "Lift")},
        )
        st.markdown(f"Opening-utility reads have the best next-match record of any read type "
                    f"({trust_label(carryover_for('utility', carry))}).")
        agents = sorted(team_u["agent"].unique())
        pick = st.multiselect("Show on map", agents, default=agents[:1], format_func=str.title)
        keys = um.team[["series_id", "game_id", "round", "team_id"]]
        casts = ut[ut["agent"].isin(pick)].merge(keys, on=["series_id", "game_id", "round", "team_id"])
        st.plotly_chart(utility_map(casts, maps.get(mp), f"{team_name} opening utility · {usit.label()}"),
                        width="stretch")

# ------------------------------------------------------------------ Trust

with tab_trust:
    st.markdown("""
Most scouting tools show what a team did. **TIMEOUT also checks whether that kind of habit is still there in the
next match.** For every team, map and series in the corpus, we flag the habits this app would show using only the
previous 180 days, then look at the next series in the same situation.

*Carryover* is the share of the edge over the league that survives. 100% means the habit repeated exactly; 0% means
the team played like the league average.
""")
    if not carry:
        st.warning("Backtest results not found. Run `uv run python build_cache.py` without `--skip-backtest`.")
    else:
        st.plotly_chart(trust_chart(carry, KIND_LABELS), width="stretch")
        table = pd.DataFrame([
            {"Read type": KIND_LABELS.get(k, k), "Flags tested": v["flags"], "Next-series rounds": v["rounds"],
             "Last 180 days": v["history"], "Next series": v["next"], "League": v["league"],
             "Carryover": v["carryover"], "Verdict": trust_label(v["carryover"])}
            for k, v in sorted(carry.items(), key=lambda kv: -(kv[1].get("carryover") or 0))
        ])
        st.dataframe(table, hide_index=True, width="stretch", column_config={
            c: st.column_config.NumberColumn(format="percent") for c in ("Last 180 days", "Next series", "League", "Carryover")})
        st.markdown("""
**What this means for a coach**

- **Opening utility and Operator habits hold up.** Plan lineups and Op counters around them.
- **Site choice and first-duel spots mostly don't.** Teams vary them between matches, so treat them as tendencies to
  check early in the map, not as a game plan. The card ranks reads by this track record.
""")
        pr = bt.get("predictors", {})
        if pr:
            with st.expander("Sanity check: predicting the plant site and the Op buy"):
                st.write(pr)
