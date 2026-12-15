"""MODUŁ 1 — CFO & CAPACITY ENGINE.

P&L kliniki (przychód, prowizje lekarzy, koszty zmienne, marża brutto, EBITDA), zysk na godzinę fotela,
limit slotów, kolejka (rośnie przy obłożeniu >85% i zwrotnie odstrasza pacjentów Klasy A/Premium)
oraz price sweep z dwoma optimami: Revenue Sweet Spot vs EBITDA / Chair-Hour Sweet Spot.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

from .behavioral_core import OUR, NFZ, CHURNED, decide_all

DEFAULT_CFO = {
    "fixed_costs": 28000.0,
    "variable_cost": 45.0,
    "doctor_commission_pct": 45.0,
    "visit_duration_min": 30.0,
    "capacity_hours": 120.0,
}
DEFAULT_MARKET_SIZE = 2400  # liczba realnych pacjentów w zasięgu kliniki reprezentowanych przez kohortę
QUEUE_THRESHOLD = 0.85


def make_cfo(**overrides: Any) -> Dict[str, float]:
    cfo = dict(DEFAULT_CFO)
    cfo.update({k: float(v) for k, v in overrides.items() if v is not None})
    return cfo


def max_slots(cfo: Dict[str, float]) -> int:
    return int(round(cfo["capacity_hours"] * 60.0 / cfo["visit_duration_min"]))


def queue_wait_days(demand_load: float, base_wait: float) -> float:
    """Dynamiczna kolejka: powyżej 85% obłożenia czas oczekiwania rośnie nieliniowo."""
    if demand_load <= QUEUE_THRESHOLD:
        return base_wait
    over = (demand_load - QUEUE_THRESHOLD) / (1.0 - QUEUE_THRESHOLD)
    return min(base_wait + 22.0 * over ** 1.4, base_wait + 90.0)


def compute_pnl(demand_visits: float, demand_revenue: float, cfo: Dict[str, float],
                extra_cost: float = 0.0) -> Dict[str, float]:
    slots = max_slots(cfo)
    delivered_frac = 1.0 if demand_visits <= slots or demand_visits <= 0 else slots / demand_visits
    visits = demand_visits * delivered_frac
    revenue = demand_revenue * delivered_frac
    commission = revenue * cfo["doctor_commission_pct"] / 100.0
    variable = visits * cfo["variable_cost"]
    gross = revenue - commission - variable
    ebitda = gross - cfo["fixed_costs"] - extra_cost
    hours_used = visits * cfo["visit_duration_min"] / 60.0
    return {
        "slots_available": slots,
        "demand_visits": round(demand_visits, 1),
        "delivered_visits": round(visits, 1),
        "overflow_patients": round(max(0.0, demand_visits - slots), 1),
        "utilization_pct": round(visits / slots * 100.0, 1) if slots else 0.0,
        "demand_load_pct": round(demand_visits / slots * 100.0, 1) if slots else 0.0,
        "revenue": round(revenue, 2),
        "doctor_commission": round(commission, 2),
        "variable_costs": round(variable, 2),
        "gross_margin": round(gross, 2),
        "fixed_costs": round(cfo["fixed_costs"], 2),
        "extra_costs": round(extra_cost, 2),
        "ebitda": round(ebitda, 2),
        "profit_per_chair_hour_pln": round(ebitda / cfo["capacity_hours"], 2),
        "contribution_per_occupied_hour_pln": round(gross / hours_used, 2) if hours_used > 0 else 0.0,
        "revenue_per_chair_hour_pln": round(revenue / cfo["capacity_hours"], 2),
        "delivered_fraction": round(delivered_frac, 4),
    }


def simulate_market(patients: List[Dict[str, Any]], scenario: Dict[str, Any], cfo: Dict[str, float],
                    weights: Optional[Dict[str, float]] = None, market_size: float = DEFAULT_MARKET_SIZE,
                    incumbents: Optional[Dict[str, Any]] = None, excluded: Optional[set] = None,
                    announce: bool = True, grudges: Optional[Dict[str, float]] = None,
                    extra_cost: float = 0.0, iterations: int = 12) -> Dict[str, Any]:
    """Jeden miesiąc rynku. Pętla punktu stałego: popyt -> obłożenie -> kolejka -> popyt."""
    weights = weights or {}
    wsum = sum(weights.get(p["id"], 1.0) for p in patients) or 1.0
    scale = market_size / wsum
    slots = max_slots(cfo)
    base_wait = float(scenario["our_wait_days"])
    pmap = {p["id"]: p for p in patients}

    def evaluate(wait: float):
        sc = dict(scenario)
        sc["our_wait_days"] = wait
        decs = decide_all(patients, sc, weights, incumbents, excluded, announce, grudges)
        dem = rev = 0.0
        for d in decs:
            p = pmap[d["id"]]
            if d["decision"] == OUR:
                v = d["weight"] * scale * p["expected_annual_visits"] / 12.0 * p.get("visit_mult", 1.0)
                d["visits_demand"] = v
                d["revenue_demand"] = v * d["price_paid"]
                dem += v
                rev += d["revenue_demand"]
            else:
                d["visits_demand"] = 0.0
                d["revenue_demand"] = 0.0
        return decs, dem, rev

    # Punkt stały kolejki: wait = queue_wait(demand(wait)). Popyt maleje wraz z oczekiwaniem,
    # więc szukamy go bisekcją (stabilne także przy skokowych decyzjach pacjentów).
    eff_wait = base_wait
    decisions, demand, revenue = evaluate(eff_wait)
    if slots and queue_wait_days(demand / slots, base_wait) > base_wait + 1e-9:
        lo, hi = base_wait, base_wait + 90.0
        for _ in range(iterations + 2):
            mid = 0.5 * (lo + hi)
            _, dem_mid, _ = evaluate(mid)
            if queue_wait_days(dem_mid / slots, base_wait) > mid:
                lo = mid
            else:
                hi = mid
        eff_wait = 0.5 * (lo + hi)
        decisions, demand, revenue = evaluate(eff_wait)

    pnl = compute_pnl(demand, revenue, cfo, extra_cost)
    total_w = sum(d["weight"] for d in decisions) or 1.0
    shares: Dict[str, float] = {}
    for d in decisions:
        shares[d["decision"]] = shares.get(d["decision"], 0.0) + d["weight"]
    shares = {k: round(v / total_w * 100.0, 1) for k, v in sorted(shares.items(), key=lambda kv: -kv[1])}
    outrage_w = sum(d["weight"] for d in decisions if d["outrage_review_1star"])
    return {
        "decisions": decisions,
        "scale": scale,
        "shares_pct": shares,
        "our_share_pct": shares.get(OUR, 0.0),
        "our_weight": sum(d["weight"] for d in decisions if d["decision"] == OUR),
        "effective_wait_days": round(eff_wait, 1),
        "outrage_count": round(outrage_w, 1),
        "pnl": pnl,
    }


def price_sweep(patients: List[Dict[str, Any]], scenario: Dict[str, Any], cfo: Dict[str, float],
                weights: Optional[Dict[str, float]] = None, market_size: float = DEFAULT_MARKET_SIZE,
                lo: int = -40, hi: int = 60, step: int = 5) -> Dict[str, Any]:
    rows = []
    for pct in range(lo, hi + 1, step):
        sc = copy.deepcopy(scenario)
        sc["new_price"] = round(scenario["base_price"] * (1 + pct / 100.0), 2)
        r = simulate_market(patients, sc, cfo, weights, market_size, announce=True)
        pnl = r["pnl"]
        rows.append({
            "change_pct": pct,
            "price": sc["new_price"],
            "visits": pnl["delivered_visits"],
            "revenue": pnl["revenue"],
            "ebitda": pnl["ebitda"],
            "utilization_pct": pnl["utilization_pct"],
            "demand_load_pct": pnl["demand_load_pct"],
            "profit_per_chair_hour_pln": pnl["profit_per_chair_hour_pln"],
            "our_share_pct": r["our_share_pct"],
            "effective_wait_days": r["effective_wait_days"],
            "outrage_count": r["outrage_count"],
        })
    rev_best = max(rows, key=lambda x: x["revenue"])
    eb_best = max(rows, key=lambda x: x["ebitda"])
    return {
        "rows": rows,
        "revenue_sweet_spot": rev_best,
        "ebitda_sweet_spot": eb_best,
        "gap": {
            "price_diff_pln": round(eb_best["price"] - rev_best["price"], 2),
            "revenue_given_up_pln": round(rev_best["revenue"] - eb_best["revenue"], 2),
            "ebitda_gained_pln": round(eb_best["ebitda"] - rev_best["ebitda"], 2),
            "visits_diff": round(eb_best["visits"] - rev_best["visits"], 1),
            "chair_hour_gain_pln": round(eb_best["profit_per_chair_hour_pln"] - rev_best["profit_per_chair_hour_pln"], 2),
        },
    }
