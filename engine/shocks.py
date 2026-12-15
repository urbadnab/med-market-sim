"""MODUŁ 6 — SZOKI MAKROEKONOMICZNE I RYNKOWE (stress-testing).

Flaga ``--shocks`` przyjmuje listę po przecinku. Szoki modyfikują kopie pacjentów, scenariusz i parametry CFO
(oryginalne dane nigdy nie są mutowane). Szok działa przez cały horyzont symulacji.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Tuple

SHOCK_DESCRIPTIONS = {
    "nfz-collapse": "Kolejki NFZ +60%; pacjenci „Wyłącznie NFZ” łatwiej przechodzą na prywatę (niższy koszt zmiany).",
    "new-chain-500m": "Nowa sieć z kapitałem 500 mln: cena -20% względem naszej starej ceny, termin 2 dni, wysoki marketing.",
    "inflation-squeeze": "Realne WTP klasy średniej i niższej -15%; koszty zmienne i stałe kliniki +12%.",
    "seasonality-flu": "Sezon grypowy: popyt i pilność Klasy A +35%.",
    "seasonality-aesthetics": "Sezon estetyczny: popyt i max WTP Klasy C +25%.",
}
LOWER_AND_MIDDLE = ("Przetrwanie", "Oszczędny", "Średnia niższa", "Średnia wyższa")
CHAIN_NAME = "MegaMed Sieć (500M)"


def parse_shocks(value: Any) -> List[str]:
    if not value:
        return []
    items = value if isinstance(value, (list, tuple)) else str(value).split(",")
    names = [x.strip() for x in items if x and x.strip()]
    unknown = [n for n in names if n not in SHOCK_DESCRIPTIONS]
    if unknown:
        raise ValueError("Nieznany szok: %s (dostępne: %s)" % (", ".join(unknown), ", ".join(SHOCK_DESCRIPTIONS)))
    return list(dict.fromkeys(names))


def apply_shocks(patients: List[Dict[str, Any]], scenario: Dict[str, Any], cfo: Dict[str, float],
                 shocks: Any) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, float], List[Dict[str, str]]]:
    names = parse_shocks(shocks)
    pts = copy.deepcopy(patients)
    sc = copy.deepcopy(scenario)
    cf = dict(cfo)
    notes = []
    for name in names:
        if name == "nfz-collapse":
            sc["nfz_wait_days"] = sc["nfz_wait_days"] * 1.6
            for p in pts:
                if p["market_relation"] == "Wyłącznie NFZ":
                    m = p["metrics"]
                    m["switching_friction"] = max(8, int(round(m["switching_friction"] * 0.75)))
        elif name == "new-chain-500m":
            sc["competitors"].append({
                "name": CHAIN_NAME, "tier": "chain", "price": round(sc["base_price"] * 0.8, 2),
                "wait_days": 2, "marketing": 1.0, "quality": 0.85,
            })
            sc["cac_mult"] = sc.get("cac_mult", 1.0) * 1.25
        elif name == "inflation-squeeze":
            for p in pts:
                if p["wealth_tier"] in LOWER_AND_MIDDLE:
                    p["metrics"]["max_wtp_pln"] = int(round(p["metrics"]["max_wtp_pln"] * 0.85))
            cf["variable_cost"] *= 1.12
            cf["fixed_costs"] *= 1.12
        elif name == "seasonality-flu":
            for p in pts:
                if p["condition_class"] == "A":
                    p["urgency_score"] = min(100, int(round(p["urgency_score"] * 1.35)))
                    p["visit_mult"] = p.get("visit_mult", 1.0) * 1.35
        elif name == "seasonality-aesthetics":
            for p in pts:
                if p["condition_class"] == "C":
                    p["metrics"]["max_wtp_pln"] = int(round(p["metrics"]["max_wtp_pln"] * 1.25))
                    p["visit_mult"] = p.get("visit_mult", 1.0) * 1.25
        notes.append({"shock": name, "description": SHOCK_DESCRIPTIONS[name]})
    return pts, sc, cf, notes
