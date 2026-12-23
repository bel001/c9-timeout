"""Plotly figures. Maps are drawn from callout points only (no Riot artwork), in the in-game
minimap orientation."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from .mapdata import MapInfo

C9_BLUE = "#00AEEF"
WIN = "#3ddc97"
LOSS = "#ff5c7a"
SITE_COLORS = {"A": "#ffb347", "B": "#7aa7ff", "C": "#d68cff"}
GRID = "#1d2636"


def _base(info: MapInfo | None, title: str) -> go.Figure:
    fig = go.Figure()
    if info:
        xs, ys, labels, colors = [], [], [], []
        for c in info.callouts:
            u, v = info.to_minimap(c.x, c.y)
            xs.append(u)
            ys.append(v)
            labels.append(c.name)
            colors.append(SITE_COLORS.get(c.super_region, "#8a94a6"))
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="text", text=labels, textfont=dict(size=11, color=colors),
            hoverinfo="skip", showlegend=False,
        ))
    fig.update_layout(
        title=dict(text=title, font=dict(size=15)),
        height=620, margin=dict(l=10, r=10, t=40, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#0e1420",
        legend=dict(orientation="h", y=-0.02),
        xaxis=dict(visible=False, scaleanchor="y", scaleratio=1),
        yaxis=dict(visible=False, autorange="reversed"),
    )
    return fig


def _xy(info: MapInfo | None, xs: pd.Series, ys: pd.Series) -> tuple[list, list]:
    if info is None:
        return list(xs), list(ys)
    pts = [info.to_minimap(x, y) for x, y in zip(xs, ys)]
    return [p[0] for p in pts], [p[1] for p in pts]


def situation_map(rows: pd.DataFrame, info: MapInfo | None, side: str, title: str) -> go.Figure:
    fig = _base(info, title)
    fk = rows[rows["fk_known"] & rows["fk_x"].notna()]
    for won, color, name in ((True, WIN, "Opening duel won"), (False, LOSS, "Opening duel lost")):
        part = fk[fk["fk_won"] == won]
        if part.empty:
            continue
        u, v = _xy(info, part["fk_x"], part["fk_y"])
        fig.add_trace(go.Scatter(
            x=u, y=v, mode="markers", name=name,
            marker=dict(size=9, color=color, opacity=0.75, line=dict(width=0)),
            text=[f"{p} · {z} · {t:.0f}s · {w}" for p, z, t, w in
                  zip(part["fk_player"], part["fk_zone"], part["fk_time"], part["fk_weapon"])],
            hovertemplate="%{text}<extra></extra>",
        ))
    col = "planted" if side == "attacker" else "enemy_planted"
    plants = rows[rows[col] & rows["plant_x"].notna()]
    for site, part in plants.groupby("plant_site"):
        u, v = _xy(info, part["plant_x"], part["plant_y"])
        label = "Their plant" if side == "attacker" else "Enemy plant vs them"
        fig.add_trace(go.Scatter(
            x=u, y=v, mode="markers", name=f"{label} {site}",
            marker=dict(size=11, symbol="diamond", color=SITE_COLORS.get(site, "#ccc"),
                        line=dict(width=1, color="#0e1420")),
            text=[f"Plant {site} at {t:.0f}s · {'won' if w else 'lost'}" for t, w in
                  zip(part["plant_time"].fillna(0), part["won"])],
            hovertemplate="%{text}<extra></extra>",
        ))
    return fig


def utility_map(casts: pd.DataFrame, info: MapInfo | None, title: str) -> go.Figure:
    fig = _base(info, title)
    if casts.empty:
        return fig
    for (agent, ability), part in casts.groupby(["agent", "ability"]):
        u, v = _xy(info, part["x"], part["y"])
        fig.add_trace(go.Scatter(
            x=u, y=v, mode="markers", name=f"{agent.title()} · {ability.replace('-', ' ')}",
            marker=dict(size=8, opacity=0.7),
            text=[f"{p} · {z} · {t:.0f}s" for p, z, t in zip(part["player"], part["zone"], part["t"])],
            hovertemplate="%{text}<extra></extra>",
        ))
    return fig


def trust_chart(carryover: dict, labels: dict[str, str]) -> go.Figure:
    kinds = [k for k in carryover if carryover[k].get("rounds")]
    kinds.sort(key=lambda k: carryover[k].get("carryover") or 0, reverse=True)
    names = [labels.get(k, k) for k in kinds]
    fig = go.Figure()
    for key, name, color in (("history", "Flagged habit, last 180 days", "#8a94a6"),
                             ("next", "Same habit, next series", C9_BLUE),
                             ("league", "League rate", "#3a4458")):
        fig.add_trace(go.Bar(x=names, y=[carryover[k][key] for k in kinds], name=name, marker_color=color,
                             text=[f"{carryover[k][key]:.0%}" for k in kinds], textposition="outside"))
    fig.update_layout(barmode="group", height=420, yaxis=dict(tickformat=".0%", range=[0, 1]),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=1.1))
    return fig
