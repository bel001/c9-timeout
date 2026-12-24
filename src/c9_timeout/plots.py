"""Plotly figures in a broadcast style.

Maps are an original silhouette generated from match data (no Riot artwork). It uses the minimap
frame (0..1, y down), so every overlay lines up with it.
"""

from __future__ import annotations

import base64
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .i18n import t as tr
from .geo import zone_xy
from .mapdata import MapInfo

C9_BLUE = "#00AEEF"
WIN = "#3ddc97"
LOSS = "#ff4655"          # VALORANT red
GOLD = "#ffd166"
SITE_COLORS = {"A": "#ffb347", "B": "#7aa7ff", "C": "#d68cff"}
BOARD = "#0b111c"
FONT = "Rajdhani, Inter, system-ui, sans-serif"

HEAT_SCALES = {
    "duel": [[0, "rgba(0,174,239,0)"], [0.07, "rgba(0,174,239,0)"], [0.25, "rgba(0,174,239,0.4)"],
             [0.6, "rgba(255,209,102,0.7)"], [1, "rgba(255,70,85,0.9)"]],
    "util": [[0, "rgba(61,220,151,0)"], [0.07, "rgba(61,220,151,0)"], [0.3, "rgba(61,220,151,0.45)"],
             [0.7, "rgba(0,174,239,0.7)"], [1, "rgba(214,140,255,0.9)"]],
    "plant": [[0, "rgba(255,179,71,0)"], [0.07, "rgba(255,179,71,0)"], [0.35, "rgba(255,179,71,0.55)"],
              [1, "rgba(255,70,85,0.92)"]],
}


def _uri(png: bytes | None) -> str | None:
    return "data:image/png;base64," + base64.b64encode(png).decode() if png else None


def _xy(info: MapInfo | None, xs, ys) -> tuple[list, list]:
    if info is None or not info.x_mul:
        return list(xs), list(ys)
    pts = [info.to_minimap(x, y) for x, y in zip(xs, ys)]
    return [p[0] for p in pts], [p[1] for p in pts]


def board(info: MapInfo | None, title: str = "", height: int = 720, shape_png: bytes | None = None) -> go.Figure:
    fig = go.Figure()
    img = _uri(shape_png)
    if img:
        fig.add_layout_image(dict(source=img, xref="x", yref="y", x=0, y=0, sizex=1, sizey=1,
                                  xanchor="left", yanchor="top", sizing="stretch", opacity=0.92, layer="below"))
    if info:
        u, v = _xy(info, [c.x for c in info.callouts], [c.y for c in info.callouts])
        fig.add_trace(go.Scatter(
            x=u, y=v, mode="text", text=[c.name for c in info.callouts], hoverinfo="skip", showlegend=False,
            textfont=dict(size=10, family=FONT, color=[SITE_COLORS.get(c.super_region, "#c8d1e0")
                                                       for c in info.callouts]),
        ))
    rng = dict(range=[0, 1]) if img or (info and info.x_mul) else {}
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, family=FONT, color="#e8eef7"), x=0.01),
        height=height, margin=dict(l=0, r=0, t=40 if title else 0, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=BOARD, font=dict(family=FONT, color="#e8eef7"),
        legend=dict(orientation="h", y=-0.01, x=0, bgcolor="rgba(0,0,0,0)", font=dict(size=13)),
        xaxis=dict(visible=False, scaleanchor="y", scaleratio=1, **rng),
        yaxis=dict(visible=False, autorange="reversed" if not rng else None,
                   **({"range": [1, 0]} if rng else {})),
        hoverlabel=dict(bgcolor="#111a2a", font=dict(family=FONT, size=14)),
        dragmode="pan",
    )
    return fig


