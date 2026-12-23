"""Self-contained HTML Timeout Card, ready to print or send to the coaching staff."""

from __future__ import annotations

import html
from datetime import date

from .analysis import Read, carryover_for, pct
from .backtest import trust_label


def timeout_card_html(team: str, situation_label: str, n: int, widened: list[str], stats: list[tuple[str, str]],
                      reads: list[Read], carryover: dict | None) -> str:
    esc = html.escape
    stat_html = "".join(f"<div class='stat'><div class='v'>{esc(v)}</div><div class='k'>{esc(k)}</div></div>"
                        for k, v in stats)
    read_html = ""
    for i, r in enumerate(reads, 1):
        c = carryover_for(r.kind, carryover)
        trust = trust_label(c) + (f" ({c:.0%} of the edge repeats)" if c is not None else "")
        read_html += (
            f"<div class='read'><div class='h'>{i}. {esc(r.headline)}</div>"
            f"<div class='e'>{esc(r.evidence)}</div>"
            f"<div class='c'>→ {esc(r.counter)}</div>"
            f"<div class='t'>Sample: {esc(r.confidence)} · Next-match track record: {esc(trust)}</div></div>"
        )
    if not read_html:
        read_html = "<p>No habit in this situation stands out from the league. Play your default.</p>"
    note = f"<p class='w'>Too few rounds, so the situation was widened: {esc(', '.join(widened))}.</p>" if widened else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Timeout Card · {esc(team)}</title>
<style>
body{{font-family:system-ui,Segoe UI,Roboto,sans-serif;max-width:820px;margin:24px auto;color:#111;padding:0 16px}}
h1{{margin:0;font-size:26px}} .sub{{color:#555;margin:4px 0 16px}}
.bar{{height:6px;background:#00AEEF;margin:8px 0 16px}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:16px}}
.stat{{border:1px solid #ddd;border-radius:8px;padding:8px}} .v{{font-size:20px;font-weight:700}} .k{{color:#555;font-size:12px}}
.read{{border-left:4px solid #00AEEF;padding:6px 12px;margin:10px 0;background:#f6fbfe}}
.h{{font-weight:700;font-size:17px}} .e{{margin:4px 0}} .c{{font-weight:600}} .t{{color:#666;font-size:12px;margin-top:4px}}
.w{{color:#a05a00}} footer{{color:#777;font-size:11px;margin-top:24px}}
@media print{{.read{{break-inside:avoid}}}}
</style></head><body>
<h1>Timeout Card · {esc(team)}</h1>
<div class="sub">{esc(situation_label)} · {n} matching rounds · generated {date.today().isoformat()}</div>
<div class="bar"></div>{note}
<div class="stats">{stat_html}</div>
{read_html}
<footer>C9 TIMEOUT · Match data provided by GRID (Sky's The Limit 2026 hackathon license; aggregate output only).
Rates are team rounds in this situation; league = every other team in the same situation.</footer>
</body></html>"""


__all__ = ["timeout_card_html", "pct"]
