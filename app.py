"""C9 TIMEOUT: the 30-second opponent read for a tactical timeout.

    uv run streamlit run app.py
"""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from c9_timeout import ui
from c9_timeout.i18n import LANGS, kind_label, t, val
from c9_timeout.analysis import (
    Situation, build_reads, carryover_for, match_situation, opening_utility, pct, profile, rank_reads, routes,
    situation_matrix,
)
from c9_timeout.backtest import load_backtest, trust_key, trust_label
from c9_timeout.config import (
    BUILD_INFO_FILE, BUY_ORDER, CALLOUTS_FILE, RIOT_NOTICE, CLOUD9_TEAM_NAMES, DATA_DIR, MOMENTUM_ORDER, OPENING_UTILITY_SECONDS,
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
lang = st.sidebar.segmented_control("Idioma · Language", list(LANGS), format_func=LANGS.get,
                                    default=st.query_params.get("lang", "en"), key="lang") or "en"
st.query_params["lang"] = lang
st.sidebar.caption(t(lang, "tagline"))

c9_ids = set(teams.loc[teams["name"].isin(CLOUD9_TEAM_NAMES), "team_id"])
# Cloud9's opponents first, the ones with the most data in front (better default for a demo).
c9_opp_ids = set(df.loc[df["team_id"].isin(c9_ids), "opp_id"])
c9_opp = teams[teams["team_id"].isin(c9_opp_ids)].sort_values("series", ascending=False)["team_id"].tolist()
ordered = c9_opp + [t for t in teams.sort_values("last_date", ascending=False)["team_id"] if t not in c9_opp]
label_of = {r.team_id: f"{r.name}  ·  {r.series} {t(lang, 'series')}" for r in teams.itertuples()}

mode = st.sidebar.segmented_control(t(lang, "mode"), ["scout", "self"], default="scout", key="mode",
                                    format_func=lambda k: t(lang, "mode_" + k)) or "scout"
self_scout = mode == "self"
if self_scout:
    options = [x for x in ordered if x in c9_ids]
    help_text = t(lang, "help_self")
else:
    options = [x for x in ordered if x not in c9_ids]
    help_text = t(lang, "help_scout")
team_id = st.sidebar.selectbox(t(lang, "team"), options, format_func=lambda x: label_of.get(x, x), help=help_text)
team_name = teams.set_index("team_id").loc[team_id, "name"]
team_rows = df[df["team_id"] == team_id]

map_counts = team_rows.groupby("map")["game_id"].nunique().sort_values(ascending=False)
mp = st.sidebar.selectbox(t(lang, "map"), map_counts.index.tolist(),
                          format_func=lambda x: f"{x.title()}  ·  {map_counts[x]} {t(lang, 'maps_played')}")
info = maps.get(mp)

last_day = pd.to_datetime(team_rows["date"].max())
first_day = pd.to_datetime(team_rows["date"].min())
default_since = max(first_day, last_day - pd.Timedelta(days=180))
since = st.sidebar.date_input(t(lang, "since"), value=default_since.date(), min_value=first_day.date(),
                              max_value=last_day.date(), help=t(lang, "since_help"))
since_s = since.isoformat()
window_rows = team_rows[(team_rows["map"] == mp) & (team_rows["date"] >= since_s)]
art = st.sidebar.toggle(t(lang, "art"), value=True, help=t(lang, "art_help"))

with st.sidebar.expander(t(lang, "data")):
    binfo = json.loads(BUILD_INFO_FILE.read_text()) if BUILD_INFO_FILE.exists() else {}
    st.caption(t(lang, "data_caption", series=binfo.get("series_with_rounds", "?"), rounds=binfo.get("team_rounds", 0),
                 teams=binfo.get("teams", "?"), casts=len(ut)))

st.sidebar.caption(RIOT_NOTICE)

# ------------------------------------------------------------------ hero

games = window_rows.sort_values("round").groupby("game_id").tail(1)
map_wins = int(games["won"].sum())
chips = [t(lang, "chip_maps", n=len(games)), t(lang, "chip_record", w=map_wins, l=len(games) - map_wins),
         t(lang, "chip_rounds", n=len(window_rows)), t(lang, "chip_last", d=last_day.date())]
st.markdown(ui.hero(team_name, mp.title(), info, chips, t(lang, "kick_self" if self_scout else "kick_scout"), art=art),
            unsafe_allow_html=True)

tab_card, tab_map, tab_replay, tab_util, tab_matrix, tab_trust = st.tabs(
    [t(lang, k) for k in ("tab_card", "tab_map", "tab_replay", "tab_util", "tab_matrix", "tab_trust")])


def trust_chip(kind: str) -> tuple[str, str]:
    c = carryover_for(kind, carry)
    key = trust_key(c)
    cls = {"holds": "good", "partly": "mid", "rarely": "bad"}.get(key, "")
    tip = t(lang, "repeats", c=c) if c is not None else ""
    return f"<span class='chip {cls}'>{t(lang, 'next_match', l=trust_label(c, lang))}{tip}</span>", key


def conf_chip(conf: str) -> str:
    cls = {"High": "good", "Medium": "mid", "Low": "bad"}[conf]
    return f"<span class='chip {cls}'>{t(lang, 'sample', c=t(lang, 'conf_' + conf))}</span>"


# ------------------------------------------------------------------ Timeout card

with tab_card:
    c1, c2, c3, c4, c5, c6 = st.columns([1.15, .8, .8, .8, 1.2, 1.4])
    side = c1.segmented_control(t(lang, "they_are_on"), ["attacker", "defender"], default="attacker", key="side",
                                format_func=lambda k: t(lang, "attack" if k == "attacker" else "defense")) or "attacker"
    rnd = c2.number_input(t(lang, "round"), 1, 40, 8)
    their_score = c3.number_input(f"{team_name[:14]}", 0, 30, 3)
    our_score = c4.number_input(t(lang, "us"), 0, 30, 4)
    if rnd in (1, 13):
        buy, momentum = "Pistol", "Half start"
        c5.markdown(f"**{t(lang, 'pistol_round')}**")
        c6.markdown(f"**{t(lang, 'half_start')}**")
    else:
        buy = c5.selectbox(t(lang, "their_buy"), [b for b in BUY_ORDER if b != "Pistol"] + ["Any"], index=3,
                           help=t(lang, "buy_help"), format_func=lambda v: val(lang, v))
        buy = None if buy == "Any" else buy
        momentum = c6.selectbox(t(lang, "their_last"), [x for x in MOMENTUM_ORDER if x != "Half start"] + ["Any"],
                                index=4, format_func=lambda v: val(lang, v))
        momentum = None if momentum == "Any" else momentum
    pressure = "Overtime" if rnd > 24 else ("Map point" if 12 in (their_score, our_score) else None)

    s = Situation(team_id, mp, side, buy=buy, momentum=momentum, pressure=pressure, since=since_s)
    m = match_situation(df, s)
    tp, lp = profile(m.team, side), profile(m.league, side)

    if not tp.get("n"):
        st.warning(t(lang, "no_rounds"))
    else:
        sit_label = m.situation.label(lang)
        if m.widened:
            st.info(t(lang, "widened", what=", ".join(val(lang, w) for w in m.widened), n=tp["n"], label=sit_label))
        else:
            st.caption(t(lang, "matching", n=tp["n"], label=sit_label, ln=lp.get("n", 0)))

        holder = next(iter(tp.get("op_holders", {})), "")
        if side == "attacker":
            split = " ".join(f"{k}{round(100 * v)}" for k, v in sorted(tp.get("site_share", {}).items()))
            last_tile = ui.tile(t(lang, "t_plant"), split or "–",
                                sub=t(lang, "t_plant_sub", p=pct(tp.get("plant_rate", float("nan"))),
                                      t=tp.get("plant_time", float("nan"))), delay=.24, lang=lang)
        else:
            rt_ = tp.get("retake_win", {})
            weak = min(rt_.items(), key=lambda kv: kv[1][0] / kv[1][1]) if rt_ else None
            last_tile = ui.tile(t(lang, "t_retake"), f"{weak[0]} {weak[1][0]}/{weak[1][1]}" if weak else "–",
                                sub=t(lang, "t_retake_sub"), delay=.24, lang=lang)
        st.markdown(ui.tiles([
            ui.tile(t(lang, "t_win"), pct(tp["win"]), tp["win"], lp.get("win"), delay=0, lang=lang),
            ui.tile(t(lang, "t_op"), pct(tp["op_rate"]), tp["op_rate"], lp.get("op_rate"),
                    sub=t(lang, "t_holder", h=holder) if holder else t(lang, "t_noholder"), delay=.08, lang=lang),
            ui.tile(t(lang, "t_fk"), pct(tp["fk_won"]), tp["fk_won"], lp.get("fk_won"),
                    sub=t(lang, "t_fk_sub", t=tp.get("fk_time", 0)), delay=.16, lang=lang),
            last_tile,
        ]), unsafe_allow_html=True)

        reads = rank_reads(build_reads(m, ut), carry)
        st.markdown(ui.section(t(lang, "the_read")), unsafe_allow_html=True)
        if not reads:
            st.success(t(lang, "nothing"))
        for i, rd in enumerate(reads[:4], 1):
            chip, key = trust_chip(rd.kind)
            h, e, c = rd.text(lang)
            st.markdown(ui.read_card(i, rd.kind, h, e, c, conf_chip(rd.confidence) + chip, key, lang=lang),
                        unsafe_allow_html=True)
        if len(reads) > 4:
            with st.expander(t(lang, "more_reads", n=len(reads) - 4)):
                for rd in reads[4:]:
                    h, e, c = rd.text(lang)
                    st.markdown(f"**{h}**: {e}. {t(lang, 'counter_word')}: {c}")

        stats = [(t(lang, "t_win"), pct(tp["win"])),
                 ("Operator", pct(tp["op_rate"]) + (f" ({holder})" if holder else "")),
                 (t(lang, "t_fk"), pct(tp["fk_won"])), (t(lang, "r_rounds"), str(tp["n"]))]
        card = timeout_card_html(team_name, sit_label, tp["n"], [val(lang, w) for w in m.widened], stats, reads[:4],
                                 carry, lang=lang)
        st.download_button(t(lang, "download"), card, file_name=f"timeout-card-{team_name}-{mp}.html",
                           mime="text/html")

# Rounds and opening utility for the situation on the card, shared by the map tabs.
sit_rows = m.team if tp.get("n") else m.team.iloc[0:0]
sit_keys = sit_rows[["series_id", "game_id", "round", "team_id"]]
sit_casts = ut.merge(sit_keys, on=["series_id", "game_id", "round", "team_id"])

# ------------------------------------------------------------------ Tactical map

with tab_map:
    st.caption(t(lang, "map_caption"))
    a, b, c, d = st.columns([2.2, 1, 1, 1])
    heat_keys = {"Opening duels": "heat_duels", "Opening utility": "heat_util", "Plants": "heat_plants",
                 "Off": "heat_off"}
    heat = a.segmented_control(t(lang, "heat_layer"), list(heat_keys), default="Opening duels", key="heat",
                               format_func=lambda k: t(lang, heat_keys[k]))
    show_routes = b.toggle(t(lang, "routes"), value=True)
    show_points = c.toggle(t(lang, "duels_plants"), value=True)
    labels = d.toggle(t(lang, "callouts"), value=not art)
    if not tp.get("n"):
        st.warning(t(lang, "no_situation"))
    else:
        rt = routes(sit_rows, ut)
        left, right = st.columns([3.2, 1])
        with left:
            st.plotly_chart(tactical_map(sit_rows, sit_casts, rt, info, side, f"{team_name} · {sit_label}",
                                         heat or "Off", show_routes, show_points, labels, art, lang=lang),
                            width="stretch", config={"scrollZoom": True, "displaylogo": False})
        with right:
            st.markdown(ui.section(t(lang, "top_routes")), unsafe_allow_html=True)
            if rt.empty:
                st.caption(t(lang, "few_moves"))
            for rr in rt.head(8).to_dict("records"):
                st.markdown(f"**{rr['from']} › {rr['to']}**  \n"
                            + t(lang, "route_line", r=rr["rounds"], s=rr["share"], t=rr["t"]))
            st.markdown(ui.section(t(lang, "opening_duels")), unsafe_allow_html=True)
            zones = sit_rows.loc[sit_rows["fk_known"], "fk_zone"].value_counts().head(6)
            league_z = m.league.loc[m.league["fk_known"], "fk_zone"].value_counts(normalize=True)
            for z, k in zones.items():
                st.markdown(f"**{z}**  \n" + t(lang, "duel_line", k=k, s=k / zones.sum(), l=league_z.get(z, 0)))

# ------------------------------------------------------------------ Round replay

with tab_replay:
    st.caption(t(lang, "replay_caption"))
    if tp.get("n"):
        st.markdown(ui.section(f"{team_name} · {sit_label}"), unsafe_allow_html=True)
        st.plotly_chart(round_timeline(sit_rows, sit_casts, info, "", art=art, lang=lang),
                        width="stretch", config={"displaylogo": False})

# ------------------------------------------------------------------ Opening utility

with tab_util:
    st.caption(t(lang, "util_caption", s=OPENING_UTILITY_SECONDS))
    usit = Situation(team_id, mp, side, since=since_s)
    um = match_situation(df, usit)
    team_u = opening_utility(um.team, ut)
    if team_u.empty:
        st.warning(t(lang, "no_util"))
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
                    .rename(columns={"agent": t(lang, "col_agent"), "ability": t(lang, "col_ability"),
                                     "zone": t(lang, "col_from"), "rounds": t(lang, "col_rounds"),
                                     "agent_rounds": t(lang, "col_of"), "share": t(lang, "col_share"),
                                     "league": t(lang, "col_league"), "lift": t(lang, "col_lift")}),
                hide_index=True, width="stretch", height=640,
                column_config={t(lang, c): st.column_config.NumberColumn(format="percent")
                               for c in ("col_share", "col_league", "col_lift")},
            )
        with right:
            pick = st.multiselect(t(lang, "agents_on_map"), agents, default=agents[:2], format_func=str.title)
            keys = um.team[["series_id", "game_id", "round", "team_id"]]
            casts = ut[ut["agent"].isin(pick)].merge(keys, on=["series_id", "game_id", "round", "team_id"])
            st.plotly_chart(utility_map(casts, info, t(lang, "util_title", label=usit.label(lang)), art=art),
                            width="stretch", config={"scrollZoom": True, "displaylogo": False})
        st.caption(t(lang, "util_note", l=trust_label(carryover_for("utility", carry), lang)))

