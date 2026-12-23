"""Plotly figures in a broadcast style.

Maps use the in-game minimap (downloaded from valorant-api.com into the ignored cache) when it is
available, and fall back to callout labels on a dark board. Positions are converted to the
minimap frame (0..1, y down), so every layer lines up with the map art.
"""

from __future__ import annotations

import base64
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .i18n import t as tr
from .mapdata import MapInfo, map_image

C9_BLUE = "#00AEEF"
WIN = "#3ddc97"
LOSS = "#ff4655"          # VALORANT red
GOLD = "#ffd166"
SITE_COLORS = {"A": "#ffb347", "B": "#7aa7ff", "C": "#d68cff"}
BOARD = "#0b111c"
FONT = "Rajdhani, Inter, system-ui, sans-serif"

HEAT_SCALES = {
    "duel": [[0, "rgba(0,174,239,0.15)"], [0.3, "rgba(0,174,239,0.45)"], [0.6, "rgba(255,209,102,0.7)"],
             [1, "rgba(255,70,85,0.9)"]],
    "util": [[0, "rgba(61,220,151,0.15)"], [0.35, "rgba(61,220,151,0.45)"], [0.7, "rgba(0,174,239,0.7)"],
             [1, "rgba(214,140,255,0.9)"]],
    "plant": [[0, "rgba(255,179,71,0.2)"], [0.5, "rgba(255,179,71,0.6)"], [1, "rgba(255,70,85,0.92)"]],
}


def _uri(png: bytes | None) -> str | None:
    return "data:image/png;base64," + base64.b64encode(png).decode() if png else None


def _xy(info: MapInfo | None, xs, ys) -> tuple[list, list]:
    if info is None or not info.x_mul:
        return list(xs), list(ys)
    pts = [info.to_minimap(x, y) for x, y in zip(xs, ys)]
    return [p[0] for p in pts], [p[1] for p in pts]


def board(info: MapInfo | None, title: str = "", labels: bool = True, art: bool = True, height: int = 720) -> go.Figure:
    fig = go.Figure()
    img = _uri(map_image(info)) if (art and info) else None
    if img:
        fig.add_layout_image(dict(source=img, xref="x", yref="y", x=0, y=0, sizex=1, sizey=1,
                                  xanchor="left", yanchor="top", sizing="stretch", opacity=0.92, layer="below"))
    if labels and info:
        u, v = _xy(info, [c.x for c in info.callouts], [c.y for c in info.callouts])
        fig.add_trace(go.Scatter(
            x=u, y=v, mode="text", text=[c.name for c in info.callouts], hoverinfo="skip", showlegend=False,
            textfont=dict(size=10, family=FONT, color=[SITE_COLORS.get(c.super_region, "#c8d1e0")
                                                       for c in info.callouts]),
        ))
    rng = dict(range=[0, 1]) if (info and info.x_mul) else {}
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


def _blur(grid: np.ndarray, sigma: float) -> np.ndarray:
    """Separable Gaussian blur, numpy only."""
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    grid = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 0, grid)
    return np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 1, grid)


def add_heat(fig: go.Figure, info: MapInfo | None, xs, ys, kind: str = "duel", name: str = "Heat",
             bins: int = 160, sigma: float = 2.6) -> None:
    """Smoothed density (kernel density on a grid), transparent where nothing happens."""
    xs, ys = list(xs), list(ys)
    if len(xs) < 3:
        return
    u, v = _xy(info, xs, ys)
    u, v = np.asarray(u, float), np.asarray(v, float)
    if info and info.x_mul:
        x0, x1, y0, y1 = 0.0, 1.0, 0.0, 1.0
    else:
        x0, x1, y0, y1 = u.min(), u.max(), v.min(), v.max()
    h, _, _ = np.histogram2d(v, u, bins=bins, range=[[y0, y1], [x0, x1]])
    z = _blur(h, sigma)
    z = z / z.max() if z.max() > 0 else z
    z[z < 0.06] = np.nan  # fully transparent background
    fig.add_trace(go.Heatmap(
        z=z, x=np.linspace(x0, x1, bins), y=np.linspace(y0, y1, bins), colorscale=HEAT_SCALES[kind],
        zmin=0, zmax=1, showscale=False, hoverinfo="skip", zsmooth="best", name=name,
    ))


