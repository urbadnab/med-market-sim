#!/usr/bin/env python3
"""Główny punkt wejścia CLI med-market-sim v3.0.0 — obsługuje wszystkie 7 modułów i zwraca JSON.

Tryby (--mode):
  price      symulacja cenowa + CFO/Capacity (+ --sweep, + --shocks)           [skill: run-price-simulation]
  forecast   12-miesięczna symulacja LTV, churnu i kaskady ocen Google Maps    [skill: simulate-12m-forecast]
  offer      architektura ofert: --offer-mode tiers|bundling|subscription|ab-comms [skill: test-offer-architecture]
  calibrate  kalibracja lokalna BYOD: --clinic-profile lub --csv-path          [skill: calibrate-market]
  compliance audyt prawny promocji + Risk-Adjusted ROI + bezpieczne przepisanie [skill: audit-promo-compliance]
  wargame    3-turowa wojna cenowa z 2–3 konkurentami                          [skill: competitor-war-game]
  cohort     segmentacja 250 pacjentów i wywiady fokusowe 1-na-1               [skill: inspect-cohort]
  full       pełny raport V3 (CFO + 12 m + compliance + szoki) -> z --export-html tworzy Executive Dashboard

Wyłącznie biblioteka standardowa Pythona 3.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import __version__  # noqa: E402
from engine import calibration, cohort, compliance_gatekeeper, offer_architecture, shocks, wargame  # noqa: E402
from engine.behavioral_core import OUR, default_scenario, explain, price_increase_pct  # noqa: E402
from engine.cfo_capacity import DEFAULT_MARKET_SIZE, make_cfo, price_sweep, simulate_market  # noqa: E402
from engine.timeseries_reputation import simulate_12m  # noqa: E402

DEFAULT_DB = ROOT / "data" / "patients_250.json"
DEFAULT_CALIBRATION_OUT = ROOT / "data" / "calibration_profile.json"
MODES = ["price", "forecast", "offer", "calibrate", "compliance", "wargame", "cohort", "full"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="med-market-sim v%s — symulator rynku medycznego" % __version__)
    p.add_argument("--mode", choices=MODES, default="price")
    p.add_argument("--patients", default=str(DEFAULT_DB), help="ścieżka do patients_250.json")
    p.add_argument("--calibration", help="plik calibration_profile.json z wagami pacjentów")
    # rynek / cena
    p.add_argument("--base-price", type=float, default=450.0, help="dotychczasowa cena bazowa wizyty (PLN)")
    p.add_argument("--new-price", type=float, help="nowa cena bazowa (PLN)")
    p.add_argument("--price-change-pct", type=float, help="zmiana ceny w %% względem ceny bazowej")
    p.add_argument("--our-wait-days", type=float, default=3.0)
    p.add_argument("--competitors-json", help='lista konkurentów JSON: [{"name","tier","price","wait_days"}]')
    p.add_argument("--market-size", type=float, default=DEFAULT_MARKET_SIZE, help="liczba realnych pacjentów w zasięgu kliniki")
    p.add_argument("--transparent-comms", action="store_true", help="transparentny komunikat o podwyżce")
    p.add_argument("--bnpl-zero", action="store_true", help="MediRaty 0%% (+25%% WTP dla płatników BNPL)")
    p.add_argument("--comms-text", help="treść komunikatu o podwyżce (wylicza transparentność/surowość)")
    # CFO
    p.add_argument("--fixed-costs", type=float, default=28000.0)
    p.add_argument("--variable-cost", type=float, default=45.0)
    p.add_argument("--doctor-commission-pct", type=float, default=45.0)
    p.add_argument("--visit-duration-min", type=float, default=30.0)
    p.add_argument("--capacity-hours", type=float, default=120.0)
    p.add_argument("--sweep", action="store_true", help="price sweep -40%%..+60%% co 5%%")
    # 12 m
    p.add_argument("--months", type=int, default=12)
    p.add_argument("--google-rating", type=float, default=4.8)
    p.add_argument("--google-reviews", type=int, default=140)
    p.add_argument("--base-cac", type=float, default=180.0)
    # compliance
    p.add_argument("--promo-copy", help="treść komunikatu cenowego/reklamowego do audytu")
    p.add_argument("--uses-ai-visuals", action="store_true")
    p.add_argument("--ai-disclosed", action="store_true")
    p.add_argument("--agency-campaign", action="store_true", help="kampania prowadzona przez agencję (KEL art. 71 ust. 4)")
    p.add_argument("--campaign-cost", type=float, default=3000.0)
    p.add_argument("--promo-gross-gain", type=float, default=15000.0)
    p.add_argument("--monthly-ad-revenue", type=float, default=30000.0)
    # oferty
    p.add_argument("--offer-mode", choices=["tiers", "bundling", "subscription", "ab-comms"])
    p.add_argument("--tiers-json", help='3 pakiety JSON: [{"name","price","value"}]')
    p.add_argument("--bundle-price", type=float, default=450.0)
    p.add_argument("--split-prices", default="250,200", help="cena rozbita: podstawa,dodatek (np. 250,200)")
    p.add_argument("--subscription-fee", type=float, default=299.0)
    p.add_argument("--extras-value-month", type=float, default=150.0, help="wartość dodatków abonamentu / mies. (PLN)")
    p.add_argument("--comms-a")
    p.add_argument("--comms-b")
    # kalibracja
    p.add_argument("--clinic-profile", help='np. "location=Metropolia|Przedmieścia premium;specialty=stomatologia;segment=premium;target_volume=250"')
    p.add_argument("--csv-path", help="zanonimizowany eksport CSV (age,location,visit_price_pln,condition_class)")
    p.add_argument("--calibration-out", default=str(DEFAULT_CALIBRATION_OUT))
    # szoki / wojna / kohorta
    p.add_argument("--shocks", help="np. nfz-collapse,new-chain-500m,inflation-squeeze,seasonality-flu,seasonality-aesthetics")
    p.add_argument("--competitor-count", type=int, default=3, choices=[2, 3])
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--ids", help="ID pacjentów po przecinku, np. P001,P050")
    p.add_argument("--filters", help='filtr segmentu, np. "class=A,wealth=UHNW,moral=Egalitarysta"')
    p.add_argument("--limit", type=int, default=5)
    # wyjście
    p.add_argument("--format", choices=["json", "md"], default="json")
    p.add_argument("--output", help="zapisz wynik do pliku")
    p.add_argument("--export-html", help="zapisz Executive Dashboard HTML pod tą ścieżką (wymusza pełny raport)")
    return p


def parse_args(argv=None):
    return build_parser().parse_args(argv)


# --------------------------------------------------------------------------- kontekst
def load_patients(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_context(args):
    patients = load_patients(args.patients)
    weights, calib_info = None, None
    if args.calibration:
        weights = calibration.load_weights(args.calibration)
        calib_info = {"source": args.calibration}
    elif args.csv_path and args.mode != "calibrate":
        res = calibration.calibrate_csv(patients, calibration.read_csv(args.csv_path))
        weights, calib_info = res["weights"], {"source": args.csv_path, "stats": res["stats"]}
    elif args.clinic_profile and args.mode != "calibrate":
        res = calibration.calibrate_profile(patients, calibration.parse_profile(args.clinic_profile))
        weights, calib_info = res["weights"], {"source": args.clinic_profile, "stats": res["stats"]}

    if args.new_price is not None:
        new_price = args.new_price
    elif args.price_change_pct is not None:
        new_price = round(args.base_price * (1 + args.price_change_pct / 100.0), 2)
    else:
        new_price = args.base_price
    transparent, harshness, comms_info = args.transparent_comms, 0.0, None
    if args.comms_text:
        comms_info = offer_architecture.analyze_comms(args.comms_text)
        transparent = transparent or comms_info["transparent"]
        harshness = comms_info["harshness"]
    scenario = default_scenario(base_price=args.base_price, new_price=new_price, our_wait_days=args.our_wait_days,
                                transparent_comms=transparent, comms_harshness=harshness, bnpl_zero=args.bnpl_zero,
                                google_rating=args.google_rating)
    if args.competitors_json:
        scenario["competitors"] = json.loads(args.competitors_json)
    cfo = make_cfo(fixed_costs=args.fixed_costs, variable_cost=args.variable_cost,
                   doctor_commission_pct=args.doctor_commission_pct, visit_duration_min=args.visit_duration_min,
                   capacity_hours=args.capacity_hours)
    patients, scenario, cfo, shock_notes = shocks.apply_shocks(patients, scenario, cfo, args.shocks)
    return {"patients": patients, "scenario": scenario, "cfo": cfo, "weights": weights, "shock_notes": shock_notes,
            "calibration": calib_info, "comms": comms_info, "market_size": args.market_size}


def _meta(args, mode):
    return {"plugin": "med-market-sim", "version": __version__, "mode": mode,
            "generated": datetime.date.today().isoformat(),
            "legal_basis_date": compliance_gatekeeper.LEGAL_BASIS_DATE}


def _brief(res):
    return {k: res[k] for k in ("pnl", "shares_pct", "our_share_pct", "effective_wait_days", "outrage_count", "scale")}


def _run_compliance(args, ctx, ebitda_12m=None):
    if not args.promo_copy and not args.uses_ai_visuals:
        return None
    return compliance_gatekeeper.audit(
        args.promo_copy or "", uses_ai_visuals=args.uses_ai_visuals, ai_disclosed=args.ai_disclosed,
        agency_campaign=args.agency_campaign, monthly_ad_revenue=args.monthly_ad_revenue,
        campaign_cost=args.campaign_cost, promo_gross_gain=args.promo_gross_gain, ebitda_pln=ebitda_12m)


# --------------------------------------------------------------------------- tryby
def mode_price(args, ctx):
    sc, cfo = ctx["scenario"], ctx["cfo"]
    comp = _run_compliance(args, ctx)
    if comp:
        sc["ethics_penalty"] = comp["ethics_conversion_penalty"]
    base_sc = copy.deepcopy(sc)
    base_sc.update(new_price=sc["base_price"], ethics_penalty=0.0)
    base = simulate_market(ctx["patients"], base_sc, cfo, ctx["weights"], ctx["market_size"], announce=False)
    new = simulate_market(ctx["patients"], sc, cfo, ctx["weights"], ctx["market_size"], announce=True)
    out = {
        "meta": _meta(args, "price"), "scenario": sc, "cfo_params": cfo, "shocks": ctx["shock_notes"],
        "price_change_pct": round(price_increase_pct(sc), 2),
        "baseline": _brief(base), "new_price": _brief(new),
        "delta": {
            "revenue": round(new["pnl"]["revenue"] - base["pnl"]["revenue"], 2),
            "ebitda": round(new["pnl"]["ebitda"] - base["pnl"]["ebitda"], 2),
            "visits": round(new["pnl"]["delivered_visits"] - base["pnl"]["delivered_visits"], 1),
            "profit_per_chair_hour_pln": round(new["pnl"]["profit_per_chair_hour_pln"] - base["pnl"]["profit_per_chair_hour_pln"], 2),
        },
        "outrage": {"outraged_weighted": new["outrage_count"],
                    "class_a_pain_payers": sum(1 for d in new["decisions"] if d["class_a_pain_payer"]),
                    "ids": [d["id"] for d in new["decisions"] if d["outrage_review_1star"]]},
    }
    if comp:
        out["compliance"] = comp
    if args.sweep:
        out["sweep"] = price_sweep(ctx["patients"], sc, cfo, ctx["weights"], ctx["market_size"])
    if ctx["calibration"]:
        out["calibration"] = ctx["calibration"]
    return out


def mode_forecast(args, ctx):
    sc, cfo = ctx["scenario"], ctx["cfo"]
    comp = _run_compliance(args, ctx)
    if comp:
        sc["ethics_penalty"] = comp["ethics_conversion_penalty"]
    fc = simulate_12m(ctx["patients"], sc, cfo, ctx["weights"], ctx["market_size"], args.months,
                      args.google_rating, args.google_reviews, args.base_cac)
    out = {"meta": _meta(args, "forecast"), "scenario": sc, "cfo_params": cfo, "shocks": ctx["shock_notes"],
           "price_change_pct": round(price_increase_pct(sc), 2), "forecast": fc}
    if comp:
        out["compliance"] = compliance_gatekeeper.risk_adjust(comp, fc["summary"]["ebitda_12m"])
    return out


def mode_compliance(args, ctx):
    sc, cfo = ctx["scenario"], ctx["cfo"]
    comp = _run_compliance(args, ctx)
    if comp is None:
        raise SystemExit("Tryb compliance wymaga --promo-copy lub --uses-ai-visuals")
    sc["ethics_penalty"] = comp["ethics_conversion_penalty"]
    fc = simulate_12m(ctx["patients"], sc, cfo, ctx["weights"], ctx["market_size"], args.months,
                      args.google_rating, args.google_reviews, args.base_cac)
    comp = compliance_gatekeeper.risk_adjust(comp, fc["summary"]["ebitda_12m"])
    return {"meta": _meta(args, "compliance"), "compliance": comp, "forecast_summary": fc["summary"]}


def mode_offer(args, ctx):
    om = args.offer_mode
    if not om:
        raise SystemExit("Tryb offer wymaga --offer-mode tiers|bundling|subscription|ab-comms")
    pts, w, ms = ctx["patients"], ctx["weights"], ctx["market_size"]
    sc, cfo = ctx["scenario"], ctx["cfo"]
    if om == "tiers":
        tiers = json.loads(args.tiers_json) if args.tiers_json else None
        res = offer_architecture.run_tiers(pts, tiers, w, ms)
    elif om == "bundling":
        split = tuple(float(x) for x in args.split_prices.split(","))
        res = offer_architecture.run_bundling(pts, args.bundle_price, split, w, market_size=ms)
    elif om == "subscription":
        base_sc = copy.deepcopy(sc)
        base_sc.update(new_price=sc["base_price"])
        base = simulate_market(pts, base_sc, cfo, w, ms, announce=False)
        ours = {d["id"] for d in base["decisions"] if d["decision"] == OUR}
        res = offer_architecture.run_subscription(pts, args.subscription_fee, sc["base_price"], args.extras_value_month,
                                                  cfo["doctor_commission_pct"], cfo["variable_cost"], w, ours, ms)
    else:
        pct = args.price_change_pct if args.price_change_pct is not None else 25.0
        res = offer_architecture.run_ab_comms(pts, sc, cfo, w, ms, pct, args.comms_a, args.comms_b, args.months,
                                              args.google_rating, args.google_reviews, args.base_cac, args.monthly_ad_revenue)
    return {"meta": _meta(args, "offer"), "offer": res, "shocks": ctx["shock_notes"]}


def mode_calibrate(args, ctx):
    patients = load_patients(args.patients)
    if args.csv_path:
        res = calibration.calibrate_csv(patients, calibration.read_csv(args.csv_path))
    elif args.clinic_profile:
        res = calibration.calibrate_profile(patients, calibration.parse_profile(args.clinic_profile))
    else:
        raise SystemExit("Tryb calibrate wymaga --clinic-profile lub --csv-path")
    saved = calibration.save_profile(res, args.calibration_out)
    top = sorted(res["weights"].items(), key=lambda kv: -kv[1])[:5]
    bottom = sorted(res["weights"].items(), key=lambda kv: kv[1])[:5]
    brief = {k: v for k, v in res.items() if k != "weights"}
    brief["saved_to"] = saved
    brief["top_weighted_patients"] = top
    brief["lowest_weighted_patients"] = bottom
    return {"meta": _meta(args, "calibrate"), "calibration": brief}


def mode_wargame(args, ctx):
    res = wargame.run_war_game(ctx["patients"], ctx["scenario"], ctx["cfo"], ctx["weights"], ctx["market_size"],
                               args.rounds, args.competitor_count)
    return {"meta": _meta(args, "wargame"), "wargame": res, "shocks": ctx["shock_notes"]}


def mode_cohort(args, ctx):
    sc, cfo = ctx["scenario"], ctx["cfo"]
    comp = _run_compliance(args, ctx)
    if comp:
        sc["ethics_penalty"] = comp["ethics_conversion_penalty"]
    base_sc = copy.deepcopy(sc)
    base_sc.update(new_price=sc["base_price"], ethics_penalty=0.0)
    base = simulate_market(ctx["patients"], base_sc, cfo, ctx["weights"], ctx["market_size"], announce=False)
    incumbents = {d["id"]: d["decision"] for d in base["decisions"]}
    res = simulate_market(ctx["patients"], sc, cfo, ctx["weights"], ctx["market_size"], incumbents=incumbents, announce=True)
    dmap = {d["id"]: d for d in res["decisions"]}
    overview = cohort.segment_overview(ctx["patients"], res["decisions"])
    ids = [x for x in (args.ids or "").split(",") if x.strip()]
    filters = cohort.parse_filters(args.filters) if args.filters else {}
    picked = cohort.select_patients(ctx["patients"], dmap, ids or None, filters, max(1, args.limit))
    interviews = [cohort.interview_packet(p, dmap[p["id"]], sc) for p in picked]
    return {"meta": _meta(args, "cohort"), "scenario_summary": {"price_change_pct": round(price_increase_pct(sc), 2),
            "transparent_comms": sc["transparent_comms"]}, "overview": overview, "interviews": interviews,
            "matched": len(picked)}


def build_full_report(args, ctx):
    sc, cfo, pts, w, ms = ctx["scenario"], ctx["cfo"], ctx["patients"], ctx["weights"], ctx["market_size"]
    comp = _run_compliance(args, ctx)
    if comp:
        sc["ethics_penalty"] = comp["ethics_conversion_penalty"]
    base_sc = copy.deepcopy(sc)
    base_sc.update(new_price=sc["base_price"], ethics_penalty=0.0)
    base = simulate_market(pts, base_sc, cfo, w, ms, announce=False)
    incumbents = {d["id"]: d["decision"] for d in base["decisions"]}
    new = simulate_market(pts, sc, cfo, w, ms, incumbents=incumbents, announce=True)
    sweep = price_sweep(pts, sc, cfo, w, ms)
    fc = simulate_12m(pts, sc, cfo, w, ms, args.months, args.google_rating, args.google_reviews, args.base_cac)
    if comp:
        comp = compliance_gatekeeper.risk_adjust(comp, fc["summary"]["ebitda_12m"])
    risk_adj = comp["risk_adjusted"]["risk_adjusted_ebitda_pln"] if comp else fc["summary"]["ebitda_12m"]
    s = fc["summary"]
    kpis = {
        "revenue_12m": s["revenue_12m"], "ebitda_12m": s["ebitda_12m"],
        "profit_per_chair_hour_pln": new["pnl"]["profit_per_chair_hour_pln"],
        "utilization_pct": new["pnl"]["utilization_pct"], "google_rating_12m": s["rating_final"],
        "risk_adjusted_ebitda_12m": risk_adj,
        "compliance_score": comp["compliance_score"] if comp else None,
    }
    voices = cohort.pick_voices(pts, new["decisions"], 10)
    report = {
        "meta": _meta(args, "full"), "scenario": sc, "cfo_params": cfo, "shocks": ctx["shock_notes"],
        "price_change_pct": round(price_increase_pct(sc), 2),
        "baseline": _brief(base), "new_price": _brief(new),
        "outrage": {"outraged_weighted": new["outrage_count"],
                    "class_a_pain_payers": sum(1 for d in new["decisions"] if d["class_a_pain_payer"]),
                    "ids": [d["id"] for d in new["decisions"] if d["outrage_review_1star"]]},
        "sweep": sweep, "forecast": fc, "compliance": comp, "kpis": kpis,
        "heatmap": cohort.heatmap(pts, new["decisions"]), "voices": voices,
        "calibration": ctx["calibration"],
    }
    return report


def run(args):
    ctx = build_context(args)
    mode = "full" if args.export_html else args.mode
    if mode == "price":
        return mode_price(args, ctx)
    if mode == "forecast":
        return mode_forecast(args, ctx)
    if mode == "offer":
        return mode_offer(args, ctx)
    if mode == "calibrate":
        return mode_calibrate(args, ctx)
    if mode == "compliance":
        return mode_compliance(args, ctx)
    if mode == "wargame":
        return mode_wargame(args, ctx)
    if mode == "cohort":
        return mode_cohort(args, ctx)
    return build_full_report(args, ctx)


def main(argv=None):
    args = parse_args(argv)
    try:
        report = run(args)
    except (ValueError, FileNotFoundError, KeyError) as exc:
        print("BŁĄD: %s" % exc, file=sys.stderr)
        return 2
    if args.export_html:
        from export_dashboard import render_html
        out = Path(args.export_html)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_html(report), encoding="utf-8")
        report["dashboard_html"] = str(out.resolve())
    if args.format == "md":
        from generate_report import render
        text = render(report)
    else:
        text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
