"""C9 TIMEOUT: the 30-second opponent read for a tactical timeout.

    uv run streamlit run app.py
"""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from c9_timeout import ui
from c9_timeout.analysis import (
    Situation, build_reads, carryover_for, match_situation, opening_utility, pct, profile, rank_reads, routes,
    situation_matrix,
)
from c9_timeout.backtest import KIND_LABELS, load_backtest, trust_label
from c9_timeout.config import (
    BUILD_INFO_FILE, BUY_ORDER, CALLOUTS_FILE, CLOUD9_TEAM_NAMES, DATA_DIR, MOMENTUM_ORDER, OPENING_UTILITY_SECONDS,
    ROUNDS_FILE, UTILITY_FILE,
)
from c9_timeout.mapdata import load_maps
from c9_timeout.plots import round_timeline, tactical_map, trust_chart, utility_map
from c9_timeout.report import timeout_card_html

st.set_page_config(page_title="C9 TIMEOUT", page_icon="🕐", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)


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
    help_text = "Teams Cloud9 has played are listed first, the ones with the most data on top."
team_id = st.sidebar.selectbox("Team", options, format_func=lambda t: label_of.get(t, t), help=help_text)
team_name = teams.set_index("team_id").loc[team_id, "name"]
team_rows = df[df["team_id"] == team_id]

map_counts = team_rows.groupby("map")["game_id"].nunique().sort_values(ascending=False)
mp = st.sidebar.selectbox("Map", map_counts.index.tolist(),
                          format_func=lambda m: f"{m.title()}  ·  {map_counts[m]} maps played")
info = maps.get(mp)

last_day = pd.to_datetime(team_rows["date"].max())
first_day = pd.to_datetime(team_rows["date"].min())
default_since = max(first_day, last_day - pd.Timedelta(days=180))
since = st.sidebar.date_input("Use matches since", value=default_since.date(), min_value=first_day.date(),
                              max_value=last_day.date(),
                              help="Default: the 180 days before their latest match, to follow the current roster.")
since_s = since.isoformat()
window_rows = team_rows[(team_rows["map"] == mp) & (team_rows["date"] >= since_s)]
art = st.sidebar.toggle("Game map art", value=True,
                        help="Minimap and splash images from valorant-api.com (Riot Games assets, fan-use policy). "
                             "Turn off for the callout-only board.")

with st.sidebar.expander("Data"):
    binfo = json.loads(BUILD_INFO_FILE.read_text()) if BUILD_INFO_FILE.exists() else {}
    st.caption(f"{binfo.get('series_with_rounds', '?')} series · {binfo.get('team_rounds', 0):,} team-rounds · "
               f"{binfo.get('teams', '?')} teams · {len(ut):,} opening casts. Match data provided by GRID. "
               "Callouts and map art from valorant-api.com. VALORANT © Riot Games.")

# For an opponent, lower numbers are good news for us; for self-scout, the opposite.
self_scout = mode == "Self-scout Cloud9"

# ------------------------------------------------------------------ hero

games = window_rows.sort_values("round").groupby("game_id").tail(1)
map_wins = int(games["won"].sum())
chips = [f"{len(games)} maps in window", f"Map record {map_wins}–{len(games) - map_wins}",
         f"{len(window_rows)} team-rounds", f"Last match {last_day.date()}"]
st.markdown(ui.hero(team_name, mp.title(), info, chips,
                    "SELF-SCOUT · CLOUD9" if self_scout else "OPPONENT SCOUTING REPORT", art=art),
            unsafe_allow_html=True)

tab_card, tab_map, tab_replay, tab_util, tab_matrix, tab_trust = st.tabs(
    ["Timeout card", "Tactical map", "Round replay", "Opening utility", "Situation matrix", "Can I trust this?"])


def trust_chip(kind: str) -> tuple[str, str]:
    c = carryover_for(kind, carry)
    label = trust_label(c)
    cls = {"Holds up": "good", "Partly holds up": "mid", "Rarely holds up": "bad"}.get(label, "")
    tip = f" · {c:.0%} of the edge repeats" if c is not None else ""
    return f"<span class='chip {cls}'>Next match: {label}{tip}</span>", label


def conf_chip(conf: str) -> str:
    cls = {"High": "good", "Medium": "mid", "Low": "bad"}[conf]
    return f"<span class='chip {cls}'>Sample: {conf}</span>"


# ------------------------------------------------------------------ Timeout card