def add_routes(fig: go.Figure, info: MapInfo | None, rt: pd.DataFrame, color: str = C9_BLUE,
               lang: str = "en") -> None:
    """Arrows between zone centres; width and opacity scale with how often the move happens."""
    if rt.empty:
        return
    top = rt["rounds"].max()
    fu, fv = _xy(info, rt["fx"], rt["fy"])
    tu, tv = _xy(info, rt["tx"], rt["ty"])
    for i, r in enumerate(rt.to_dict("records")):
        w = r["rounds"] / top
        # Slightly curved path: quadratic Bézier through an offset midpoint.
        mx, my = (fu[i] + tu[i]) / 2, (fv[i] + tv[i]) / 2
        dx, dy = tu[i] - fu[i], tv[i] - fv[i]
        cx, cy = mx - dy * 0.15, my + dx * 0.15
        ts = np.linspace(0, 1, 16)
        px = (1 - ts) ** 2 * fu[i] + 2 * (1 - ts) * ts * cx + ts ** 2 * tu[i]
        py = (1 - ts) ** 2 * fv[i] + 2 * (1 - ts) * ts * cy + ts ** 2 * tv[i]
        label = tr(lang, "p_route_hover", a=r["from"], b=r["to"], r=r["rounds"], s=r["share"], t=r["t"])
        fig.add_trace(go.Scatter(
            x=px, y=py, mode="lines", line=dict(width=2 + 9 * w, color=color, shape="spline"),
            opacity=0.35 + 0.6 * w, hovertemplate=label + "<extra></extra>",
            name=tr(lang, "p_routes"), legendgroup="routes", showlegend=(i == 0),
        ))
        fig.add_annotation(x=tu[i], y=tv[i], ax=px[-3], ay=py[-3], xref="x", yref="y", axref="x", ayref="y",
                           showarrow=True, arrowhead=2, arrowsize=1.1, arrowwidth=1.5 + 3 * w,
                           arrowcolor=color, opacity=0.5 + 0.5 * w, text="")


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


def tactical_map(rows: pd.DataFrame, casts: pd.DataFrame, rt: pd.DataFrame, info: MapInfo | None, side: str,
                 title: str, heat: str, show_routes: bool, show_points: bool, labels: bool, art: bool,
                 lang: str = "en") -> go.Figure:
    fig = board(info, title, labels=labels, art=art)
    if heat == "Opening duels":
        fk = rows[rows["fk_known"] & rows["fk_x"].notna()]
        add_heat(fig, info, fk["fk_x"], fk["fk_y"], "duel")
    elif heat == "Opening utility" and not casts.empty:
        add_heat(fig, info, casts["x"], casts["y"], "util")
    elif heat == "Plants":
        col = "planted" if side == "attacker" else "enemy_planted"
        p = rows[rows[col] & rows["plant_x"].notna()]
        add_heat(fig, info, p["plant_x"], p["plant_y"], "plant")
    if show_routes:
        add_routes(fig, info, rt, lang=lang)
    if show_points:
        add_points(fig, info, rows, side, lang=lang)
    return fig


def utility_map(casts: pd.DataFrame, info: MapInfo | None, title: str, art: bool = True) -> go.Figure:
    fig = board(info, title, labels=True, art=art)
    if casts.empty:
        return fig
    add_heat(fig, info, casts["x"], casts["y"], "util")
    for (agent, ability), part in casts.groupby(["agent", "ability"]):
        u, v = _xy(info, part["x"], part["y"])
        fig.add_trace(go.Scatter(
            x=u, y=v, mode="markers", name=f"{agent.title()} · {ability.replace('-', ' ')}",
            marker=dict(size=8, opacity=0.85, line=dict(width=1, color="#0b111c")),
            text=[f"{p} · {z} · {t:.0f}s" for p, z, t in zip(part["player"], part["zone"], part["t"])],
            hovertemplate="%{text}<extra></extra>",
        ))
    return fig