def add_heat_grid(fig: go.Figure, grid: np.ndarray | None, kind: str = "duel") -> None:
    """Draw a precomputed uint8 density grid (see geo.heat_grid); 0 cells stay transparent."""
    if grid is None:
        return
    z = grid.astype(float) / 255.0  # zeros stay in, the scale makes them transparent so edges blend
    n = grid.shape[0]
    centres = (np.arange(n) + 0.5) / n
    fig.add_trace(go.Heatmap(z=z, x=centres, y=centres, colorscale=HEAT_SCALES[kind], zmin=0, zmax=1,
                             showscale=False, hoverinfo="skip", zsmooth="best"))


def add_routes(fig: go.Figure, info: MapInfo | None, rt: pd.DataFrame, color: str = C9_BLUE,
               lang: str = "en") -> None:
    """Curved arrows between callouts; width and opacity scale with how often the move happens."""
    if rt is None or rt.empty or info is None:
        return
    top = rt["rounds"].max()
    shown = 0
    for r in rt.to_dict("records"):
        a, b = zone_xy(info, r["from"]), zone_xy(info, r["to"])
        if a is None or b is None:
            continue
        w = r["rounds"] / top
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        dx, dy = b[0] - a[0], b[1] - a[1]
        cx, cy = mx - dy * 0.15, my + dx * 0.15
        ts = np.linspace(0, 1, 16)
        px = (1 - ts) ** 2 * a[0] + 2 * (1 - ts) * ts * cx + ts ** 2 * b[0]
        py = (1 - ts) ** 2 * a[1] + 2 * (1 - ts) * ts * cy + ts ** 2 * b[1]
        label = tr(lang, "p_route_hover", a=r["from"], b=r["to"], r=r["rounds"], s=r["share"], t=r["t"] or 0)
        fig.add_trace(go.Scatter(
            x=px, y=py, mode="lines", line=dict(width=2 + 9 * w, color=color, shape="spline"),
            opacity=0.35 + 0.6 * w, hovertemplate=label + "<extra></extra>",
            name=tr(lang, "p_routes"), legendgroup="routes", showlegend=(shown == 0),
        ))
        fig.add_annotation(x=b[0], y=b[1], ax=px[-3], ay=py[-3], xref="x", yref="y", axref="x", ayref="y",
                           showarrow=True, arrowhead=2, arrowsize=1.1, arrowwidth=1.5 + 3 * w,
                           arrowcolor=color, opacity=0.5 + 0.5 * w, text="")
        shown += 1


def add_points(fig: go.Figure, info: MapInfo | None, rows: pd.DataFrame, side: str, lang: str = "en") -> None:
    fk = rows[rows["fk_known"] & rows["fk_x"].notna()]
    for won, color, name in ((True, WIN, tr(lang, "p_duel_won")), (False, LOSS, tr(lang, "p_duel_lost"))):
        part = fk[fk["fk_won"] == won]
        if part.empty:
            continue
        u, v = _xy(info, part["fk_x"], part["fk_y"])
        fig.add_trace(go.Scatter(
            x=u, y=v, mode="markers", name=name,
            marker=dict(size=10, color=color, opacity=0.9, line=dict(width=1.5, color="#0b111c")),
            text=[f"{p} · {z} · {t:.0f}s · {w}" for p, z, t, w in
                  zip(part["fk_player"], part["fk_zone"], part["fk_time"], part["fk_weapon"])],
            hovertemplate="%{text}<extra></extra>",
        ))
    col = "planted" if side == "attacker" else "enemy_planted"
    plants = rows[rows[col] & rows["plant_x"].notna()]
    for site, part in plants.groupby("plant_site"):
        u, v = _xy(info, part["plant_x"], part["plant_y"])
        label = tr(lang, "p_their_plant") if side == "attacker" else tr(lang, "p_enemy_plant")
        fig.add_trace(go.Scatter(
            x=u, y=v, mode="markers", name=f"{label} {site}",
            marker=dict(size=13, symbol="diamond", color=SITE_COLORS.get(site, "#ccc"),
                        line=dict(width=1.5, color="#0b111c")),
            text=[tr(lang, "p_plant_hover", site=site, t=t, res=tr(lang, "p_won" if w else "p_lost"))
                  for t, w in zip(part["plant_time"].fillna(0), part["won"])],
            hovertemplate="%{text}<extra></extra>",
        ))


