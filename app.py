"""C9 TIMEOUT: the 30-second opponent read for a tactical timeout.

    uv run streamlit run app.py

Runs on the local GRID cache when it exists (full version), otherwise on demo/bundle.json.gz
(hosted demo: aggregates only). Set C9_TIMEOUT_DEMO=1 to force the demo locally.
"""

from __future__ import annotations

import hmac
import json
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

SRC_PATH = str(Path(__file__).parent / "src")
if SRC_PATH in sys.path:
    sys.path.remove(SRC_PATH)
sys.path.insert(0, SRC_PATH)

from c9_timeout.analysis import Read, Situation, carryover_for, pct, rank_reads
from c9_timeout.backtest import load_backtest, trust_key, trust_label
from c9_timeout.config import (
    BUILD_INFO_FILE, BUY_ORDER, CALLOUTS_FILE, CLOUD9_TEAM_NAMES, DATA_DIR, MOMENTUM_ORDER, OPENING_UTILITY_SECONDS,
    RIOT_NOTICE, ROUNDS_FILE, UTILITY_FILE,
)
from c9_timeout.i18n import LANGS, kind_label, t, val
from c9_timeout.mapdata import MapInfo, download_callouts, load_maps
from c9_timeout.plots import operator_map, round_timeline, tactical_map, trust_chart, utility_map
from c9_timeout.report import timeout_card_html
from c9_timeout.source import BUNDLE_FILE, SOURCE_VERSION, DemoSource, LiveSource
from c9_timeout.ui import (
    CSS, change_text, copy_link_button, default_sample_scenario, evidence_label, hero, is_first_visit, read_card,
    section, tell_parts, tile, tiles,
)

