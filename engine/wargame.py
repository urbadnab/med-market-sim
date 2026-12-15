"""Moduł pomocniczy — WOJNA CENOWA (3 tury) z 2–3 konkurentami i kontrofensywą marżową.

W każdej turze konkurenci ruszają według zaprogramowanych strategii (sieć: agresywne podcięcie cen, budżetowy:
kolejne obniżki, premium: obrona prestiżu), a my testujemy zestaw odpowiedzi i wybieramy tę o najwyższej EBITDA
(czyli najwyższym zysku na godzinę fotela). Każda tura = nowy równowagowy miesiąc rynku.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

from .behavioral_core import OUR
from .cfo_capacity import DEFAULT_MARKET_SIZE, simulate_market

CHAIN = {"name": "MegaMed Sieć (500M)", "tier": "chain", "price": 0.0, "wait_days": 2, "marketing": 1.0, "quality": 0.85}
VALUE_ADD_COST_PER_VISIT = 15.0
VALUE_ADD_FIXED = 2000.0
VALUE_ADD_QUALITY = 0.12


def _competitor_moves(rnd: int, comps: List[Dict[str, Any]], our_prev_price: float, base_price: float):
    moves = {}
    for c in comps:
        t = c["tier"]
        floor = {"chain": 0.60, "budget": 0.55, "premium": 0.90}[t] * base_price
        if t == "chain":
            c["price"] = max(floor, base_price * 0.80 if rnd == 1 else min(c["price"] * 0.95, our_prev_price * 0.88))
            if rnd == 3:
                c["marketing"] = 1.3
        elif t == "budget":
            c["price"] = max(floor, c["price"] * (0.90 if rnd == 1 else 0.95 if rnd == 2 else 1.0))
        elif t == "premium":
            if rnd == 3:
                c["price"] = round(c["price"] * 1.03, 2)
                c["quality"] = c.get("quality", 1.05) + 0.05
        moves[c["name"]] = round(c["price"], 2)
    return moves


def run_war_game(patients: List[Dict[str, Any]], scenario: Dict[str, Any], cfo: Dict[str, float],
                 weights: Optional[Dict[str, float]] = None, market_size: float = DEFAULT_MARKET_SIZE,
                 rounds: int = 3, n_competitors: int = 3) -> Dict[str, Any]:
    if n_competitors not in (2, 3):
        raise ValueError("Wojna cenowa obsługuje 2 lub 3 konkurentów")
    base_price = scenario["base_price"]
    comps = copy.deepcopy(scenario["competitors"])
    if n_competitors == 3 and not any(c["tier"] == "chain" for c in comps):
        chain = dict(CHAIN)
        chain["price"] = round(base_price * 0.9, 2)
        comps.append(chain)
    if n_competitors == 2:
        comps = [c for c in comps if c["tier"] != "chain"][:2]

    comps_active = copy.deepcopy(comps)
    comps_passive = copy.deepcopy(comps)
    our_price = base_price
    passive_price = base_price
    log: List[Dict[str, Any]] = []
    cum_chosen = cum_passive = 0.0

    for rnd in range(1, rounds + 1):
        moves = _competitor_moves(rnd, comps_active, our_price, base_price)
        _competitor_moves(rnd, comps_passive, passive_price, base_price)
        budget_price = min((c["price"] for c in comps_active if c["tier"] in ("budget", "chain")), default=base_price * 0.7)

        candidates = [
            ("hold", our_price, 0.0, 0.0, 0.0, False),
            ("match-budget", max(budget_price * 1.15, 0.7 * base_price), 0.0, 0.0, 0.0, False),
            ("cut-10%", our_price * 0.90, 0.0, 0.0, 0.0, False),
            ("premium-up +10%", our_price * 1.10, 0.0, 0.0, 0.0, True),
            ("value-add (hold price)", our_price, VALUE_ADD_QUALITY, VALUE_ADD_COST_PER_VISIT, VALUE_ADD_FIXED, False),
            ("value-add premium +7%", our_price * 1.07, VALUE_ADD_QUALITY, VALUE_ADD_COST_PER_VISIT, VALUE_ADD_FIXED, True),
        ]
        options = []
        best = None
        for name, price, qb, vc, fx, transparent in candidates:
            sc = copy.deepcopy(scenario)
            sc.update(competitors=copy.deepcopy(comps_active), new_price=round(price, 2), our_quality_bonus=qb,
                      transparent_comms=bool(transparent or scenario.get("transparent_comms")))
            cf = dict(cfo)
            cf["variable_cost"] = cfo["variable_cost"] + vc
            r = simulate_market(patients, sc, cf, weights, market_size, announce=True, extra_cost=fx)
            row = {"response": name, "price": round(price, 2), "ebitda": r["pnl"]["ebitda"],
                   "revenue": r["pnl"]["revenue"], "visits": r["pnl"]["delivered_visits"],
                   "utilization_pct": r["pnl"]["utilization_pct"], "our_share_pct": r["our_share_pct"],
                   "profit_per_chair_hour_pln": r["pnl"]["profit_per_chair_hour_pln"],
                   "outrage_count": r["outrage_count"]}
            options.append(row)
            if best is None or row["ebitda"] > best["ebitda"]:
                best = row
        sc_p = copy.deepcopy(scenario)
        sc_p.update(competitors=copy.deepcopy(comps_passive), new_price=passive_price)
        passive = simulate_market(patients, sc_p, cfo, weights, market_size, announce=True)
        cum_chosen += best["ebitda"]
        cum_passive += passive["pnl"]["ebitda"]
        log.append({
            "round": rnd,
            "competitor_prices": moves,
            "options": options,
            "chosen": best["response"],
            "our_price": best["price"],
            "ebitda": best["ebitda"],
            "passive_hold_ebitda": passive["pnl"]["ebitda"],
            "passive_hold_share_pct": passive["our_share_pct"],
        })
        our_price = best["price"]

    chosen = [r["chosen"] for r in log]
    margin_mode = sum(1 for c in chosen if c.startswith("premium") or c.startswith("value"))
    return {
        "mode": "wargame", "rounds": log, "n_competitors": n_competitors,
        "summary": {
            "strategy": chosen,
            "cum_ebitda_counteroffensive": round(cum_chosen, 2),
            "cum_ebitda_passive_hold": round(cum_passive, 2),
            "value_of_counteroffensive_pln": round(cum_chosen - cum_passive, 2),
            "final_price": our_price,
            "margin_counteroffensive_rounds": margin_mode,
        },
        "assumptions": {"value_add_quality_bonus": VALUE_ADD_QUALITY, "value_add_cost_per_visit_pln": VALUE_ADD_COST_PER_VISIT,
                        "value_add_fixed_cost_pln": VALUE_ADD_FIXED, "note": "Efekt jakościowy wartości dodanej to założenie modelu — zweryfikuj A/B testem."},
        "insight": ("Kontrofensywa marżowa: zamiast wyścigu cenowego w dół, chroń zysk na godzinę fotela — "
                    "wybieraj odpowiedź z najwyższą EBITDA (często utrzymanie ceny + wartość dodana), "
                    "a podwyżki komunikuj transparentnie."),
    }