# ------------------------------------------------------------------ Situation matrix

with tab_matrix:
    st.caption(t(lang, "matrix_caption"))
    a, b = st.columns(2)
    mside = a.segmented_control(t(lang, "side"), ["attacker", "defender"], default="attacker", key="matrix_side",
                                format_func=lambda k: t(lang, "attack" if k == "attacker" else "defense")) or "attacker"
    split_by = b.segmented_control(t(lang, "split_by"), ["buy", "buy_mom"], default="buy", key="matrix_by",
                                   format_func=lambda k: t(lang, "by_" + k))
    by = ("buy", "momentum") if split_by == "buy_mom" else ("buy",)
    mx = situation_matrix(df, team_id, mp, mside, since_s, by=by)
    if mx.empty:
        st.warning(t(lang, "not_enough"))
    else:
        for col in by:
            mx[col] = mx[col].astype(str).map(lambda v: val(lang, v))
        names = {"buy": "m_buy", "momentum": "m_momentum", "Rounds": "m_rounds", "Win %": "m_win",
                 "League win %": "m_lwin", "Op %": "m_op", "League Op %": "m_lop", "First kill %": "m_fk",
                 "Plant %": "m_plant", "Retake win %": "m_retake"}
        mx = mx.rename(columns={k: t(lang, v) for k, v in names.items()})
        pct_cols = [c for c in mx.columns if c.endswith("%")]
        st.dataframe(mx, hide_index=True, width="stretch", column_config={
            c: st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1) for c in pct_cols})

