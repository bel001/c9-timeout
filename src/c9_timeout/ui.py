"""Broadcast-style HTML/CSS pieces and small browser-side helpers for the Streamlit app."""

from __future__ import annotations

import html
import json
import math
from collections.abc import Mapping
from urllib.parse import urlencode

from .i18n import kind_tag, t

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Rajdhani:wght@500;600;700&family=Inter:wght@400;500;600&display=swap');
:root{--c9:#00AEEF;--red:#ff4655;--win:#3ddc97;--gold:#ffd166;--panel:#101827;--line:#1f2b40}
.stMarkdown p, .stMarkdown li, label p, .stCaption {font-family:'Inter',system-ui,sans-serif}
h1,h2,h3,h4,.tk{font-family:'Rajdhani','Inter',sans-serif !important;letter-spacing:.02em}
.block-container{padding-top:3.2rem;max-width:1400px}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#0d1522 0%,#080c14 100%);border-right:1px solid var(--line)}
button[role="tab"] p{font-family:'Rajdhani',sans-serif !important;font-size:1.05rem !important;font-weight:700;
  text-transform:uppercase;letter-spacing:.08em}
button[role="tab"][aria-selected="true"] p{color:var(--c9)}

@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes sweep{0%{transform:translateX(-120%) skewX(-20deg)}100%{transform:translateX(320%) skewX(-20deg)}}
@keyframes grow{from{width:0}}
@keyframes pulse{0%,100%{box-shadow:0 0 0 0 rgba(255,70,85,.55)}50%{box-shadow:0 0 0 8px rgba(255,70,85,0)}}

.hero{position:relative;overflow:hidden;border-radius:14px;min-height:190px;margin:.2rem 0 1rem;
  background-size:cover;background-position:center 40%;border:1px solid var(--line);animation:rise .5s ease-out}
.hero:before{content:"";position:absolute;inset:0;
  background:linear-gradient(90deg,rgba(6,10,18,.96) 0%,rgba(6,10,18,.82) 45%,rgba(6,10,18,.35) 100%)}
.hero:after{content:"";position:absolute;top:0;bottom:0;width:22%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.10),transparent);animation:sweep 3.8s ease-in-out infinite}
.hero .in{position:relative;z-index:2;padding:1.3rem 1.6rem}
.hero .kick{font-family:'Rajdhani';font-weight:700;color:var(--c9);letter-spacing:.3em;font-size:.85rem}
.hero .team{font-family:'Rajdhani';font-weight:700;font-size:3.1rem;line-height:1;margin:.25rem 0;text-transform:uppercase}
.hero .map{font-family:'Rajdhani';font-weight:600;font-size:1.25rem;color:#c9d3e3;text-transform:uppercase;letter-spacing:.2em}
.hero .chips{margin-top:.7rem}
.hero .chip{background:rgba(16,24,39,.85);border:1px solid var(--line)}
.live{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--red);margin-right:8px;animation:pulse 1.6s infinite}