st.set_page_config(page_title="C9 TIMEOUT", page_icon="🕐", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

FORCE_DEMO = os.environ.get("C9_TIMEOUT_DEMO") == "1"
LIVE = ROUNDS_FILE.exists() and UTILITY_FILE.exists() and not FORCE_DEMO


# ------------------------------------------------------------------ data


def _cache_key() -> str:
    """Change when code or data change, so a hot reload never keeps a stale source object."""
    files = (ROUNDS_FILE, UTILITY_FILE) if LIVE else (BUNDLE_FILE,)
    stamps = [(f.stat().st_mtime_ns, f.stat().st_size) for f in files if f.exists()]
    return f"{SOURCE_VERSION}|{'live' if LIVE else 'demo'}|{stamps}"


@st.cache_resource(show_spinner="Loading data ...")
def get_source(cache_key: str) -> LiveSource | DemoSource:
    if LIVE:
        return LiveSource(pd.read_parquet(ROUNDS_FILE), pd.read_parquet(UTILITY_FILE), get_maps())
    return DemoSource(BUNDLE_FILE)


@st.cache_resource
def get_maps() -> dict[str, MapInfo]:
    if not CALLOUTS_FILE.exists():
        try:
            download_callouts()
        except Exception:
            return {}
    return load_maps(str(CALLOUTS_FILE))


def setup_guide() -> None:
    st.title("C9 TIMEOUT")
    st.error("No data found: neither the local cache nor the demo bundle.")
    st.markdown(f"""
1. Clone the official GRID data **next to** this project (never inside it):
   ```
   git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../stl-hackathon-2026-grid-starter
   ```
   Expected at: `{DATA_DIR}` (or set `STL_DATA_DIR`).
2. Build the cache: `uv run python build_cache.py`
3. Reload this page.
""")
    st.stop()


if not LIVE and not BUNDLE_FILE.exists():
    setup_guide()

src = get_source(_cache_key())
bt = (src.backtest if src.demo else load_backtest()) or {}
carry = bt.get("carryover")
scenarios = DemoSource(BUNDLE_FILE).scenarios if BUNDLE_FILE.exists() else []
share_keys = ("mode", "team", "map", "side", "buy", "lang")
query_values = {key: st.query_params.get(key) for key in share_keys if st.query_params.get(key) is not None}
query_signature = tuple(sorted(query_values.items()))
read_url_state = ("_timeout_query_signature" not in st.session_state
                  or query_signature != st.session_state["_timeout_query_signature"])
first_visit = is_first_visit(query_values, st.session_state)

# ------------------------------------------------------------------ language and login

st.sidebar.markdown("<div class='brand'>C9 <span>TIMEOUT</span></div>", unsafe_allow_html=True)
query_lang = query_values.get("lang")
lang = st.sidebar.segmented_control("Idioma · Language", list(LANGS), format_func=LANGS.get,
                                    default=query_lang if query_lang in LANGS else "en", key="lang") or "en"


def demo_password() -> str | None:
    try:
        return st.secrets.get("DEMO_PASSWORD")
    except Exception:
        return os.environ.get("DEMO_PASSWORD")


if src.demo and demo_password() and not st.session_state.get("auth"):
    st.markdown("<div class='brand' style='font-size:3rem;margin-top:2rem'>C9 <span>TIMEOUT</span></div>",
                unsafe_allow_html=True)
    st.caption(t(lang, "login_hint"))
    with st.form("login"):
        pw = st.text_input(t(lang, "password"), type="password")
        if st.form_submit_button(t(lang, "login")):
            if hmac.compare_digest(pw.encode(), str(demo_password()).encode()):
                st.session_state["auth"] = True
                st.rerun()
            st.error(t(lang, "wrong_password"))
    st.stop()

st.sidebar.caption(t(lang, "tagline"))
if src.demo:
    st.sidebar.markdown(f"<span class='chip mid'>{t(lang, 'demo_badge')}</span>", unsafe_allow_html=True)

# ------------------------------------------------------------------ scenarios (set widget state, then rerun)

teams = src.teams()
name_of = dict(zip(teams["team_id"], teams["name"]))
c9_ids = set(teams.loc[teams["name"].isin(CLOUD9_TEAM_NAMES), "team_id"])


def apply_scenario(scenario_data: dict) -> None:
    st.session_state["mode"] = scenario_data["mode"]
    st.session_state["team"] = scenario_data["team_id"]
    st.session_state["map"] = scenario_data["map"]
    st.session_state["side"] = scenario_data["side"]
    st.session_state["round"] = 8
    st.session_state["buy"] = scenario_data["buy"]
    st.session_state["momentum"] = "Any"
    st.session_state["map_point"] = False
    st.session_state["started"] = True
    st.session_state["sample_case_banner"] = False


# Widget defaults live in session state, so scenarios can overwrite them without warnings.
for state_key, default_value in {"mode": "scout", "side": "attacker", "round": 8, "map_point": False,
                                "buy": "Full buy", "momentum": "Any"}.items():
    st.session_state.setdefault(state_key, default_value)
if read_url_state:
    requested_mode = query_values.get("mode")
    requested_team = query_values.get("team")
    if requested_mode in {"scout", "self"}:
        st.session_state["mode"] = requested_mode
    if requested_team in name_of:
        team_mode = "self" if requested_team in c9_ids else "scout"
        if requested_mode not in {"scout", "self"} or requested_mode != team_mode:
            st.session_state["mode"] = team_mode
        st.session_state["team"] = requested_team
    if query_values.get("side") in {"attacker", "defender"}:
        st.session_state["side"] = query_values["side"]
    requested_buy = query_values.get("buy")
    if requested_buy in set(BUY_ORDER) | {"Any"}:
        st.session_state["buy"] = requested_buy
        st.session_state["round"] = 1 if requested_buy == "Pistol" else 8
if first_visit:
    sample_case = default_sample_scenario(scenarios, name_of)
    if sample_case:
        apply_scenario(sample_case)
        st.session_state["sample_case_banner"] = True
        st.session_state["sample_case_team"] = sample_case["team_id"]
        st.session_state["sample_case_map"] = sample_case["map"]

# ------------------------------------------------------------------ sidebar: who and where

c9_opp = teams[teams["team_id"].isin(src.cloud9_opponents())].sort_values("series", ascending=False)["team_id"].tolist()
ordered = c9_opp + [x for x in teams.sort_values("last_date", ascending=False)["team_id"] if x not in c9_opp]
label_of = {team_row.team_id: f"{team_row.name}  ·  {team_row.series} {t(lang, 'series')}"
            for team_row in teams.itertuples()}

mode = st.sidebar.segmented_control(t(lang, "mode"), ["scout", "self"], key="mode",
                                    format_func=lambda mode_option: t(lang, "mode_" + mode_option)) or "scout"
self_scout = mode == "self"
options = [x for x in ordered if (x in c9_ids) == self_scout]
if st.session_state.get("team") not in options:
    st.session_state.pop("team", None)
team_id = st.sidebar.selectbox(t(lang, "team"), options, format_func=lambda x: label_of.get(x, x), key="team",
                               help=t(lang, "help_self" if self_scout else "help_scout"))
team_name = name_of[team_id]

map_counts = src.team_maps(team_id)
if read_url_state and query_values.get("map"):
    requested_map = next((name for name in map_counts.index
                          if name.casefold() == query_values["map"].casefold()), None)
    if requested_map:
        st.session_state["map"] = requested_map
    else:
        st.session_state.pop("map", None)
if st.session_state.get("map") not in map_counts.index:
    st.session_state.pop("map", None)
mp = st.sidebar.selectbox(t(lang, "map"), map_counts.index.tolist(), key="map",
                          format_func=lambda x: f"{x.title()}  ·  {map_counts[x]} {t(lang, 'maps_played')}")

win0 = src.window(team_id, mp)
if src.demo:
    since_s = win0["default_since"]
    st.sidebar.caption(t(lang, "since_fixed", d=since_s))
else:
    since = st.sidebar.date_input(t(lang, "since"), value=pd.to_datetime(win0["default_since"]).date(),
                                  min_value=pd.to_datetime(win0["first"]).date(),
                                  max_value=pd.to_datetime(win0["last"]).date(), help=t(lang, "since_help"))
    since_s = since.isoformat()
win = src.window(team_id, mp, since_s)
map_pool = src.map_pool(team_id, since_s)
with st.sidebar.expander(t(lang, "map_pool_title"), expanded=True):
    if map_pool is None:
        st.caption(t(lang, "map_pool_old_bundle"))
    elif not map_pool:
        st.caption(t(lang, "map_pool_empty"))
    else:
        for entry in map_pool:
            low_data = f" · ⚠ {t(lang, 'low_data')}" if entry["games"] < 3 else ""
            filled = round(10 * entry["win_rate"]) if entry["win_rate"] == entry["win_rate"] else 0
            st.caption(f"{entry['map'].title()} · {t(lang, 'map_pool_games', n=entry['games'])} · "
                       f"{t(lang, 'map_pool_win_rate', rate=pct(entry['win_rate']))}{low_data}  \n"
                       f"`{'█' * filled}{'░' * (10 - filled)}`")
with st.sidebar.expander(t(lang, "advanced")):
    compact = st.toggle(t(lang, "compact_mode"), value=False, help=t(lang, "compact_help"), key="compact")
info = src.map_info(mp)
if src.demo and info is None:
    info = get_maps().get(mp) or info
map_shape = src.map_shape(mp)

with st.sidebar.expander(t(lang, "data")):
    if src.demo:
        st.caption(t(lang, "demo_note", n=len(teams)))
    else:
        binfo = json.loads(BUILD_INFO_FILE.read_text()) if BUILD_INFO_FILE.exists() else {}
        st.caption(t(lang, "data_caption", series=binfo.get("series_with_rounds", "?"),
                     rounds=binfo.get("team_rounds", 0), teams=binfo.get("teams", "?"), casts=len(src.ut)))
st.sidebar.markdown(f"<div class='legal'>{RIOT_NOTICE}</div>", unsafe_allow_html=True)

# ------------------------------------------------------------------ hero

chips = [t(lang, "chip_maps", n=win["maps"]), t(lang, "chip_record", w=win["wins"], l=win["maps"] - win["wins"]),
         t(lang, "chip_rounds", n=win["rounds"]), t(lang, "chip_last", d=win["last"])]
st.markdown(hero(team_name, mp.title(), chips, t(lang, "kick_self" if self_scout else "kick_scout")),
            unsafe_allow_html=True)
if st.session_state.get("sample_case_banner"):
    if team_id != st.session_state.get("sample_case_team") or mp != st.session_state.get("sample_case_map"):
        st.session_state["sample_case_banner"] = False
    else:
        st.info(t(lang, "sample_case_banner"))

# ------------------------------------------------------------------ start here

if scenarios:
    if st.session_state.get("started"):
        st.button(t(lang, "change_case"), on_click=lambda: st.session_state.update(started=False))
    with st.expander(t(lang, "start_title"), expanded=not st.session_state.get("started")):
        st.markdown(t(lang, "start_steps"))
        cols = st.columns(len(scenarios))
        for col, scenario in zip(cols, scenarios):
            if scenario["team_id"] not in name_of:
                continue
            scenario_key = "scenario_self" if scenario["mode"] == "self" else f"scenario_scout_{scenario['side']}"
            col.button(t(lang, scenario_key, team=scenario["team"], map=scenario["map"].title()),
                       on_click=apply_scenario, args=(scenario,), width="stretch",
                       key=f"sc_{scenario['team_id']}_{scenario['map']}")

filter_side = t(lang, "attack" if st.session_state.get("side") == "attacker" else "defense")
st.markdown(
    f"<span class='chip mid'>{t(lang, 'filter_bar')}</span>"
    f"<span class='chip'>{team_name}</span><span class='chip'>{mp.title()}</span>"
    f"<span class='chip'>{filter_side}</span><span class='chip'>{t(lang, 'filter_since', d=since_s)}</span>",
    unsafe_allow_html=True)

tab_card, tab_map, tab_operator, tab_util, tab_matrix, tab_trust = st.tabs(
    [t(lang, k) for k in ("tab_card", "tab_map", "tab_operator", "tab_util", "tab_matrix", "tab_trust")])


def trust_chip(kind: str) -> tuple[str, str]:
    carryover_rate = carryover_for(kind, carry)
    trust_key_name = trust_key(carryover_rate)
    cls = {"holds": "good", "partly": "mid", "rarely": "bad"}.get(trust_key_name, "")
    tip = t(lang, "repeats", c=carryover_rate) if carryover_rate is not None else ""
    return f"<span class='chip {cls}'>{trust_label(carryover_rate, lang)}{tip}</span>", trust_key_name


def delta_pp(value: float | None, league: float | None) -> str:
    """Team minus league in plain words, with a symbol so colour is never the only cue."""
    if value is None or league is None or pd.isna(value) or pd.isna(league):
        return "–"
    diff = 100 * (value - league)
    points = round(abs(diff))
    if points == 0:
        return t(lang, "delta_same")
    return t(lang, "delta_above" if diff > 0 else "delta_below", n=points)


def conf_chip(rd: Read) -> str:
    cls = {"High": "good", "Medium": "mid", "Low": "bad"}[rd.confidence]
    return f"<span class='chip {cls}'>{evidence_label(rd, lang)}</span>"


# ------------------------------------------------------------------ Timeout card

with tab_card:
    c1, c2, c3, c4, c5 = st.columns([1.2, .8, 1.3, 1.5, 1])
    side = c1.segmented_control(t(lang, "they_are_on"), ["attacker", "defender"], key="side",
                                format_func=lambda side_option: t(
                                    lang, "attack" if side_option == "attacker" else "defense")) or "attacker"
    rnd = c2.number_input(t(lang, "round"), min_value=1, max_value=40, key="round")
    if rnd in (1, 13):
        buy, momentum = "Pistol", "Half start"
        c3.markdown(f"**{t(lang, 'pistol_round')}**")
        c4.markdown(f"**{t(lang, 'half_start')}**")
    else:
        buy_opts = [b for b in BUY_ORDER if b != "Pistol"] + ["Any"]
        if st.session_state.get("buy") not in buy_opts:
            st.session_state["buy"] = "Full buy"
        buy = c3.selectbox(t(lang, "their_buy"), buy_opts, key="buy", help=t(lang, "buy_help"),
                           format_func=lambda buy_option: val(lang, buy_option))
        buy = None if buy == "Any" else buy
        mom_opts = [x for x in MOMENTUM_ORDER if x != "Half start"] + ["Any"]
        if st.session_state.get("momentum") not in mom_opts:
            st.session_state["momentum"] = "Any"
        momentum = c4.selectbox(t(lang, "their_last"), mom_opts, key="momentum",
                                format_func=lambda momentum_option: val(lang, momentum_option))
        momentum = None if momentum == "Any" else momentum
    c5.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
    map_point = c5.toggle(t(lang, "map_point"), key="map_point", help=t(lang, "map_point_help"))
    pressure = "Overtime" if rnd > 24 else ("Map point" if map_point else None)

    share_values = {
        "mode": mode, "team": str(team_id), "map": mp.casefold(), "side": side,
        "buy": buy if buy is not None else "Any", "lang": lang,
    }
    if query_values != share_values:
        st.query_params.update(share_values)
    st.session_state["_timeout_query_signature"] = tuple(sorted(share_values.items()))
    st.html(copy_link_button(
        share_values, t(lang, "copy_link"), t(lang, "copy_link_copied"), t(lang, "copy_link_error")),
        unsafe_allow_javascript=True)

    s = Situation(team_id, mp, side, buy=buy, momentum=momentum, pressure=pressure, since=since_s)
    card = src.card(s)
    tp, lp, eff = card["tp"], card["lp"], card["situation"]
    sit_label = eff.label(lang)
    tells = src.early_tells(team_id, mp, since_s) if side == "attacker" else None

    if not tp.get("n"):
        st.warning(t(lang, "no_rounds"))
        st.caption(t(lang, "empty_action"))
    else:
        if card["widened"]:
            st.info(t(lang, "widened", what=", ".join(val(lang, w) for w in card["widened"]), n=tp["n"],
                      label=sit_label))
        else:
            st.caption(t(lang, "matching", n=tp["n"], label=sit_label, ln=lp.get("n", 0)))

        holder = next(iter(tp.get("op_holders") or {}), "")
        if side == "attacker":
            split = " ".join(f"{k}{round(100 * v)}" for k, v in sorted((tp.get("site_share") or {}).items()))
            last_tile = tile(t(lang, "t_plant"), split or "–",
                                sub=t(lang, "t_plant_sub", p=pct(tp.get("plant_rate", float("nan"))),
                                      t=tp.get("plant_time", float("nan"))), delay=.24, lang=lang)
        else:
            rt_ = tp.get("retake_win") or {}
            weak = min(rt_.items(), key=lambda kv: kv[1][0] / kv[1][1]) if rt_ else None
            last_tile = tile(t(lang, "t_retake"), f"{weak[0]} {weak[1][0]}/{weak[1][1]}" if weak else "–",
                                sub=t(lang, "t_retake_sub"), delay=.24, lang=lang)
        st.markdown(tiles([
            tile(t(lang, "t_win"), pct(tp["win"]), tp["win"], lp.get("win"), delay=0, lang=lang),
            tile(t(lang, "t_op"), pct(tp["op_rate"]), tp["op_rate"], lp.get("op_rate"),
                    sub=t(lang, "t_holder", h=holder) if holder else t(lang, "t_noholder"), delay=.08, lang=lang),
            tile(t(lang, "t_fk"), pct(tp["fk_won"]), tp["fk_won"], lp.get("fk_won"),
                    sub=t(lang, "t_fk_sub", t=tp.get("fk_time") or 0), delay=.16, lang=lang),
            last_tile,
        ]), unsafe_allow_html=True)

        reads = rank_reads(card["reads"], carry)
        st.markdown(section(t(lang, "the_read")), unsafe_allow_html=True)
        if not compact:
            with st.expander(t(lang, "how_to_read")):
                st.markdown(t(lang, "how_to_read_body"))
        if not reads:
            st.success(t(lang, "nothing"))
        for i, rd in enumerate(reads[:3 if compact else 4], 1):
            chip, key = trust_chip(rd.kind)
            h, e, c = rd.text(lang)
            st.markdown(read_card(i, rd.kind, h, e, c, conf_chip(rd) + chip, key, lang=lang),
                        unsafe_allow_html=True)
        if len(reads) > 4 and not compact:
            with st.expander(t(lang, "more_reads", n=len(reads) - 4)):
                for rd in reads[4:]:
                    h, e, c = rd.text(lang)
                    st.markdown(f"**{h}**: {e}. {t(lang, 'counter_word')}: {c}")

        if side == "attacker":
            st.markdown(section(t(lang, "tells_title")), unsafe_allow_html=True)
            st.caption(t(lang, "tells_note"))
            if tells.empty:
                st.info(t(lang, "tells_none"))
            tell_chip, tell_key = trust_chip("tell")
            for i, row in enumerate(tells.to_dict("records"), 1):
                h, e, c = tell_parts(row, lang)
                tell_read = Read("tell", "tell", {}, int(row["k"]), int(row["n_cue"]), row["rate"], row["base"])
                st.markdown(read_card(i, "tell", h, e, c, conf_chip(tell_read) + tell_chip, tell_key, lang=lang),
                            unsafe_allow_html=True)

        st.markdown(section(t(lang, "changes_title")), unsafe_allow_html=True)
        st.caption(t(lang, "changes_note"))
        changes = src.recent_changes(team_id, mp, side, since_s)
        if changes.empty:
            st.info(t(lang, "changes_none"))
        for row in changes.to_dict("records"):
            st.markdown(f"- {change_text(row, lang)}")

        stats = [(t(lang, "t_win"), pct(tp["win"])),
                 ("Operator", pct(tp["op_rate"]) + (f" ({holder})" if holder else "")),
                 (t(lang, "t_fk"), pct(tp["fk_won"])), (t(lang, "r_rounds"), str(tp["n"]))]
        html_card = timeout_card_html(team_name, sit_label, tp["n"], [val(lang, w) for w in card["widened"]], stats,
                                      reads[:4], carry, lang=lang)
        st.download_button(t(lang, "download"), html_card, file_name=f"timeout-card-{team_name}-{mp}.html",
                           mime="text/html")
        st.caption(t(lang, "see_on_map"))

# ------------------------------------------------------------------ Tactical map (+ replay)

with tab_map:
    if not tp.get("n"):
        st.warning(t(lang, "no_situation"))
    else:
        layers = src.layers(eff, card)
        a, b, c, d = st.columns([1.1, 2.3, 1, 1])
        view = a.segmented_control(t(lang, "view"), ["map", "replay"], default="map", key="view",
                                   format_func=lambda view_option: t(lang, "view_" + view_option)) or "map"
        if view == "replay":
            st.caption(t(lang, "replay_caption"))
            st.markdown(section(f"{team_name} · {sit_label}"), unsafe_allow_html=True)
            st.plotly_chart(round_timeline(layers["replay"], info, lang=lang, shape_png=map_shape),
                            width="stretch",
                            config={"displaylogo": False})
        else:
            st.caption(t(lang, "map_caption"))
            st.caption(t(lang, "map_layers_legend"))
            heat_keys = {"duel": "heat_duels", "util": "heat_util", "plant": "heat_plants", "off": "heat_off"}
            heat = b.segmented_control(t(lang, "heat_layer"), list(heat_keys), default="duel", key="heat",
                                       format_func=lambda heat_option: t(lang, heat_keys[heat_option])) or "off"
            show_routes = c.toggle(t(lang, "routes"), value=True)
            show_points = d.toggle(t(lang, "duels_plants"), value=True, disabled=layers["points"] is None)
            left, right = st.columns([3.2, 1])
            with left:
                fig = tactical_map(info, f"{team_name} · {sit_label}", side, layers["heat"],
                                   None if heat == "off" else heat, layers["routes"] if show_routes else None,
                                   layers["points"] if show_points else None, lang=lang,
                                   shape_png=map_shape, tells=tells)
                st.plotly_chart(fig, width="stretch", config={"scrollZoom": True, "displaylogo": False})
            with right:
                st.markdown(section(t(lang, "top_routes")), unsafe_allow_html=True)
                rt = layers["routes"]
                if rt.empty:
                    st.caption(t(lang, "few_moves"))
                for rr in rt.head(8).to_dict("records"):
                    st.markdown(f"**{rr['from']} › {rr['to']}**  \n"
                                + t(lang, "route_line", r=rr["rounds"], s=rr["share"], t=rr["t"] or 0))
                st.markdown(section(t(lang, "opening_duels")), unsafe_allow_html=True)
                for z, k, share, league in layers["zones"]:
                    st.markdown(f"**{z}**  \n" + t(lang, "duel_line", k=k, s=share, l=league))

# ------------------------------------------------------------------ Operator profile

with tab_operator:
    operator = src.operator_profile(team_id, mp, side, since_s)
    if operator is None:
        st.warning(t(lang, "operator_old_bundle"))
    else:
        st.caption(t(lang, "operator_caption", team=team_name, map=mp.title(),
                     side=t(lang, "attack" if side == "attacker" else "defense"), since=since_s))
        if not operator["rounds"]:
            st.info(t(lang, "operator_no_rounds"))

        st.markdown(section(t(lang, "operator_buy_section")), unsafe_allow_html=True)
        buy_rows = [{
            t(lang, "operator_buy"): val(lang, row["buy"]),
            t(lang, "operator_team_op_rounds"):
                f'{row["op_rounds"]} / {row["rounds"]}' + (" ⚠" if row["rounds"] < 5 else ""),
            t(lang, "operator_team_rate"): row["rate"],
            t(lang, "operator_league_op_rounds"): f'{row["league_op_rounds"]} / {row["league_rounds"]}',
            t(lang, "operator_league_rate"): row["league_rate"],
            t(lang, "delta_pp"): delta_pp(row["rate"], row["league_rate"]),
        } for row in operator["buys"]]
        if buy_rows:
            buy_table = pd.DataFrame(buy_rows)
            st.dataframe(buy_table, hide_index=True, width="stretch", column_config={
                t(lang, "operator_team_rate"): st.column_config.ProgressColumn(
                    format="percent", min_value=0, max_value=1),
                t(lang, "operator_league_rate"): st.column_config.ProgressColumn(
                    format="percent", min_value=0, max_value=1),
            })
            st.caption(t(lang, "low_sample_note", n=5))

        st.markdown(section(t(lang, "operator_holders_section")), unsafe_allow_html=True)
        st.caption(t(lang, "operator_share_note"))
        if operator["holders"]:
            holder_table = pd.DataFrame([{
                t(lang, "operator_player"): row["player"],
                t(lang, "operator_rounds"): row["rounds"],
                t(lang, "operator_round_share"): row["share"],
            } for row in operator["holders"]])
            st.dataframe(holder_table, hide_index=True, width="stretch", column_config={
                t(lang, "operator_round_share"): st.column_config.ProgressColumn(
                    format="percent", min_value=0, max_value=1),
            })
        else:
            st.caption(t(lang, "operator_no_holders"))

        st.markdown(section(t(lang, "operator_death_section")), unsafe_allow_html=True)
        death = operator["death"]
        if death["known_rounds"]:
            st.metric(t(lang, "operator_death_section"), t(lang, "operator_death_summary",
                     rate=pct(death["first_rate"]), first=death["first_rounds"], known=death["known_rounds"]))
            death_table = pd.DataFrame([
                {t(lang, "operator_outcome"): t(lang, "operator_first_death"),
                 t(lang, "operator_rounds"): death["first_rounds"],
                 t(lang, "operator_wins"): death["first_wins"],
                 t(lang, "operator_team_win_rate"): death["first_win_rate"]},
                {t(lang, "operator_outcome"): t(lang, "operator_other_death"),
                 t(lang, "operator_rounds"): death["other_rounds"],
                 t(lang, "operator_wins"): death["other_wins"],
                 t(lang, "operator_team_win_rate"): death["other_win_rate"]},
            ])
            st.dataframe(death_table, hide_index=True, width="stretch", column_config={
                t(lang, "operator_team_win_rate"): st.column_config.ProgressColumn(
                    format="percent", min_value=0, max_value=1),
            })
            st.caption(t(lang, "operator_known_note"))
        else:
            st.caption(t(lang, "operator_no_known"))

        st.markdown(section(t(lang, "operator_zones_section")), unsafe_allow_html=True)
        if operator["zones"]:
            zone_table = pd.DataFrame([{
                t(lang, "operator_zone"): row["zone"],
                t(lang, "operator_rounds"): row["rounds"],
                t(lang, "operator_duels_won"): row["won"],
                t(lang, "operator_duels_lost"): row["lost"],
            } for row in operator["zones"]])
            st.dataframe(zone_table, hide_index=True, width="stretch")
            st.plotly_chart(operator_map(operator["zones"], info, lang=lang, shape_png=map_shape),
                            width="stretch", config={"displaylogo": False})
        else:
            st.caption(t(lang, "operator_no_zones"))

        st.markdown(section(t(lang, "weapon_buy_section")), unsafe_allow_html=True)
        weapon_buys = src.weapon_buy_profile(team_id, mp, side, since_s)
        if weapon_buys is None:
            st.caption(t(lang, "weapon_buy_old_bundle"))
        elif not weapon_buys["buys"]:
            st.caption(t(lang, "weapon_buy_empty"))
        else:
            weapon_rows, extra_rows = [], []
            for buy_row in weapon_buys["buys"]:
                for weapon in buy_row["weapons"]:
                    weapon_rows.append({
                        t(lang, "operator_buy"): val(lang, buy_row["buy"]),
                        t(lang, "weapon_buy_weapon"): weapon["weapon"].title(),
                        t(lang, "weapon_buy_team_share"): weapon["share"],
                        t(lang, "weapon_buy_league_share"): weapon["league_share"],
                    })
                extra_rows.append({
                    t(lang, "operator_buy"): val(lang, buy_row["buy"]),
                    t(lang, "weapon_buy_team_snipers"): f'{buy_row["second_sniper_rounds"]}/{buy_row["rounds"]} · '
                        f'{pct(buy_row["second_sniper_rate"])}',
                    t(lang, "weapon_buy_league_snipers"): f'{buy_row["league_second_sniper_rounds"]}/'
                        f'{buy_row["league_rounds"]} · {pct(buy_row["league_second_sniper_rate"])}',
                    t(lang, "weapon_buy_team_shotguns"): f'{buy_row["shotgun_rounds"]}/{buy_row["rounds"]} · '
                        f'{pct(buy_row["shotgun_rate"])}',
                    t(lang, "weapon_buy_league_shotguns"): f'{buy_row["league_shotgun_rounds"]}/'
                        f'{buy_row["league_rounds"]} · {pct(buy_row["league_shotgun_rate"])}',
                })
            if weapon_rows:
                weapon_table = pd.DataFrame(weapon_rows)
                st.dataframe(weapon_table, hide_index=True, width="stretch", column_config={
                    t(lang, "weapon_buy_team_share"): st.column_config.ProgressColumn(
                        format="percent", min_value=0, max_value=1),
                    t(lang, "weapon_buy_league_share"): st.column_config.ProgressColumn(
                        format="percent", min_value=0, max_value=1),
                })
            st.dataframe(pd.DataFrame(extra_rows), hide_index=True, width="stretch")

# ------------------------------------------------------------------ Opening utility

with tab_util:
    st.caption(t(lang, "util_caption", s=OPENING_UTILITY_SECONDS))
    team_u = src.utility_table(team_id, mp, side, since_s)
    if team_u.empty:
        st.warning(t(lang, "no_util"))
    else:
        agents = sorted(team_u["agent"].unique())
        left, right = st.columns([1.6, 2])
        with left:
            show = team_u.head(25)
            st.dataframe(
                show.assign(agent=show["agent"].str.title(), ability=show["ability"].str.replace("-", " "))
                    [["agent", "ability", "zone", "rounds", "agent_rounds", "share", "league", "lift"]]
                    .rename(columns={"agent": t(lang, "col_agent"), "ability": t(lang, "col_ability"),
                                     "zone": t(lang, "col_from"), "rounds": t(lang, "col_rounds"),
                                     "agent_rounds": t(lang, "col_of"), "share": t(lang, "col_share"),
                                     "league": t(lang, "col_league"), "lift": t(lang, "col_lift")}),
                hide_index=True, width="stretch", height=640,
                column_config={**{t(lang, k): st.column_config.ProgressColumn(
                                      format="percent", min_value=0, max_value=1)
                                  for k in ("col_share", "col_league")},
                               t(lang, "col_lift"): st.column_config.NumberColumn(format="percent")},
            )
        with right:
            pick = st.multiselect(t(lang, "agents_on_map"), agents, default=agents[:2], format_func=str.title)
            usit = Situation(team_id, mp, side, since=since_s)
            st.plotly_chart(utility_map(team_u[team_u["agent"].isin(pick)], info,
                                        t(lang, "util_title", label=usit.label(lang)), lang=lang,
                                        shape_png=map_shape),
                            width="stretch", config={"scrollZoom": True, "displaylogo": False})
        st.caption(t(lang, "util_note", l=trust_label(carryover_for("utility", carry), lang)))

# ------------------------------------------------------------------ Situation matrix

with tab_matrix:
    st.caption(t(lang, "matrix_caption"))
    a, b = st.columns(2)
    mside = a.segmented_control(t(lang, "side"), ["attacker", "defender"], default="attacker", key="matrix_side",
                                format_func=lambda side_option: t(
                                    lang, "attack" if side_option == "attacker" else "defense")) or "attacker"
    split_by = b.segmented_control(t(lang, "split_by"), ["buy", "buy_mom"], default="buy", key="matrix_by",
                                   format_func=lambda split_option: t(lang, "by_" + split_option))
    by = ("buy", "momentum") if split_by == "buy_mom" else ("buy",)
    mx = src.matrix(team_id, mp, mside, since_s, by)
    if mx.empty:
        st.warning(t(lang, "not_enough"))
    else:
        for col in by:
            mx[col] = mx[col].astype(str).map(lambda matrix_value: val(lang, matrix_value))
        names = {"buy": "m_buy", "momentum": "m_momentum", "Rounds": "m_rounds", "Win %": "m_win",
                 "League win %": "m_lwin", "Op %": "m_op", "League Op %": "m_lop", "First kill %": "m_fk",
                 "Plant %": "m_plant", "Retake win %": "m_retake"}
        mx["Δ"] = [delta_pp(w, lw) for w, lw in zip(mx["Win %"], mx["League win %"])]
        names["Δ"] = "delta_pp"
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

    st.divider()
    st.subheader(t(lang, "real_match_title"))
    st.caption(t(lang, "real_match_intro"))
    case_studies = src.case_studies()
    if not case_studies:
        st.info(t(lang, "real_match_empty"))
    else:
        for index, case in enumerate(case_studies, 1):
            heading = t(lang, "real_match_case", team=case["team"], opponent=case["opponent"],
                        map=case["map"].title(), side=val(lang, case["side"]), date=case["match_date"])
            with st.expander(f"{index}. {heading}", expanded=index == 1):
                st.caption(t(lang, "real_match_sample", history=case["history_rounds"],
                             match=case["match_rounds"]))
                st.markdown(f"#### {t(lang, 'real_prematch_reads')}")
                if not case["pre_match_reads"]:
                    st.caption(t(lang, "real_no_reads"))
                for item in case["pre_match_reads"]:
                    read = Read(item["kind"], item["template"], item["params"], item["k"], item["n"],
                                item["team_rate"], item["league_rate"])
                    headline, evidence, _ = read.text(lang)
                    result = item["evaluation"]
                    status = t(lang, f"real_{result['status']}")
                    st.markdown(f"**{headline}**  \n{evidence}")
                    st.caption(t(lang, "real_read_result", status=status, hits=result["hits"],
                                 rounds=result["rounds"]))

                st.markdown(f"#### {t(lang, 'real_early_tells')}")
                if not case["early_tells"]:
                    st.caption(t(lang, "real_no_tells"))
                for tell in case["early_tells"]:
                    cue = (t(lang, "real_cue_utility", agent=tell["agent"].title(),
                             ability=tell["ability"].replace("-", " "), zone=tell["zone"])
                           if tell["cue_type"] == "utility" else
                           t(lang, "real_cue_duel", zone=tell["zone"]))
                    result = tell["evaluation"]
                    st.caption(t(lang, "real_tell_result", cue=cue, site=tell["site"], k=tell["k"],
                                 n_cue=tell["n_cue"], rate=pct(tell["rate"]),
                                 status=t(lang, f"real_{result['status']}"), hits=result["hits"],
                                 planted_rounds=result["planted_rounds"], unplanted=result["unplanted"]))

                st.markdown(f"#### {t(lang, 'real_recent_changes')}")
                if not case["changes"]:
                    st.caption(t(lang, "real_no_changes"))
                for change in case["changes"]:
                    if change["kind"] in {"site", "retake"}:
                        label = t(lang, "real_change_site", kind=kind_label(lang, change["kind"]),
                                  site=change["site"])
                    elif change["kind"] == "utility":
                        label = t(lang, "real_change_utility", agent=change["agent"].title(),
                                  ability=change["ability"].replace("-", " "), zone=change["zone"])
                    else:
                        label = kind_label(lang, change["kind"])
                    result = change["evaluation"]
                    direction = t(lang, "real_new" if change["shift"] > 0 else "real_dropped")
                    st.caption(t(lang, "real_change_result", direction=direction, label=label,
                                 recent=f"{change['k_recent']}/{change['n_recent']}",
                                 prior=f"{change['k_prior']}/{change['n_prior']}",
                                 status=t(lang, f"real_{result['status']}"), hits=result["hits"],
                                 rounds=result["rounds"], rate=pct(result["rate"])))