def round_timeline(rows: pd.DataFrame, casts: pd.DataFrame, info: MapInfo | None, title: str,
                   art: bool = True, step: int = 5, end: int = 40, lang: str = "en") -> go.Figure:
    """Animated replay of the opening seconds across all matching rounds: utility casts appear in
    the window they were thrown, opening duels when they happened. Press play."""
    fig = board(info, "", labels=False, art=art, height=760)
    n_static = len(fig.data)
    fk = rows[rows["fk_known"] & rows["fk_x"].notna()]
    windows = list(range(0, end, step))

    def layer(t0: int) -> list[go.Scatter]:
        c = casts[(casts["t"] >= t0) & (casts["t"] < t0 + step)]
        trail = casts[(casts["t"] < t0) & (casts["t"] >= t0 - 2 * step)]
        d = fk[(fk["fk_time"] >= t0) & (fk["fk_time"] < t0 + step)]
        cu, cv = _xy(info, c["x"], c["y"])
        tu, tv = _xy(info, trail["x"], trail["y"])
        du, dv = _xy(info, d["fk_x"], d["fk_y"])
        return [
            go.Scatter(x=tu, y=tv, mode="markers", name=tr(lang, "p_earlier"),
                       marker=dict(size=6, color="rgba(0,174,239,0.25)")),
            go.Scatter(x=cu, y=cv, mode="markers", name=tr(lang, "p_cast"),
                       marker=dict(size=10, color=C9_BLUE, line=dict(width=1, color="#e8eef7")),
                       text=[f"{a.title()} {b.replace('-', ' ')} · {z}" for a, b, z in
                             zip(c["agent"], c["ability"], c["zone"])], hovertemplate="%{text}<extra></extra>"),
            go.Scatter(x=du, y=dv, mode="markers", name=tr(lang, "p_duel"),
                       marker=dict(size=16, symbol="x", color=[WIN if w else LOSS for w in d["fk_won"]],
                                   line=dict(width=1, color="#0b111c")),
                       text=[f"{p} · {z} · {tr(lang, 'p_won' if w else 'p_lost')}" for p, z, w in
                             zip(d["fk_player"], d["fk_zone"], d["fk_won"])], hovertemplate="%{text}<extra></extra>"),
        ]

    for trace in layer(0):
        fig.add_trace(trace)
    idx = list(range(n_static, n_static + 3))
    fig.frames = [go.Frame(data=layer(t0), traces=idx, name=f"{t0}") for t0 in windows]
    fig.update_layout(
        updatemenus=[dict(type="buttons", direction="left", showactive=False, x=0.0, y=1.0, xanchor="left", yanchor="bottom",
                          bgcolor="#00AEEF", font=dict(color="#0b111c", family=FONT, size=14),
                          buttons=[dict(label=tr(lang, "p_play"), method="animate",
                                        args=[None, dict(frame=dict(duration=900, redraw=True),
                                                         transition=dict(duration=300), fromcurrent=True)]),
                                   dict(label=tr(lang, "p_pause"), method="animate",
                                        args=[[None], dict(frame=dict(duration=0), mode="immediate")])])],
        sliders=[dict(active=0, x=0.16, len=0.84, y=1.0, yanchor="bottom", pad=dict(t=0, b=10),
                      currentvalue=dict(prefix=tr(lang, "p_time"), suffix=" s", font=dict(family=FONT, size=15)),
                      font=dict(family=FONT), bgcolor="#1f2b40", activebgcolor=C9_BLUE,
                      steps=[dict(label=f"{t0}–{t0 + step}", method="animate",
                                  args=[[f"{t0}"], dict(frame=dict(duration=0, redraw=True), mode="immediate")])
                             for t0 in windows])],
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