.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:.4rem 0 1rem}
.tile{background:linear-gradient(160deg,#121c2e,#0c131f);border:1px solid var(--line);border-radius:12px;padding:.85rem 1rem;
  position:relative;overflow:hidden;animation:rise .5s ease-out both}
.tile:before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--c9)}
.tile .lab{font-family:'Rajdhani';font-weight:700;text-transform:uppercase;letter-spacing:.12em;color:#8fa0b8;font-size:.85rem}
.tile .val{font-family:'Rajdhani';font-weight:700;font-size:2.5rem;line-height:1.05}
.tile .sub{color:#a9b6c9;font-size:.82rem}
.bars{margin-top:.45rem}
.bar{height:7px;border-radius:4px;background:#1a2436;margin:4px 0;overflow:hidden}
.bar i{display:block;height:100%;border-radius:4px;animation:grow 1.1s cubic-bezier(.2,.8,.2,1) both}
.bar.t i{background:linear-gradient(90deg,#008cc2,var(--c9))}
.bar.l i{background:#4b5870}
.legend{font-size:.72rem;color:#7f8da3}
.sw{display:inline-block;width:10px;height:6px;border-radius:2px;margin:0 4px 0 2px;vertical-align:middle}
.sw.t{background:var(--c9)}.sw.l{background:#4b5870;margin-left:8px}

.read{position:relative;background:linear-gradient(120deg,#121c2e 0%,#0d1420 100%);border:1px solid var(--line);
  border-radius:12px;padding:.9rem 1.1rem .8rem 1.4rem;margin:.6rem 0;animation:rise .55s ease-out both;
  transition:transform .15s ease, box-shadow .15s ease}
.read:hover{transform:translateY(-2px);box-shadow:0 8px 28px rgba(0,174,239,.12)}
.read:before{content:"";position:absolute;left:0;top:0;bottom:0;width:6px;border-radius:12px 0 0 12px;background:var(--c9)}
.read.good:before{background:var(--win)}.read.bad:before{background:#5b667a}
.read .num{position:absolute;right:16px;top:6px;font-family:'Rajdhani';font-weight:700;font-size:2.6rem;color:rgba(255,255,255,.06)}
.read .tag{font-family:'Rajdhani';font-weight:700;font-size:.78rem;letter-spacing:.18em;color:var(--c9)}
.read h4{margin:.1rem 0 .3rem 0;font-size:1.45rem;text-transform:uppercase}
.read .ev{color:#c9d3e3}
.read .ct{margin-top:.45rem;font-weight:600;color:#f2f6fb}
.read .ct b{color:var(--gold);font-family:'Rajdhani';letter-spacing:.1em;margin-right:6px}
.chip{display:inline-block;border-radius:999px;padding:2px 10px;margin:8px 6px 0 0;font-size:.76rem;background:#1f2b40;color:#cfd8e6}
.chip.good{background:#0f3b2c;color:#7ff0bf}.chip.mid{background:#3d3412;color:#ffd77a}.chip.bad{background:#3d1520;color:#ff9fb2}
.legal{font-size:.68rem;line-height:1.35;color:#6b788c;margin-top:1rem}
.brand{font-family:'Rajdhani';font-weight:700;font-size:1.6rem;letter-spacing:.06em}.brand span{color:var(--c9)}
.section{font-family:'Rajdhani';font-weight:700;font-size:1.35rem;text-transform:uppercase;letter-spacing:.12em;
  margin:1rem 0 .2rem;display:flex;align-items:center;gap:10px}
.section:after{content:"";flex:1;height:1px;background:linear-gradient(90deg,var(--line),transparent)}
@media screen and (max-width:700px){
  .block-container{padding:.9rem .75rem 2rem;max-width:100%}
  .tiles{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
  .tile{min-width:0;padding:.7rem .75rem}
  .tile .lab{font-size:.76rem;letter-spacing:.07em}
  .tile .val{font-size:2rem;overflow-wrap:anywhere}
  .tile .sub{font-size:.78rem;overflow-wrap:anywhere}
  .read{padding:.8rem .85rem .75rem 1rem}
  .read h4{font-size:1.2rem;overflow-wrap:anywhere}
  .read .ev,.read .ct{overflow-wrap:anywhere}
  [data-testid="stPlotlyChart"]{max-width:100%;min-width:0}
}
</style>
"""


def default_sample_scenario(scenarios: list[dict], name_of: dict[str, str]) -> dict | None:
    """Find the curated first-visit case without depending on its bundle position."""
    return next((scenario for scenario in scenarios
                 if scenario.get("mode") == "self" and name_of.get(scenario.get("team_id")) == "Cloud9 GC"
                 and scenario.get("map", "").casefold() == "lotus" and scenario.get("side") == "attacker"
                 and scenario.get("buy") == "Full buy"), None)


def is_first_visit(query_values: Mapping[str, object], session_state: Mapping[str, object]) -> bool:
    """Keep language and other non-card URL parameters from hiding the default sample."""
    return not session_state and not any(key in query_values for key in ("team", "map", "side", "buy"))


def copy_link_button(params: dict[str, str], label: str, copied_label: str, error_label: str) -> str:
    """Render a small clipboard button whose URL keeps the current page and shareable filters."""
    query = "?" + urlencode(params)
    query_js = json.dumps(query).replace("</", "<\\/")
    label_html = html.escape(label)
    copied_js = json.dumps(copied_label)
    error_js = json.dumps(error_label)
    return f"""
<button id="copy-card-link" style="background:#101827;color:#dce7f7;border:1px solid #2a3a50;border-radius:8px;
padding:8px 13px;font:600 14px system-ui;cursor:pointer">{label_html}</button>
<script>
(() => {{
const button = document.getElementById("copy-card-link");
button.addEventListener("click", async () => {{
  let link = {query_js};
  try {{
    const page = new URL(window.location.hostname.endsWith('.streamlit.app')
      ? 'https://c9-timeout.streamlit.app/' : window.location.href);
    page.search = {query_js};
    page.hash = "";
    link = page.toString();
  }} catch (error) {{}}
  try {{
    await navigator.clipboard.writeText(link);
    button.textContent = {copied_js};
  }} catch (error) {{
    const field = document.createElement("textarea");
    field.value = link;
    document.body.appendChild(field);
    field.select();
    const copied = document.execCommand("copy");
    field.remove();
    button.textContent = copied ? {copied_js} : {error_js};
  }}
}});
}})();
</script>
"""


def esc(s) -> str:
    return html.escape(str(s))


def evidence_label(read, lang: str) -> str:
    """'Strong evidence · 56 rounds · 61% (50–71%)': the interval keeps small samples honest."""
    lo, hi = read.interval
    return t(lang, "sample", c=t(lang, "conf_" + read.confidence), n=read.n,
             r=f"{round(100 * read.team_rate)}%", lo=round(100 * lo), hi=f"{round(100 * hi)}%")


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def change_text(row: dict, lang: str) -> str:
    """One line like 'New: Op bought in 7/9 recent rounds (was 3/24)' for a row of analysis.recent_changes."""
    body = t(lang, "chg_" + row["kind"], agent=str(row["agent"]).title(),
             ability=str(row["ability"]).replace("-", " "), zone=row["zone"], site=row["site"],
             k=row["k_recent"], n=row["n_recent"], k0=row["k_prior"], n0=row["n_prior"])
    word = t(lang, "chg_new" if row["shift"] > 0 else "chg_dropped")
    return f"{word}: {body}"


def tell_parts(row: dict, lang: str) -> tuple[str, str, str]:
    """Headline, evidence and counter for one early tell (a row of analysis.early_tells)."""
    when = clock(row["median_t"])
    if row["cue_type"] == "utility":
        head = t(lang, "tell_utility", agent=row["agent"].title(), ability=row["ability"].replace("-", " "),
                 zone=row["zone"], t=when, site=row["site"])
    else:
        head = t(lang, "tell_duel", zone=row["zone"], t=when, site=row["site"])
    ev = t(lang, "tell_stat", k=row["k"], n=row["n_cue"], p=f"{round(100 * row['rate'])}%",
           b=f"{round(100 * row['base'])}%")
    return head, ev, t(lang, "tell_counter", site=row["site"])


def hero(team: str, map_name: str, chips: list[str], kicker: str) -> str:
    style = "background:linear-gradient(120deg,#0e2a3d,#0b111c)"
    chip_html = "".join(f"<span class='chip'>{esc(c)}</span>" for c in chips)
    return (f"<div class='hero' style=\"{style}\"><div class='in'>"
            f"<div class='kick'><span class='live'></span>{esc(kicker)}</div>"
            f"<div class='team'>{esc(team)}</div><div class='map'>{esc(map_name)}</div>"
            f"<div class='chips'>{chip_html}</div></div></div>")


def _w(x) -> float:
    return 0.0 if x is None or (isinstance(x, float) and math.isnan(x)) else max(0.0, min(1.0, float(x)))


def tile(label: str, value: str, team: float | None = None, league: float | None = None, sub: str = "",
         delay: float = 0.0, lang: str = "en") -> str:
    bars = ""
    if team is not None:
        bars = (f"<div class='bars'><div class='bar t'><i style='width:{_w(team) * 100:.0f}%'></i></div>"
                f"<div class='bar l'><i style='width:{_w(league) * 100:.0f}%'></i></div>"
                f"<div class='legend'><span class='sw t'></span>{t(lang, 'legend_team')} "
                f"<span class='sw l'></span>{t(lang, 'legend_league')} "
                f"{'' if league is None else f'{_w(league):.0%}'}</div></div>")
    return (f"<div class='tile' style='animation-delay:{delay:.2f}s'><div class='lab'>{esc(label)}</div>"
            f"<div class='val'>{esc(value)}</div><div class='sub'>{esc(sub)}</div>{bars}</div>")


def tiles(items: list[str]) -> str:
    return f"<div class='tiles'>{''.join(items)}</div>"


def read_card(i: int, kind: str, headline: str, evidence: str, counter: str, chips: str, trust_key: str,
              lang: str = "en") -> str:
    cls = {"holds": "good", "rarely": "bad"}.get(trust_key, "")
    return (f"<div class='read {cls}' style='animation-delay:{0.08 * i:.2f}s'><div class='num'>0{i}</div>"
            f"<div class='tag'>{esc(kind_tag(lang, kind))}</div><h4>{esc(headline)}</h4>"
            f"<div class='ev'>{esc(evidence)}</div><div class='ct'><b>{t(lang, 'counter')}</b>{esc(counter)}</div>"
            f"{chips}</div>")


def section(title: str) -> str:
    return f"<div class='section'>{esc(title)}</div>"