def add_tells(fig: go.Figure, info: MapInfo | None, tells: pd.DataFrame, lang: str = "en") -> None:
    """Star at the zone where each early-tell cue happens, labelled with the site it points to."""
    xs, ys, labels, hovers = [], [], [], []
    for r in tells.to_dict("records"):
        p = zone_xy(info, r["zone"])
        if p is None:
            continue
        what = (f"{r['agent'].title()} {r['ability'].replace('-', ' ')}" if r["cue_type"] == "utility"
                else tr(lang, "p_tell_duel"))
        xs.append(p[0])
        ys.append(p[1])
        labels.append(f"→ {r['site']}")
        hovers.append(tr(lang, "p_tell_hover", what=f"{what} · {r['zone']}", site=r["site"], k=r["k"], n=r["n_cue"]))
    if xs:
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="markers+text", name=tr(lang, "p_tell"), text=labels, textposition="top center",
            textfont=dict(family=FONT, size=14, color="#ffd166"), hovertext=hovers, hoverinfo="text",
            marker=dict(size=17, symbol="star", color="#ffd166", line=dict(width=1.5, color="#0b111c"))))


def tactical_map(info: MapInfo | None, title: str, side: str, heat: dict, heat_kind: str | None,
                 rt: pd.DataFrame | None, points: pd.DataFrame | None, lang: str = "en",
                 shape_png: bytes | None = None, tells: pd.DataFrame | None = None) -> go.Figure:
    fig = board(info, title, shape_png=shape_png)
    if heat_kind:
        add_heat_grid(fig, heat.get(heat_kind), heat_kind)
    if rt is not None:
        add_routes(fig, info, rt, lang=lang)
    if points is not None:
        add_points(fig, info, points, side, lang=lang)
    if tells is not None and not tells.empty:
        add_tells(fig, info, tells, lang=lang)
    return fig


def _bubbles(info: MapInfo | None, counts: dict[str, int], color: str, name: str, scale: float,
             symbol: str = "circle", hover=None) -> go.Scatter:
    xs, ys, sizes, texts = [], [], [], []
    for zone, k in counts.items():
        p = zone_xy(info, zone)
        if p is None:
            continue
        xs.append(p[0])
        ys.append(p[1])
        sizes.append(10 + scale * math.sqrt(k))
        texts.append(hover(zone, k) if hover else f"{zone} · {k}")
    return go.Scatter(x=xs, y=ys, mode="markers", name=name, text=texts, hovertemplate="%{text}<extra></extra>",
                      marker=dict(size=sizes, color=color, symbol=symbol, opacity=0.75,
                                  line=dict(width=1.5, color="#0b111c")))


def utility_map(table: pd.DataFrame, info: MapInfo | None, title: str, lang: str = "en",
                shape_png: bytes | None = None) -> go.Figure:
    """Opening utility by agent: one bubble per (ability, cast zone), sized by rounds."""
    fig = board(info, title, shape_png=shape_png)
    if table is None or table.empty:
        return fig
    for (agent, ability), part in table.groupby(["agent", "ability"]):
        counts = dict(zip(part["zone"], part["rounds"]))
        share = dict(zip(part["zone"], part["share"]))
        fig.add_trace(_bubbles(info, counts, None, f"{agent.title()} · {ability.replace('-', ' ')}", 6,
                               hover=lambda z, k, s=share: f"{z} · {k} ({s[z]:.0%})"))
    return fig


