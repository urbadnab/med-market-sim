#!/usr/bin/env python3
"""MODUŁ 7 — EXECUTIVE DASHBOARD HTML (Editorial Clinical Minimalism).

Generuje JEDEN samowystarczalny plik HTML: czyste inline SVG + lekki Vanilla JS (tooltipy, druk).
Bez zewnętrznych bibliotek JS/CSS; opcjonalne Google Fonts z eleganckim fallbackiem systemowym.

Użycie:
    python3 scripts/export_dashboard.py --demo --output reports/demo_executive_dashboard.html
    python3 scripts/export_dashboard.py --report wynik_full.json --output reports/dashboard.html
    python3 scripts/simulate_pricing.py --mode full --price-change-pct 25 --export-html reports/moj.html
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

PAPER, CARD, INK, HAIR = "#F9F9F7", "#FFFFFF", "#111111", "#E2E2DC"
RED, GREEN, MUTED = "#B91C1C", "#15803D", "#6B6B63"

DEMO_ARGV = [
    "--mode", "full", "--price-change-pct", "20", "--variable-cost", "70", "--market-size", "3000",
    "--shocks", "new-chain-500m",
    "--uses-ai-visuals", "--agency-campaign",
    "--promo-copy", ("Najlepsza klinika w mieście! Gwarantujemy 100% skuteczności i zabieg bez bólu. "
                     "Promocja -30% tylko do piątku, ostatnie 2 miejsca! Zobacz zdjęcia przed i po."),
]

CSS = """
:root{--paper:#F9F9F7;--card:#FFFFFF;--ink:#111111;--hair:#E2E2DC;--red:#B91C1C;--green:#15803D;--muted:#6B6B63}
*{box-sizing:border-box}
html{background:var(--paper)}
body{margin:0;color:var(--ink);font-family:'Plus Jakarta Sans',-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;font-size:14px;line-height:1.55;-webkit-font-smoothing:antialiased}
.wrap{max-width:1120px;margin:0 auto;padding:48px 32px 72px}
h1,h2,h3{font-family:'Instrument Serif',Georgia,'Times New Roman',serif;font-weight:400;letter-spacing:-.01em;margin:0}
h1{font-size:46px;line-height:1.05}
h2{font-size:28px;margin-bottom:6px}
h3{font-size:19px;margin-bottom:4px}
.mono,.kpi .v,table.t td.n,.tag,.sig{font-family:'JetBrains Mono',ui-monospace,Menlo,Consolas,monospace}
header{display:flex;justify-content:space-between;align-items:flex-end;gap:24px;border-bottom:1px solid var(--ink);padding-bottom:20px;margin-bottom:28px}
.eyebrow{font-family:'JetBrains Mono',ui-monospace,monospace;font-size:11px;text-transform:uppercase;letter-spacing:.14em;color:var(--muted);margin-bottom:10px}
.sub{color:var(--muted);max-width:640px;margin-top:10px}
button.print{font:500 12px 'JetBrains Mono',ui-monospace,monospace;background:var(--ink);color:#fff;border:1px solid var(--ink);padding:10px 14px;cursor:pointer;border-radius:2px}
button.print:hover{background:#fff;color:var(--ink)}
.kpis{display:grid;grid-template-columns:repeat(7,1fr);border:1px solid var(--hair);background:var(--card);margin-bottom:40px}
.kpi{padding:16px 14px;border-right:1px solid var(--hair)}
.kpi:last-child{border-right:0}
.kpi .l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);min-height:30px}
.kpi .v{font-size:19px;margin-top:8px;font-weight:500}
.kpi .d{font-size:11px;color:var(--muted);margin-top:2px}
.pos{color:var(--green)}.neg{color:var(--red)}
section{margin-bottom:44px;break-inside:avoid}
.card{background:var(--card);border:1px solid var(--hair);padding:22px 24px}
.lede{color:var(--muted);margin:0 0 16px;max-width:760px}
svg{display:block;width:100%;height:auto;font-family:'JetBrains Mono',ui-monospace,monospace}
svg text{font-size:10.5px;fill:var(--muted)}
.legend{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;margin:8px 0 12px}
.legend i{display:inline-block;width:18px;height:0;border-top:2px solid;vertical-align:middle;margin-right:6px}
.hp{fill:transparent;cursor:crosshair}
.hp:hover{fill:rgba(17,17,17,.05)}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:#fff;font:11.5px/1.5 'JetBrains Mono',ui-monospace,monospace;padding:8px 10px;border-radius:2px;display:none;max-width:280px;z-index:9;white-space:pre-line}
table.t{width:100%;border-collapse:collapse;font-size:12.5px}
table.t th{font-weight:500;text-align:left;font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);border-bottom:1px solid var(--ink);padding:8px 8px 8px 0}
table.t td{border-bottom:1px solid var(--hair);padding:9px 8px 9px 0;vertical-align:top}
table.heat{border-collapse:collapse;width:100%;font-size:12px}
table.heat th{font-weight:500;font-size:10px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);padding:6px 4px;text-align:center}
table.heat th.r{text-align:left;padding-right:10px;white-space:nowrap}
table.heat td{border:1px solid var(--paper);text-align:center;padding:12px 4px;font-family:'JetBrains Mono',ui-monospace,monospace;position:relative;height:56px}
table.heat td small{display:block;font-size:9.5px;opacity:.8}
table.heat td .rb{position:absolute;top:3px;right:4px;color:var(--red);font-size:10px;font-weight:600}
.pillars{display:grid;grid-template-columns:repeat(4,1fr);gap:0;border:1px solid var(--hair);margin:6px 0 18px}
.pillar{padding:14px;border-right:1px solid var(--hair)}.pillar:last-child{border-right:0}
.pillar .n{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
.pillar .s{font-family:'Instrument Serif',Georgia,serif;font-size:22px;margin:4px 0}
.pillar .ref{font-size:10.5px;color:var(--muted);font-family:'JetBrains Mono',ui-monospace,monospace}
.tag{font-size:10.5px;border:1px solid var(--hair);padding:2px 6px;border-radius:2px;white-space:nowrap}
.tag.r{color:var(--red);border-color:var(--red)}.tag.g{color:var(--green);border-color:var(--green)}
blockquote{margin:12px 0;padding:12px 16px;border-left:2px solid var(--green);background:var(--paper)}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.voices{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}
.voice{background:var(--card);border:1px solid var(--hair);padding:16px 18px;break-inside:avoid}
.voice .top{display:flex;justify-content:space-between;gap:10px;align-items:baseline}
.voice .nm{font-family:'Instrument Serif',Georgia,serif;font-size:20px}
.voice .m{font-family:'JetBrains Mono',ui-monospace,monospace;font-size:10.5px;color:var(--muted);margin:6px 0}
.voice .q{font-style:italic;margin:8px 0 0;color:#2b2b28}
.voice .dec{font-family:'JetBrains Mono',ui-monospace,monospace;font-size:11.5px;margin-top:8px}
footer{border-top:1px solid var(--hair);padding-top:16px;color:var(--muted);font-size:11.5px}
@media (max-width:900px){.kpis{grid-template-columns:repeat(2,1fr)}.cols,.voices,.pillars{grid-template-columns:1fr}.kpi{border-bottom:1px solid var(--hair)}h1{font-size:34px}}
@media print{
 html,body{background:#fff}.wrap{padding:0;max-width:none}
 button.print,#tip{display:none!important}
 .card,.kpis,.voice,.pillars{box-shadow:none}
 section{break-inside:avoid;page-break-inside:avoid;margin-bottom:22px}
 header{border-bottom:1px solid #000}
 a{color:inherit;text-decoration:none}
 @page{size:A4;margin:14mm}
}
"""

JS = """
(function(){
 var tip=document.getElementById('tip');
 function show(e){var t=e.currentTarget.getAttribute('data-tip');if(!t)return;tip.textContent=t;tip.style.display='block';move(e);}
 function move(e){var x=e.clientX+14,y=e.clientY+14,w=tip.offsetWidth,h=tip.offsetHeight;
  if(x+w>window.innerWidth-8)x=e.clientX-w-14;if(y+h>window.innerHeight-8)y=e.clientY-h-14;tip.style.left=x+'px';tip.style.top=y+'px';}
 function hide(){tip.style.display='none';}
 var els=document.querySelectorAll('[data-tip]');
 for(var i=0;i<els.length;i++){els[i].addEventListener('mouseenter',show);els[i].addEventListener('mousemove',move);els[i].addEventListener('mouseleave',hide);}
 var b=document.getElementById('printbtn');if(b){b.addEventListener('click',function(){window.print();});}
})();
"""


# --------------------------------------------------------------------------- helpers
def esc(x):
    return html.escape(str(x), quote=True)


def pln(x, signed=False):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return esc(x)
    s = "{:,.0f}".format(abs(v)).replace(",", " ")
    sign = "-" if v < 0 else ("+" if signed and v > 0 else "")
    return "%s%s zł" % (sign, s)


def nice_ticks(lo, hi, n=5):
    if hi - lo < 1e-9:
        return [lo]
    raw = (hi - lo) / n
    mag = 10 ** (len(str(int(raw))) - 1) if raw >= 1 else 1
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=raw)
    start = int(lo // step) * step
    ticks, v = [], start
    while v <= hi + step * 0.01:
        if v >= lo - step * 0.01:
            ticks.append(v)
        v += step
    return ticks


class Scale:
    def __init__(self, d0, d1, r0, r1):
        self.d0, self.d1, self.r0, self.r1 = d0, d1, r0, r1

    def __call__(self, v):
        if self.d1 == self.d0:
            return (self.r0 + self.r1) / 2
        return self.r0 + (v - self.d0) / (self.d1 - self.d0) * (self.r1 - self.r0)


def polyline(points, color, width=2, dash=None):
    d = " ".join("%.1f,%.1f" % p for p in points)
    return '<polyline points="%s" fill="none" stroke="%s" stroke-width="%s"%s stroke-linejoin="round" stroke-linecap="round"/>' % (
        d, color, width, (' stroke-dasharray="%s"' % dash) if dash else "")


# --------------------------------------------------------------------------- wykresy
def chart_sweep(sweep):
    rows = sweep["rows"]
    W, H, L, R, T, B = 940, 400, 78, 62, 20, 48
    pw, ph = W - L - R, H - T - B
    vals = [r["revenue"] for r in rows] + [r["ebitda"] for r in rows]
    lo, hi = min(0, min(vals)), max(vals) * 1.08
    ticks = nice_ticks(lo, hi, 5)
    lo, hi = min(lo, ticks[0]), max(hi, ticks[-1])
    y = Scale(lo, hi, T + ph, T)
    yu = Scale(0, 100, T + ph, T)
    xs = [r["change_pct"] for r in rows]
    x = Scale(min(xs), max(xs), L, L + pw)
    out = ['<svg viewBox="0 0 %d %d" role="img" aria-label="Price sweep: przychód, EBITDA i obłożenie grafiku">' % (W, H)]
    for t in ticks:
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s"/>' % (L, L + pw, y(t), y(t), HAIR))
        out.append('<text x="%d" y="%.1f" text-anchor="end">%s</text>' % (L - 8, y(t) + 3.5, "{:,.0f}".format(t).replace(",", " ")))
    for t in range(0, 101, 25):
        out.append('<text x="%d" y="%.1f" text-anchor="start">%d%%</text>' % (L + pw + 8, yu(t) + 3.5, t))
    if lo < 0:
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s" stroke-width="1.2"/>' % (L, L + pw, y(0), y(0), INK))
    for r in rows:
        if r["change_pct"] % 10 == 0:
            out.append('<text x="%.1f" y="%d" text-anchor="middle">%+d%%</text>' % (x(r["change_pct"]), H - 26, r["change_pct"]))
    out.append('<text x="%d" y="%d" text-anchor="middle">zmiana ceny względem bazowej (PLN / miesiąc po lewej, obłożenie %% po prawej)</text>' % (L + pw / 2, H - 6))
    out.append(polyline([(x(r["change_pct"]), y(r["revenue"])) for r in rows], INK, 2))
    out.append(polyline([(x(r["change_pct"]), y(r["ebitda"])) for r in rows], GREEN, 2.4))
    out.append(polyline([(x(r["change_pct"]), yu(r["utilization_pct"])) for r in rows], MUTED, 1.6, "5 4"))
    rs, es = sweep["revenue_sweet_spot"], sweep["ebitda_sweet_spot"]
    step = (x(xs[1]) - x(xs[0])) if len(xs) > 1 else 20
    for r in rows:
        tip = "%+d%%  (cena %s)\nPrzychód: %s\nEBITDA: %s\nZysk/godz. fotela: %s\nObłożenie: %.1f%%\nUdział kliniki: %.1f%%" % (
            r["change_pct"], pln(r["price"]), pln(r["revenue"]), pln(r["ebitda"]), pln(r["profit_per_chair_hour_pln"]),
            r["utilization_pct"], r["our_share_pct"])
        out.append('<rect class="hp" x="%.1f" y="%d" width="%.1f" height="%d" data-tip="%s"/>' % (x(r["change_pct"]) - step / 2, T, step, ph, esc(tip)))
    same = rs["change_pct"] == es["change_pct"]
    out.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="%s" stroke-dasharray="2 3"/>' % (x(rs["change_pct"]), x(rs["change_pct"]), T, T + ph, INK))
    out.append('<circle cx="%.1f" cy="%.1f" r="6" fill="%s" stroke="#fff" stroke-width="2"/>' % (x(rs["change_pct"]), y(rs["revenue"]), INK))
    out.append('<text x="%.1f" y="%.1f" text-anchor="middle" style="fill:%s;font-weight:600">Revenue Sweet Spot%s</text>' % (
        x(rs["change_pct"]), y(rs["revenue"]) - 12, INK, " = EBITDA" if same else ""))
    if not same:
        out.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="%s" stroke-dasharray="2 3"/>' % (x(es["change_pct"]), x(es["change_pct"]), T, T + ph, GREEN))
    out.append('<path d="M%.1f %.1f l7 7 l-7 7 l-7 -7 z" fill="%s" stroke="#fff" stroke-width="2"/>' % (x(es["change_pct"]), y(es["ebitda"]) - 7, GREEN))
    out.append('<text x="%.1f" y="%.1f" text-anchor="middle" style="fill:%s;font-weight:600">EBITDA / Chair-Hour Sweet Spot</text>' % (
        x(es["change_pct"]), y(es["ebitda"]) + 26, GREEN))
    out.append("</svg>")
    return "".join(out)


def chart_forecast(fc):
    months = fc["monthly"]
    W, H, L, R, T = 940, 430, 78, 62, 20
    ph1, gap, ph2, B = 250, 34, 70, 44
    pw = W - L - R
    eb = [m["ebitda"] for m in months]
    lo, hi = min(0, min(eb)) * 1.1, max(0, max(eb)) * 1.15 or 1
    ticks = nice_ticks(lo, hi, 4)
    lo, hi = min(lo, ticks[0]), max(hi, ticks[-1])
    y = Scale(lo, hi, T + ph1, T)
    rmin, rmax = 3.5, 5.0
    yr = Scale(rmin, rmax, T + ph1, T)
    n = len(months)
    x = Scale(0.5, n + 0.5, L, L + pw)
    bw = pw / n * 0.46
    out = ['<svg viewBox="0 0 %d %d" role="img" aria-label="Trajektoria 12 miesięcy: EBITDA, ocena Google, churn">' % (W, H)]
    for t in ticks:
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s"/>' % (L, L + pw, y(t), y(t), HAIR))
        out.append('<text x="%d" y="%.1f" text-anchor="end">%s</text>' % (L - 8, y(t) + 3.5, "{:,.0f}".format(t).replace(",", " ")))
    for t in (3.5, 4.0, 4.5, 5.0):
        out.append('<text x="%d" y="%.1f">%.1f★</text>' % (L + pw + 8, yr(t) + 3.5, t))
    out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s" stroke-dasharray="2 3"/>' % (L, L + pw, yr(4.5), yr(4.5), RED))
    out.append('<text x="%d" y="%.1f" style="fill:%s">próg 4.5★</text>' % (L + 4, yr(4.5) - 4, RED))
    out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s"/>' % (L, L + pw, y(0), y(0), INK))
    for m in months:
        cx = x(m["month"])
        col = GREEN if m["ebitda"] >= 0 else RED
        y0, y1 = y(0), y(m["ebitda"])
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" opacity=".78"/>' % (cx - bw / 2, min(y0, y1), bw, abs(y1 - y0), col))
    out.append(polyline([(x(m["month"]), yr(m["google_rating"])) for m in months], INK, 2.4))
    for m in months:
        out.append('<circle cx="%.1f" cy="%.1f" r="3.4" fill="%s" stroke="#fff" stroke-width="1.5"/>' % (x(m["month"]), yr(m["google_rating"]), INK))
    # panel churnu
    top2 = T + ph1 + gap
    yc = Scale(0, 100, top2 + ph2, top2)
    out.append('<text x="%d" y="%d">skumulowany churn</text>' % (L, top2 - 8))
    for t in (0, 50, 100):
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s"/>' % (L, L + pw, yc(t), yc(t), HAIR))
        out.append('<text x="%d" y="%.1f" text-anchor="end">%d%%</text>' % (L - 8, yc(t) + 3.5, t))
    out.append(polyline([(x(m["month"]), yc(m["churn_cum_pct"])) for m in months], RED, 2))
    for m in months:
        out.append('<text x="%.1f" y="%d" text-anchor="middle">M%d</text>' % (x(m["month"]), H - 20, m["month"]))
    step = pw / n
    for m in months:
        tip = ("Miesiąc %d\nEBITDA: %s (skum. %s)\nPrzychód: %s\nOcena Google: %.2f★ (%d opinii, 1★ skum.: %.1f)\n"
               "Churn skum.: %.1f%%\nCAC efektywny: %s") % (
            m["month"], pln(m["ebitda"]), pln(m["cum_ebitda"]), pln(m["revenue"]), m["google_rating"], m["google_reviews"],
            m["one_star_cum"], m["churn_cum_pct"], pln(m["effective_cac"]))
        out.append('<rect class="hp" x="%.1f" y="%d" width="%.1f" height="%d" data-tip="%s"/>' % (x(m["month"]) - step / 2, T, step, top2 + ph2 - T, esc(tip)))
    out.append("</svg>")
    return "".join(out)


def heat_html(hm):
    rows = ['<table class="heat"><thead><tr><th class="r"></th>%s</tr></thead><tbody>' % "".join("<th>%s</th>" % esc(c) for c in hm["cols"])]
    for name, cells in zip(hm["rows"], hm["cells"]):
        tds = []
        for ci, c in enumerate(cells):
            conv = c["conversion_pct"]
            if c["patients"] == 0:
                bg, fg = "#EFEFEA", MUTED
            else:
                a = min(0.9, 0.08 + conv / 100.0 * 0.85)
                bg, fg = "rgba(21,128,61,%.2f)" % a, ("#fff" if a > 0.55 else INK)
            badge = '<span class="rb">●%d</span>' % c["outraged"] if c["outraged"] else ""
            tip = "%s × %s\nPacjentów: %d\nKonwersja do naszej kliniki: %.0f%%\nZbuntowanych (1★): %d" % (name, hm["cols"][ci], c["patients"], conv, c["outraged"])
            tds.append('<td style="background:%s;color:%s" data-tip="%s">%s%.0f%%<small>n=%d</small></td>' % (bg, fg, esc(tip), badge, conv, c["patients"]))
        rows.append('<tr><th class="r">%s</th>%s</tr>' % (esc(name), "".join(tds)))
    rows.append("</tbody></table>")
    return "".join(rows)


def compliance_html(c):
    if not c:
        return '<p class="lede">Brak audytowanego komunikatu — uruchom z <span class="mono">--promo-copy</span> lub <span class="mono">--uses-ai-visuals</span>.</p>'
    names = {"UoDL": "Art. 14 UoDL + 147a §2 KW", "KEL": "Art. 71 KEL (2025)", "META": "Meta Ads — Zdrowie", "AI_ACT": "Art. 50 AI Act (2026)"}
    pil = []
    for k in ("UoDL", "KEL", "META", "AI_ACT"):
        p = c["pillars"][k]
        ok = p["status"].startswith("zgodne")
        pil.append('<div class="pillar"><div class="n">%s</div><div class="s %s">%s</div><span class="tag %s">%s pkt</span></div>' % (
            esc(names[k]), "pos" if ok else "neg", esc(p["status"]), "g" if ok else "r", p["points"]))
    vio = "".join("<tr><td>%s</td><td class='n'>„%s”</td><td class='sig' style='font-size:11px'>%s</td><td><span class='tag %s'>%s</span></td><td>%s</td></tr>" % (
        esc(v["pillar"]), esc(v["matched"]), esc(v["legal_ref"]), "r" if v["severity"] in ("krytyczne", "wysokie") else "", esc(v["severity"]), esc(v["safe_alternative"]))
        for v in c["violations"])
    r, ra = c["roi"], c.get("risk_adjusted")
    kv = [("Compliance Score", "%d/100" % c["compliance_score"]), ("Blokada Meta Ads", "%.1f%%" % c["meta_ban_probability_pct"]),
          ("Oczekiwany koszt ryzyka", pln(c["risk"]["expected_cost_pln"])), ("Maks. ekspozycja", pln(c["risk"]["max_exposure_pln"])),
          ("ROI naiwny", "%.0f%%" % r["roi_pct"]), ("Risk-Adjusted ROI", "%.0f%%" % r["risk_adjusted_roi_pct"])]
    if ra:
        kv.append(("Risk-Adjusted EBITDA (12 m)", pln(ra["risk_adjusted_ebitda_pln"])))
    kvh = "".join('<div><div class="eyebrow" style="margin:0">%s</div><div class="mono" style="font-size:16px">%s</div></div>' % (esc(a), b) for a, b in kv)
    return ('<div class="pillars">%s</div><div style="display:grid;grid-template-columns:repeat(%d,1fr);gap:14px;margin-bottom:18px">%s</div>'
            '<table class="t"><thead><tr><th>Filar</th><th>Fraza</th><th>Podstawa</th><th>Waga</th><th>Bezpieczny zamiennik</th></tr></thead><tbody>%s</tbody></table>'
            '<h3 style="margin-top:20px">Bezpieczne przepisanie komunikatu</h3><blockquote>%s</blockquote>'
            '<p class="sig" style="font-size:11px;color:%s">%s Stan prawny przyjęty w modelu: %s.</p>') % (
        "".join(pil), len(kv), kvh, vio or "<tr><td colspan=5>Brak naruszeń.</td></tr>", esc(c.get("safe_rewrite") or "—"), MUTED, esc(c["disclaimer"]), esc(c["legal_basis_date"]))


def voices_html(voices):
    cards = []
    for v in voices:
        m = v["metrics"]
        dec = {"our_clinic": "zostaje u nas", "drop_out_nfz": "wraca do NFZ / rezygnuje"}.get(v["decision"], "→ %s" % v["decision"])
        flag = ' <span class="tag r">1★ bunt</span>' if v["outrage"] else ""
        paid = ' <span class="tag">zapłacił z bólu, odejdzie</span>' if v["paid_once"] else ""
        cards.append(
            '<div class="voice"><div class="top"><div class="nm">%s</div><span class="tag">%s</span></div>'
            '<div class="m">%s · %d l. · %s · klasa %s · pilność %d</div>'
            '<div class="m">WTP %s · cena→ %d · Veblen %d · bunt %d · koszt zmiany %d · WOM %d</div>'
            '<div class="dec">Decyzja: <b>%s</b>%s%s</div><div class="m">Czynniki: %s</div><p class="q">„%s”</p></div>' % (
                esc(v["name"]), esc(v["tag"]), esc(v["id"]), v["age"], esc(v["wealth_tier"]), esc(v["condition_class"]), v["urgency_score"],
                pln(m["max_wtp_pln"]), m["price_sensitivity"], m["veblen_effect"], m["moral_outrage_risk"], m["switching_friction"], m["wom_multiplier"],
                esc(dec), flag, paid, esc(v["why"] or "—"), esc(v["monologue"])))
    return '<div class="voices">%s</div>' % "".join(cards)


def kpi_html(k, report):
    def tile(label, value, sub="", cls=""):
        return '<div class="kpi"><div class="l">%s</div><div class="v %s">%s</div><div class="d">%s</div></div>' % (esc(label), cls, value, sub)

    s = report["forecast"]["summary"]
    cs = k["compliance_score"]
    return '<div class="kpis">%s</div>' % "".join([
        tile("Przychód (12 m)", pln(k["revenue_12m"])),
        tile("EBITDA (12 m)", pln(k["ebitda_12m"]), "baseline %s" % pln(s["baseline_ebitda_12m"]), "pos" if k["ebitda_12m"] >= 0 else "neg"),
        tile("Zysk / godz. fotela", pln(k["profit_per_chair_hour_pln"]), "M1, po zmianie ceny", "pos" if k["profit_per_chair_hour_pln"] >= 0 else "neg"),
        tile("Obłożenie grafiku", "%.1f%%" % k["utilization_pct"], "M1"),
        tile("Ocena Google (M12)", "%.2f★" % k["google_rating_12m"], "min %.2f★ · start %.1f★" % (s["rating_min"], s["rating_start"]), "neg" if k["google_rating_12m"] < 4.5 else "pos"),
        tile("Risk-Adj. EBITDA", pln(k["risk_adjusted_ebitda_12m"]), "po koszcie ryzyka prawnego", "pos" if k["risk_adjusted_ebitda_12m"] >= 0 else "neg"),
        tile("Compliance Score", ("%d/100" % cs) if cs is not None else "—", "4 filary prawne", "" if cs is None else ("pos" if cs >= 90 else "neg")),
    ])


# --------------------------------------------------------------------------- całość
def render_html(report):
    sc = report["scenario"]
    k = report["kpis"]
    sw, fc = report["sweep"], report["forecast"]
    s = fc["summary"]
    shocks = ", ".join(x["shock"] for x in report.get("shocks", [])) or "brak"
    rs, es = sw["revenue_sweet_spot"], sw["ebitda_sweet_spot"]
    if rs["change_pct"] == es["change_pct"]:
        sweet = "Oba optima leżą w tym samym punkcie (%+d%%, cena %s)." % (es["change_pct"], pln(es["price"]))
    else:
        sweet = ("Pogoń za obrotem (%+d%%, %s) daje przychód %s, ale optimum zysku (%+d%%, %s) to EBITDA %s — różnica %s miesięcznie przy %+.0f wizytach."
                 % (rs["change_pct"], pln(rs["price"]), pln(rs["revenue"]), es["change_pct"], pln(es["price"]), pln(es["ebitda"]), pln(es["ebitda"] - rs["ebitda"]), es["visits"] - rs["visits"]))
    base_p, new_p = report["baseline"]["pnl"], report["new_price"]["pnl"]
    parts = [
        "<!DOCTYPE html>",
        '<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
        "<title>med-market-sim — Executive Dashboard</title>",
        '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif&amp;family=JetBrains+Mono:wght@400;500&amp;family=Plus+Jakarta+Sans:wght@400;500;600&amp;display=swap" rel="stylesheet">',
        "<style>%s</style></head><body><div class=\"wrap\">" % CSS,
        '<header><div><div class="eyebrow">med-market-sim v%s · Executive Dashboard · %s</div><h1>Rynek, kasa i zgodność</h1>'
        '<p class="sub">Zmiana ceny bazowej %s → %s (<b>%+.0f%%</b>), komunikacja %s, szoki: %s. Symulacja 250 syntetycznych pacjentów, skala rynku %s pacjentów.</p></div>'
        '<button class="print" id="printbtn" type="button">[Drukuj / Zapisz PDF]</button></header>' % (
            esc(report["meta"]["version"]), esc(report["meta"]["generated"]), pln(sc["base_price"]), pln(sc["new_price"]), report["price_change_pct"],
            "transparentna" if sc["transparent_comms"] else "standardowa", esc(shocks), "{:,.0f}".format(report["new_price"]["scale"] * 250).replace(",", " ")),
        kpi_html(k, report),
        '<section><h2>Price Sweep: przychód vs EBITDA vs obłożenie</h2><p class="lede">%s Najedź kursorem na wykres, aby zobaczyć wartości.</p><div class="card">'
        '<div class="legend"><span><i style="border-color:%s"></i>Przychód</span><span><i style="border-color:%s"></i>EBITDA</span><span><i style="border-color:%s;border-top-style:dashed"></i>Obłożenie grafiku</span><span>● Revenue Sweet Spot ◆ EBITDA Sweet Spot</span></div>%s'
        '<p class="mono" style="font-size:11.5px;color:%s;margin:10px 0 0">Obecnie: przychód %s → %s, EBITDA %s → %s, zysk/godz. fotela %s → %s.</p></div></section>' % (
            esc(sweet), INK, GREEN, MUTED, chart_sweep(sw), MUTED, pln(base_p["revenue"]), pln(new_p["revenue"]), pln(base_p["ebitda"]), pln(new_p["ebitda"]),
            pln(base_p["profit_per_chair_hour_pln"]), pln(new_p["profit_per_chair_hour_pln"])),
        '<section><h2>12 miesięcy: ocena Google Maps, EBITDA i churn</h2><p class="lede">Ocena spada z %.1f★ do %.2f★ (min), zbuntowanych: %d (w tym %d pacjentów Klasy A, którzy zapłacili z bólu i odejdą na stałe). '
        'Skumulowany churn bazy: %.1f%%. Szczytowy koszt pozyskania pacjenta: %s.</p><div class="card">'
        '<div class="legend"><span><i style="border-color:%s"></i>EBITDA / mies. (słupki)</span><span><i style="border-color:%s"></i>Ocena Google ★ (oś prawa)</span><span><i style="border-color:%s"></i>Churn skumulowany</span></div>%s</div></section>' % (
            s["rating_start"], s["rating_min"], s["outraged_patients"], s["class_a_pain_payers"], s["churn_final_pct"], pln(s["peak_effective_cac"]), GREEN, INK, RED, chart_forecast(fc)),
        '<section><h2>Mapa ciepła: profile moralne × zamożność</h2><p class="lede">Kolor = konwersja do naszej kliniki po zmianie ceny; czerwona kropka z liczbą = pacjenci, którzy odpalili bunt moralny i opinię 1★.</p><div class="card">%s</div></section>' % heat_html(report["heatmap"]),
        '<section><h2>Karta audytu Compliance Gatekeeper</h2><p class="lede">Cztery filary: UoDL, KEL, Meta Ads, AI Act — wraz z Risk-Adjusted ROI i rekomendacją przepisania.</p><div class="card">%s</div></section>' % compliance_html(report.get("compliance")),
        '<section><h2>Głos pacjenta</h2><p class="lede">10 najbardziej reprezentatywnych pacjentów tej symulacji: zbuntowani, przejęci od konkurencji, lojalni mimo podwyżki oraz skrajne przypadki Veblena i bólu.</p>%s</section>' % voices_html(report["voices"]),
        '<footer>Model syntetyczny — wyniki są symulacją opartą na założeniach (patrz README), nie prognozą finansową. Warstwa prawna ma charakter heurystyczny i nie jest poradą prawną. '
        'Wygenerowano przez med-market-sim v%s.</footer></div><div id="tip"></div><script>%s</script></body></html>' % (esc(report["meta"]["version"]), JS),
    ]
    return "\n".join(parts)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Eksport Executive Dashboard HTML")
    ap.add_argument("--report", help="JSON z trybu full (simulate_pricing.py --mode full)")
    ap.add_argument("--demo", action="store_true", help="zbuduj demo (podwyżka +20%%, wadliwy tekst promocji, szok new-chain-500m)")
    ap.add_argument("--output", default=str(ROOT / "reports" / "executive_dashboard.html"))
    args = ap.parse_args(argv)
    if args.report:
        report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    else:
        import simulate_pricing
        sargs = simulate_pricing.parse_args(DEMO_ARGV)
        report = simulate_pricing.run(sargs)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(report), encoding="utf-8")
    print(str(out.resolve()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