# ------------------------------------------------------------------ Trust

with tab_trust:
    st.markdown(t(lang, "trust_intro"))
    if not carry:
        st.warning(t(lang, "no_backtest"))
    else:
        st.plotly_chart(trust_chart(carry, {k: kind_label(lang, k) for k in carry}, lang=lang), width="stretch")
        table = pd.DataFrame([
            {t(lang, "c_type"): kind_label(lang, k), t(lang, "c_flags"): v["flags"],
             t(lang, "c_next_rounds"): v["rounds"], t(lang, "c_hist"): v["history"], t(lang, "c_next"): v["next"],
             t(lang, "c_league"): v["league"], t(lang, "c_carry"): v["carryover"],
             t(lang, "c_verdict"): trust_label(v["carryover"], lang)}
            for k, v in sorted(carry.items(), key=lambda kv: -(kv[1].get("carryover") or 0))
        ])
        st.dataframe(table, hide_index=True, width="stretch", column_config={
            t(lang, c): st.column_config.NumberColumn(format="percent")
            for c in ("c_hist", "c_next", "c_league", "c_carry")})
        st.markdown(t(lang, "trust_meaning"))
        pr = bt.get("predictors", {})
        if pr:
            with st.expander(t(lang, "sanity")):
                st.write(pr)