with tab_card:
    c1, c2, c3, c4, c5, c6 = st.columns([1.15, .8, .8, .8, 1.2, 1.4])
    side_label = c1.segmented_control("They are on", ["Attack", "Defense"], default="Attack")
    side = "attacker" if side_label != "Defense" else "defender"
    rnd = c2.number_input("Round", 1, 40, 8)
    their_score = c3.number_input(f"{team_name[:14]}", 0, 30, 3)
    our_score = c4.number_input("Us", 0, 30, 4)
    if rnd in (1, 13):
        buy, momentum = "Pistol", "Half start"
        c5.markdown("**Pistol round**")
        c6.markdown("**Half start**")
    else:
        buy = c5.selectbox("Their buy", [b for b in BUY_ORDER if b != "Pistol"] + ["Any"], index=3,
                           help="Team loadout after the buy phase. Eco < 5k, semi-eco < 10k, force < 20k, full ≥ 20k.")
        buy = None if buy == "Any" else buy
        momentum = c6.selectbox("Their last rounds", [m for m in MOMENTUM_ORDER if m != "Half start"] + ["Any"],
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
            st.caption(f"{tp['n']} matching rounds · {m.situation.label()} · league: {lp.get('n', 0):,} rounds")

        holder = next(iter(tp.get("op_holders", {})), "")
        if side == "attacker":
            split = " ".join(f"{k}{round(100 * v)}" for k, v in sorted(tp.get("site_share", {}).items()))
            last_tile = ui.tile("Where they plant %", split or "–",
                                sub=f"Plant in {pct(tp.get('plant_rate', float('nan')))} of rounds · "
                                    f"median {tp.get('plant_time', float('nan')):.0f}s", delay=.24)
        else:
            rt_ = tp.get("retake_win", {})
            weak = min(rt_.items(), key=lambda kv: kv[1][0] / kv[1][1]) if rt_ else None
            last_tile = ui.tile("Weakest retake", f"{weak[0]} {weak[1][0]}/{weak[1][1]}" if weak else "–",
                                sub="rounds won after a plant there", delay=.24)
        st.markdown(ui.tiles([
            ui.tile("They win this round", pct(tp["win"]), tp["win"], lp.get("win"), delay=0),
            ui.tile("Operator chance", pct(tp["op_rate"]), tp["op_rate"], lp.get("op_rate"),
                    sub=f"Usual holder: {holder}" if holder else "No regular holder", delay=.08),
            ui.tile("First duel won", pct(tp["fk_won"]), tp["fk_won"], lp.get("fk_won"),
                    sub=f"Median first kill at {tp.get('fk_time', 0):.0f}s", delay=.16),
            last_tile,
        ]), unsafe_allow_html=True)

        reads = rank_reads(build_reads(m, ut), carry)
        st.markdown(ui.section("The read"), unsafe_allow_html=True)
        if not reads:
            st.success("Nothing here stands out from the league. Play your default and save the timeout for your own call.")
        for i, r in enumerate(reads[:4], 1):
            chip, label = trust_chip(r.kind)
            st.markdown(ui.read_card(i, r.kind, r.headline, r.evidence, r.counter,
                                     conf_chip(r.confidence) + chip, label), unsafe_allow_html=True)
        if len(reads) > 4:
            with st.expander(f"{len(reads) - 4} more reads"):
                for r in reads[4:]:
                    st.markdown(f"**{r.headline}**: {r.evidence}. Counter: {r.counter}")

        stats = [("Win this round", pct(tp["win"])), ("Operator", pct(tp["op_rate"]) + (f" ({holder})" if holder else "")),
                 ("First duel won", pct(tp["fk_won"])), ("Rounds", str(tp["n"]))]
        card = timeout_card_html(team_name, m.situation.label(), tp["n"], m.widened, stats, reads[:4], carry)
        st.download_button("Download printable card (HTML)", card, file_name=f"timeout-card-{team_name}-{mp}.html",
                           mime="text/html")

# Rounds and opening utility for the situation on the card, shared by the map tabs.
sit_rows = m.team if tp.get("n") else m.team.iloc[0:0]
sit_keys = sit_rows[["series_id", "game_id", "round", "team_id"]]
sit_casts = ut.merge(sit_keys, on=["series_id", "game_id", "round", "team_id"])

# ------------------------------------------------------------------ Tactical map

with tab_map:
    st.caption("Same situation as the Timeout card. Heat shows where things happen most. Routes are the most common "
               "moves of one player between callouts in the first 40 s, from the time order of their utility casts "
               "and opening duels (the feed has no continuous movement). Hover for details; drag to pan, scroll to zoom.")
    a, b, c, d = st.columns([2.2, 1, 1, 1])
    heat = a.segmented_control("Heat layer", ["Opening duels", "Opening utility", "Plants", "Off"],
                               default="Opening duels")
    show_routes = b.toggle("Routes", value=True)
    show_points = c.toggle("Duels & plants", value=True)
    labels = d.toggle("Callouts", value=not art)
    if not tp.get("n"):
        st.warning("No rounds in this situation.")
    else:
        rt = routes(sit_rows, ut)
        left, right = st.columns([3.2, 1])
        with left:
            st.plotly_chart(tactical_map(sit_rows, sit_casts, rt, info, side, f"{team_name} · {m.situation.label()}",
                                         heat or "Off", show_routes, show_points, labels, art),
                            width="stretch", config={"scrollZoom": True, "displaylogo": False})
        with right:
            st.markdown(ui.section("Top routes"), unsafe_allow_html=True)
            if rt.empty:
                st.caption("Not enough tracked moves.")
            for r in rt.head(8).to_dict("records"):
                st.markdown(f"**{r['from']} › {r['to']}**  \n{r['rounds']} rounds · {r['share']:.0%} · "
                            f"~{r['t']:.0f}s")
            st.markdown(ui.section("Opening duels"), unsafe_allow_html=True)
            zones = sit_rows.loc[sit_rows["fk_known"], "fk_zone"].value_counts().head(6)
            league_z = m.league.loc[m.league["fk_known"], "fk_zone"].value_counts(normalize=True)
            for z, k in zones.items():
                st.markdown(f"**{z}**  \n{k} rounds · {k / zones.sum():.0%} (league {league_z.get(z, 0):.0%})")

# ------------------------------------------------------------------ Round replay

with tab_replay:
    st.caption("All matching rounds replayed together, 5 seconds at a time. Blue: utility cast in that window "
               "(faded: the previous 10 s). X: opening duel, green if they won it, red if they lost it. Press Play.")
    if tp.get("n"):
        st.markdown(ui.section(f"{team_name} · {m.situation.label()}"), unsafe_allow_html=True)
        st.plotly_chart(round_timeline(sit_rows, sit_casts, info, "", art=art),
                        width="stretch", config={"displaylogo": False})

# ------------------------------------------------------------------ Opening utility

with tab_util:
    st.caption(f"Abilities cast in the first {OPENING_UTILITY_SECONDS} s after the buy phase, by cast position "
               "(where the player stood). Share = rounds with that cast out of the rounds they had that agent. "
               "League = other teams' players on the same agent, map and side. Uses all buy types on this side.")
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
        agents = sorted(team_u["agent"].unique())
        left, right = st.columns([1.6, 2])
        with left:
            show = team_u[team_u["agent_rounds"] >= 5].sort_values("lift", ascending=False).head(25)
            st.dataframe(
                show.assign(agent=show["agent"].str.title(), ability=show["ability"].str.replace("-", " "))
                    [["agent", "ability", "zone", "rounds", "agent_rounds", "share", "league", "lift"]]
                    .rename(columns={"agent": "Agent", "ability": "Ability", "zone": "Cast from", "rounds": "Rounds",
                                     "agent_rounds": "Of", "share": "Share", "league": "League", "lift": "Lift"}),
                hide_index=True, width="stretch", height=640,
                column_config={c: st.column_config.NumberColumn(format="percent") for c in ("Share", "League", "Lift")},
            )
        with right:
            pick = st.multiselect("Agents on the map", agents, default=agents[:2], format_func=str.title)
            keys = um.team[["series_id", "game_id", "round", "team_id"]]
            casts = ut[ut["agent"].isin(pick)].merge(keys, on=["series_id", "game_id", "round", "team_id"])
            st.plotly_chart(utility_map(casts, info, f"Opening utility · {usit.label()}", art=art),
                            width="stretch", config={"scrollZoom": True, "displaylogo": False})
        st.caption(f"Opening-utility reads have the best next-match record of any read type "
                   f"({trust_label(carryover_for('utility', carry))}).")

# ------------------------------------------------------------------ Situation matrix

with tab_matrix:
    st.caption("Every situation at once, for match prep. Team numbers next to the league in the same situation. "
               "Rows with fewer than 4 rounds are hidden.")
    a, b = st.columns(2)
    mside = a.segmented_control("Side", ["Attack", "Defense"], default="Attack", key="matrix_side")
    mside = "defender" if mside == "Defense" else "attacker"
    split_by = b.segmented_control("Split by", ["Buy", "Buy + momentum"], default="Buy", key="matrix_by")
    by = ("buy",) if split_by != "Buy + momentum" else ("buy", "momentum")
    mx = situation_matrix(df, team_id, mp, mside, since_s, by=by)
    if mx.empty:
        st.warning("Not enough rounds in the window.")
    else:
        pct_cols = [c for c in mx.columns if c.endswith("%")]
        st.dataframe(mx, hide_index=True, width="stretch", column_config={
            c: st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1) for c in pct_cols})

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