def operator_map(zones: list[dict], info: MapInfo | None, lang: str = "en",
                 shape_png: bytes | None = None) -> go.Figure:
    """Show opening duels involving an Operator holder at their aggregate callout."""
    fig = board(info, height=520, shape_png=shape_png)
    for outcome, color, symbol in (("won", WIN, "circle"), ("lost", LOSS, "x")):
        counts = {row["zone"]: row[outcome] for row in zones if row[outcome]}
        if counts:
            fig.add_trace(_bubbles(info, counts, color, tr(lang, f"p_duel_{outcome}"), 9, symbol=symbol))
    return fig


def round_timeline(replay: list[dict], info: MapInfo | None, lang: str = "en",
                   shape_png: bytes | None = None) -> go.Figure:
    """Animated replay of the opening seconds across all matching rounds, zone by zone. Press play."""
    fig = board(info, "", height=760, shape_png=shape_png)
    n_static = len(fig.data)

    def layer(w: dict) -> list[go.Scatter]:
        return [
            _bubbles(info, w["casts"], C9_BLUE, tr(lang, "p_cast"), 5),
            _bubbles(info, w["won"], WIN, tr(lang, "p_duel_won"), 9, symbol="x"),
            _bubbles(info, w["lost"], LOSS, tr(lang, "p_duel_lost"), 9, symbol="x"),
        ]

    if not replay:
        return fig
    for trace in layer(replay[0]):
        fig.add_trace(trace)
    idx = list(range(n_static, n_static + 3))
    fig.frames = [go.Frame(data=layer(w), traces=idx, name=str(w["t0"])) for w in replay]
    step = replay[1]["t0"] - replay[0]["t0"] if len(replay) > 1 else 5
    fig.update_layout(
        updatemenus=[dict(type="buttons", direction="left", showactive=False, x=0.0, y=1.0, xanchor="left",
                          yanchor="bottom", bgcolor="#00AEEF", font=dict(color="#0b111c", family=FONT, size=14),
                          buttons=[dict(label=tr(lang, "p_play"), method="animate",
                                        args=[None, dict(frame=dict(duration=900, redraw=True),
                                                         transition=dict(duration=300), fromcurrent=True)]),
                                   dict(label=tr(lang, "p_pause"), method="animate",
                                        args=[[None], dict(frame=dict(duration=0), mode="immediate")])])],
        sliders=[dict(active=0, x=0.16, len=0.84, y=1.0, yanchor="bottom", pad=dict(t=0, b=10),
                      currentvalue=dict(prefix=tr(lang, "p_time"), suffix=" s", font=dict(family=FONT, size=15)),
                      font=dict(family=FONT), bgcolor="#1f2b40", activebgcolor=C9_BLUE,
                      steps=[dict(label=f"{w['t0']}–{w['t0'] + step}", method="animate",
                                  args=[[str(w["t0"])], dict(frame=dict(duration=0, redraw=True), mode="immediate")])
                             for w in replay])],
        margin=dict(l=0, r=0, t=90, b=0),
    )
    return fig


def trust_chart(carryover: dict, labels: dict[str, str], lang: str = "en") -> go.Figure:
    kinds = [k for k in carryover if carryover[k].get("rounds")]
    kinds.sort(key=lambda k: carryover[k].get("carryover") or 0, reverse=True)
    names = [labels.get(k, k) for k in kinds]
    fig = go.Figure()
    for key, name, color in (("history", tr(lang, "p_hist"), "#5b667a"),
                             ("next", tr(lang, "p_next"), C9_BLUE),
                             ("league", tr(lang, "p_league"), "#2a3346")):
        fig.add_trace(go.Bar(x=names, y=[carryover[k][key] for k in kinds], name=name, marker_color=color,
                             text=[f"{carryover[k][key]:.0%}" for k in kinds], textposition="outside"))
    fig.update_layout(barmode="group", height=430, yaxis=dict(tickformat=".0%", range=[0, 1], gridcolor="#1a2333"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family=FONT, size=14, color="#e8eef7"),
                      margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=1.1))
    return fig


def bar_pct(x: float) -> float:
    return 0.0 if x is None or (isinstance(x, float) and math.isnan(x)) else max(0.0, min(1.0, x))
