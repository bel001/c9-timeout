"""Self-contained HTML Timeout Card, ready to print or send to the coaching staff."""

from __future__ import annotations

import html
from datetime import date

from .analysis import Read, carryover_for, pct
from .backtest import trust_label
from .config import RIOT_NOTICE
from .i18n import t
from .ui import evidence_label


def timeout_card_html(team: str, situation_label: str, n: int, widened: list[str], stats: list[tuple[str, str]],
                      reads: list[Read], carryover: dict | None, lang: str = "en") -> str:
    esc = html.escape
    stat_html = "".join(f"<div class='stat'><div class='v'>{esc(v)}</div><div class='k'>{esc(k)}</div></div>"
                        for k, v in stats)
    read_html = ""
    for i, r in enumerate(reads, 1):
        headline, evidence, counter = r.text(lang)
        c = carryover_for(r.kind, carryover)
        trust = trust_label(c, lang) + (t(lang, "repeats", c=c) if c is not None else "")
        read_html += (
            f"<div class='read'><div class='h'>{i}. {esc(headline)}</div>"
            f"<div class='e'>{esc(evidence)}</div>"
            f"<div class='c'>{esc(t(lang, 'counter_word'))}: {esc(counter)}</div>"
            f"<div class='t'>{esc(t(lang, 'r_track', c=evidence_label(r, lang), t=trust))}</div></div>"
        )
    if not read_html:
        read_html = f"<p>{esc(t(lang, 'r_none'))}</p>"
    note = f"<p class='w'>{esc(t(lang, 'r_widened', w=', '.join(widened)))}</p>" if widened else ""
    title = t(lang, "r_title")
    sub = t(lang, "r_sub", label=situation_label, n=n, d=date.today().isoformat())
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>{esc(title)} · {esc(team)}</title>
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
<h1>{esc(title)} · {esc(team)}</h1>
<div class="sub">{esc(sub)}</div>
<div class="bar"></div>{note}
<div class="stats">{stat_html}</div>
{read_html}
<footer>{esc(t(lang, 'r_footer'))}<br>{esc(RIOT_NOTICE)}</footer>
</body></html>"""


__all__ = ["timeout_card_html", "pct"]
