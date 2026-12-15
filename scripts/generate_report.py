#!/usr/bin/env python3
"""Generator raportu Markdown do terminala (tabele + wykresy ASCII) z JSON-a simulate_pricing.py.

Użycie:
    python3 scripts/simulate_pricing.py --mode price --sweep | python3 scripts/generate_report.py
    python3 scripts/generate_report.py wynik.json
    python3 scripts/simulate_pricing.py --mode full --format md
"""
from __future__ import annotations

import json
import sys
from typing import Any, Dict, List


def pln(x: Any) -> str:
    try:
        return "{:,.0f} zł".format(float(x)).replace(",", " ")
    except (TypeError, ValueError):
        return str(x)


def bar(value: float, vmax: float, width: int = 28, char: str = "█") -> str:
    if vmax <= 0:
        return ""
    n = int(round(max(0.0, value) / vmax * width))
    return char * n


def table(headers: List[str], rows: List[List[Any]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def sparkline(values: List[float], lo: float = None, hi: float = None) -> str:
    blocks = "▁▂▃▄▅▆▇█"
    if not values:
        return ""
    lo = min(values) if lo is None else lo
    hi = max(values) if hi is None else hi
    span = (hi - lo) or 1.0
    return "".join(blocks[min(7, max(0, int((v - lo) / span * 7.999)))] for v in values)


# --------------------------------------------------------------------------- sekcje
def sec_price(r: Dict[str, Any]) -> str:
    b, n = r["baseline"], r["new_price"]
    sc = r["scenario"]
    out = ["## Symulacja cenowa + CFO / Capacity",
           "Cena bazowa **%s** → nowa **%s** (%+.1f%%), komunikacja: %s." % (
               pln(sc["base_price"]), pln(sc["new_price"]), r["price_change_pct"],
               "transparentna" if sc["transparent_comms"] else "standardowa")]
    if r.get("shocks"):
        out.append("Szoki: " + "; ".join(s["shock"] for s in r["shocks"]))
    rows = []
    for label, key in (("Przychód", "revenue"), ("Prowizje lekarzy", "doctor_commission"), ("Koszty zmienne", "variable_costs"),
                       ("Marża brutto", "gross_margin"), ("Koszty stałe", "fixed_costs"), ("**EBITDA**", "ebitda"),
                       ("Zysk / godz. fotela", "profit_per_chair_hour_pln")):
        rows.append([label, pln(b["pnl"][key]), pln(n["pnl"][key])])
    rows.append(["Wizyty zrealizowane", b["pnl"]["delivered_visits"], n["pnl"]["delivered_visits"]])
    rows.append(["Obłożenie grafiku", "%.1f%%" % b["pnl"]["utilization_pct"], "%.1f%%" % n["pnl"]["utilization_pct"]])
    rows.append(["Nadwyżka popytu (overflow)", b["pnl"]["overflow_patients"], n["pnl"]["overflow_patients"]])
    rows.append(["Czas oczekiwania (dni)", b["effective_wait_days"], n["effective_wait_days"]])
    rows.append(["Udział naszej kliniki", "%.1f%%" % b["our_share_pct"], "%.1f%%" % n["our_share_pct"]])
    out.append(table(["Pozycja", "Przed", "Po"], rows))
    o = r.get("outrage")
    if o:
        out.append("**Bunt moralny:** %s zbuntowanych (ważone), w tym %d pacjentów Klasy A, którzy zapłacili z bólu, a odejdą na stałe (1★)."
                   % (o["outraged_weighted"], o["class_a_pain_payers"]))
    d = r.get("delta")
    if d:
        out.append("**Δ EBITDA:** %s | **Δ zysk/godz. fotela:** %s | **Δ wizyty:** %+.1f" % (pln(d["ebitda"]), pln(d["profit_per_chair_hour_pln"]), d["visits"]))
    if "sweep" in r:
        out.append(sec_sweep(r["sweep"]))
    return "\n\n".join(out)


def sec_sweep(sw: Dict[str, Any]) -> str:
    rows = sw["rows"]
    rmax = max(x["revenue"] for x in rows) or 1
    emax = max(abs(x["ebitda"]) for x in rows) or 1
    rs, es = sw["revenue_sweet_spot"], sw["ebitda_sweet_spot"]
    lines = ["### Price sweep (-40% … +60%)", "```", "zmiana  cena   przychód                       EBITDA"]
    for x in rows:
        mark = ""
        if x["change_pct"] == rs["change_pct"]:
            mark += " ◄ Revenue Sweet Spot"
        if x["change_pct"] == es["change_pct"]:
            mark += " ◄ EBITDA Sweet Spot"
        eb = ("-" + bar(-x["ebitda"], emax, 14, "▒")) if x["ebitda"] < 0 else bar(x["ebitda"], emax, 14, "▓")
        lines.append("%+4d%%  %5.0f  %-28s  %-15s%s" % (x["change_pct"], x["price"], bar(x["revenue"], rmax), eb, mark))
    lines.append("```")
    g = sw["gap"]
    if rs["change_pct"] == es["change_pct"]:
        lines.append("**Wspólne optimum** przy %+d%% (cena %s): przychód %s, EBITDA %s." % (es["change_pct"], pln(es["price"]), pln(es["revenue"]), pln(es["ebitda"])))
    else:
        lines.append("**Revenue Sweet Spot:** %+d%% (%s) → przychód %s, EBITDA %s." % (rs["change_pct"], pln(rs["price"]), pln(rs["revenue"]), pln(rs["ebitda"])))
        lines.append("**EBITDA / Chair-Hour Sweet Spot:** %+d%% (%s) → przychód %s, EBITDA %s, zysk/godz. fotela %s." % (
            es["change_pct"], pln(es["price"]), pln(es["revenue"]), pln(es["ebitda"]), pln(es["profit_per_chair_hour_pln"])))
        lines.append("Pogoń za obrotem kosztuje: %s EBITDA miesięcznie względem optimum zysku (różnica wolumenu: %+.1f wizyt)." % (pln(g["ebitda_gained_pln"]), g["visits_diff"]))
    return "\n".join(lines)


def sec_forecast(r: Dict[str, Any]) -> str:
    fc = r["forecast"]
    s = fc["summary"]
    rows = [[m["month"], pln(m["revenue"]), pln(m["ebitda"]), pln(m["cum_ebitda"]), "%.2f★" % m["google_rating"], m["one_star_cum"],
             "%.1f%%" % m["churn_cum_pct"], pln(m["effective_cac"])] for m in fc["monthly"]]
    out = ["## Symulacja 12-miesięczna",
           table(["M", "Przychód", "EBITDA", "EBITDA skum.", "Google", "1★ skum.", "Churn skum.", "CAC"], rows),
           "Ocena Google: `%s`  (start %.1f★ → min %.2f★ → M12 %.2f★)" % (sparkline([m["google_rating"] for m in fc["monthly"]], 3.5, 5.0), s["rating_start"], s["rating_min"], s["rating_final"]),
           "EBITDA 12 m: **%s** (baseline bez zmiany: %s, Δ %s). Zbuntowanych: %d (w tym %d z Klasy A). Śr. LTV: %s." % (
               pln(s["ebitda_12m"]), pln(s["baseline_ebitda_12m"]), pln(s["ebitda_delta_vs_baseline_12m"]), s["outraged_patients"], s["class_a_pain_payers"], pln(s["avg_ltv_pln"])),
           "### LTV per klasa", table(["Klasa", "Pacjenci", "Kontrybucja 12 m", "LTV 12 m"],
                                      [[c, v["patients_served"], pln(v["contribution_12m_pln"]), pln(v["ltv_12m_pln"])] for c, v in fc["ltv_by_class"].items()])]
    return "\n\n".join(out)


def sec_compliance(c: Dict[str, Any]) -> str:
    out = ["## Audyt Compliance Gatekeeper (stan prawny: %s)" % c["legal_basis_date"],
           "**Compliance Score: %d/100 — %s.** Prawdopodobieństwo blokady Meta Ads: %.1f%%." % (c["compliance_score"], c["verdict"], c["meta_ban_probability_pct"])]
    out.append(table(["Filar", "Status", "Punkty"], [[k, v["status"], v["points"]] for k, v in c["pillars"].items()]))
    if c["violations"]:
        out.append(table(["Filar", "Fraza", "Podstawa", "Waga", "Bezpieczny zamiennik"],
                         [[v["pillar"], "„%s”" % v["matched"], v["legal_ref"], v["severity"], v["safe_alternative"]] for v in c["violations"]]))
    r = c["roi"]
    out.append("Koszt ryzyka (oczekiwany): **%s** (maks. ekspozycja %s). ROI naiwny %.0f%% → **Risk-Adjusted ROI %.0f%%**." % (
        pln(c["risk"]["expected_cost_pln"]), pln(c["risk"]["max_exposure_pln"]), r["roi_pct"], r["risk_adjusted_roi_pct"]))
    if "risk_adjusted" in c:
        out.append("EBITDA 12 m: %s → **Risk-Adjusted EBITDA: %s**." % (pln(c["risk_adjusted"]["ebitda_pln"]), pln(c["risk_adjusted"]["risk_adjusted_ebitda_pln"])))
    if c.get("safe_rewrite"):
        out.append("**Bezpieczne przepisanie (wersja robocza do akceptacji prawnika):**\n> " + c["safe_rewrite"])
    out.append("_%s_" % c["disclaimer"])
    return "\n\n".join(out)


def sec_offer(o: Dict[str, Any]) -> str:
    m = o["mode"]
    out = ["## Architektura ofert — %s" % m]
    if m == "tiers":
        a, b = o["without_decoy"], o["with_decoy"]
        out.append(table(["Metryka", "Bez wabika (2 pakiety)", "3 pakiety (Decoy)"], [
            ["ARPU / kupujący", pln(a["arpu_per_buyer_pln"]), pln(b["arpu_per_buyer_pln"])],
            ["Kupujący", "%.1f%%" % a["buyers_pct"], "%.1f%%" % b["buyers_pct"]],
            ["Przychód (skala rynku)", pln(a["revenue_pln"]), pln(b["revenue_pln"])]]))
        out.append(table(["Pakiet", "Udział bez wabika", "Udział z wabikiem"], [[k, "%.1f%%" % a["share_pct"].get(k, 0), "%.1f%%" % b["share_pct"].get(k, 0)] for k in b["share_pct"]]))
        out.append("**Wzrost ARPU: %+.1f%%**, przychodu: %+.1f%%. Kanibalizacja: %s." % (o["arpu_lift_pct"], o["revenue_lift_pct"], o["cannibalization"]))
    elif m == "bundling":
        a, u = o["all_inclusive"], o["unbundled"]
        out.append(table(["Metryka", "All-inclusive", "Rozbicie ceny"], [
            ["Konwersja", "%.1f%%" % a["conversion_pct"], "%.1f%%" % u["conversion_pct"]],
            ["Średni koszyk", pln(a["avg_basket_pln"]), pln(u["avg_basket_pln"])],
            ["Przychód (skala rynku)", pln(a["revenue_pln"]), pln(u["revenue_pln"])]]))
        out.append("Backlash „ukrytych dopłat”: %.1f%% pacjentów. Sceptycy/Wolnorynkowcy: %s. **Wygrywa: %s.**" % (u["hidden_fee_backlash_pct_of_patients"], o["sceptics_and_free_marketeers"], o["winner_by_revenue"]))
    elif m == "subscription":
        out.append("Abonament %s/mies.: adopcja **%.1f%%** (%s), MRR **%s**, ARR **%s**." % (pln(o["fee_pln_month"]), o["adoption_pct"], o["adoption_by_class_pct"], pln(o["mrr_pln"]), pln(o["arr_pln"])))
        out.append(table(["Klasa", "Adoptanci", "LTV FFS 12 m", "LTV abonament 12 m", "CV FFS"], [[c, v["adopters"], pln(v["ltv_ffs_12m_pln"]), pln(v["ltv_subscription_12m_pln"]), v["revenue_cv_ffs"]] for c, v in o["ltv_stabilization"].items()]))
    else:
        rows = []
        for k, v in o["variants"].items():
            rows.append([k, v["compliance_score"], "%.1f%%" % v["churn_pct"], v["one_star_total"], "%.2f★" % v["rating_final"], pln(v["ebitda_12m"]), pln(v["risk_adjusted_ebitda_12m"])])
        out.append(table(["Wariant", "Compliance", "Churn", "1★", "Google M12", "EBITDA 12 m", "Risk-adj. EBITDA"], rows))
        out.append("**Wygrywa wariant %s.** Δ(B−A): %s" % (o["winner"], o["delta_B_minus_A"]))
    if o.get("insight"):
        out.append("_%s_" % o["insight"])
    return "\n\n".join(out)


def sec_calibration(c: Dict[str, Any]) -> str:
    st = c["stats"]
    out = ["## Kalibracja lokalna (%s)" % c["mode"],
           "Suma wag: %s, zakres %s–%s, efektywna próba %s (%s%% różnorodności). Zapisano: `%s`" % (st["sum_weights"], st["min_weight"], st["max_weight"], st["effective_sample_size"], st["diversity_pct"], c.get("saved_to", "-"))]
    if "fit" in c:
        out.append("IPF: %d iteracji, błąd brzegowy %.1f%% (rozkład jednostajny: %.1f%%)." % (c["fit"]["iterations"], c["fit"]["max_abs_marginal_error"] * 100, c["fit"]["uniform_max_abs_marginal_error"] * 100))
    return "\n\n".join(out)


def sec_wargame(w: Dict[str, Any]) -> str:
    out = ["## Wojna cenowa (%d konkurentów, %d tury)" % (w["n_competitors"], len(w["rounds"]))]
    for r in w["rounds"]:
        out.append("### Tura %d — ruchy konkurentów: %s" % (r["round"], r["competitor_prices"]))
        out.append(table(["Odpowiedź", "Cena", "EBITDA", "Udział", "Obłożenie"], [
            [("**%s**" % o["response"]) if o["response"] == r["chosen"] else o["response"], pln(o["price"]), pln(o["ebitda"]), "%.1f%%" % o["our_share_pct"], "%.1f%%" % o["utilization_pct"]] for o in r["options"]]))
    s = w["summary"]
    out.append("Strategia: %s. EBITDA skumulowana: %s vs bierne trzymanie ceny %s → **wartość kontrofensywy %s**." % (" → ".join(s["strategy"]), pln(s["cum_ebitda_counteroffensive"]), pln(s["cum_ebitda_passive_hold"]), pln(s["value_of_counteroffensive_pln"])))
    out.append("_%s_" % w["insight"])
    return "\n\n".join(out)


def sec_cohort(r: Dict[str, Any]) -> str:
    out = ["## Segmentacja i wywiady fokusowe"]
    cls = r["overview"]["condition_class"]
    out.append(table(["Klasa", "N", "Nasza klinika", "Konkurent", "NFZ", "Zbuntowani"], [[k, v["n"], "%.1f%%" % v["our_clinic_pct"], "%.1f%%" % v["competitor_pct"], "%.1f%%" % v["nfz_pct"], v["outraged"]] for k, v in cls.items()]))
    for iv in r["interviews"]:
        out.append("### %s — %s (%s)\n**Decyzja:** `%s` | flagi: %s" % (iv["id"], iv["name"], iv["profile"], iv["decision"], iv["flags"]))
        for q, a in iv["answers"].items():
            out.append("**%s**\n> %s" % (q, a))
    return "\n\n".join(out)


def sec_voices(v: List[Dict[str, Any]]) -> str:
    return "## Głos pacjenta\n" + table(["Typ", "Pacjent", "Decyzja", "Dlaczego"], [[x["tag"], "%s (%s, %d l., %s)" % (x["name"], x["condition_class"], x["age"], x["wealth_tier"]), x["decision"], x["why"]] for x in v])


def render(r: Dict[str, Any]) -> str:
    mode = r.get("meta", {}).get("mode", "price")
    head = "# med-market-sim v%s — raport (%s)" % (r.get("meta", {}).get("version", "3.0.0"), mode)
    parts = [head]
    if mode == "price":
        parts.append(sec_price(r))
        if "compliance" in r:
            parts.append(sec_compliance(r["compliance"]))
    elif mode == "forecast":
        parts.append(sec_forecast(r))
        if "compliance" in r:
            parts.append(sec_compliance(r["compliance"]))
    elif mode == "compliance":
        parts.append(sec_compliance(r["compliance"]))
    elif mode == "offer":
        parts.append(sec_offer(r["offer"]))
    elif mode == "calibrate":
        parts.append(sec_calibration(r["calibration"]))
    elif mode == "wargame":
        parts.append(sec_wargame(r["wargame"]))
    elif mode == "cohort":
        parts.append(sec_cohort(r))
    else:
        parts.append(sec_price(dict(r, delta=None)))
        parts.append(sec_sweep(r["sweep"]))
        parts.append(sec_forecast(r))
        if r.get("compliance"):
            parts.append(sec_compliance(r["compliance"]))
        parts.append(sec_voices(r["voices"]))
        if r.get("dashboard_html"):
            parts.append("**Executive Dashboard HTML:** `%s`" % r["dashboard_html"])
    return "\n\n".join(parts) + "\n"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    raw = open(argv[0], encoding="utf-8").read() if argv else sys.stdin.read()
    print(render(json.loads(raw)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
