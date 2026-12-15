"""MODUŁ 4 — ARCHITEKTURA OFERT.

Tryby (``--offer-mode``):
* ``tiers``        — 3 pakiety z efektem wabika (Decoy): kotwica cenowa, efekt kompromisu, status (Veblen);
* ``bundling``     — „wszystko w cenie” vs rozbicie ceny (ukryte dopłaty uderzają w Sceptyków i Wolnorynkowców);
* ``subscription`` — abonament miesięczny vs fee-for-service (adopcja, MRR, ARR, stabilizacja LTV klas B/D/E);
* ``ab-comms``     — A/B test komunikatu o podwyżce (churn, liczba 1★, EBITDA po audycie Compliance).
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any, Dict, List, Optional

from .behavioral_core import CLASS_PRICE_INDEX, OUR, _price_k, _wtp_eff, default_scenario
from .cfo_capacity import DEFAULT_MARKET_SIZE, simulate_market
from .compliance_gatekeeper import audit
from .timeseries_reputation import simulate_12m

DEFAULT_TIERS = [
    {"name": "Podstawowy", "price": 250.0, "value": 1.0},
    {"name": "Kompleksowy", "price": 480.0, "value": 2.0},
    {"name": "VIP Profesorski", "price": 900.0, "value": 2.6},
]

TRANSPARENT_MARKERS = [
    r"wyjaśni\w+", r"dlaczego", r"zainwestowa\w+", r"nowa\s+aparatur\w+", r"nowej\s+aparatur\w+",
    r"szczegół\w+\s+cennik\w*", r"transparentn\w+", r"chętnie\s+odpowiemy", r"koszt\w+", r"audyt\w*",
    r"rozmow\w+", r"wydłuży\w+",
]
HARSH_MARKERS = [
    r"bez\s+wyjątków", r"bez\s+dyskusji", r"tak\s+musi\s+być", r"decyzja\s+zarządu", r"od\s+jutra",
    r"nie\s+podlega", r"podwyżk\w+\s+o", r"akceptuj\s+lub", r"obowiązuje\s+wszystkich",
]


def _wmap(patients, weights):
    weights = weights or {}
    return {p["id"]: weights.get(p["id"], 1.0) for p in patients}


# --------------------------------------------------------------------------- A/B comms helpers
def analyze_comms(text: str) -> Dict[str, Any]:
    """Zamienia treść komunikatu o podwyżce na parametry symulacji (transparentność, surowość)."""
    t = text or ""
    tr = sum(1 for m in TRANSPARENT_MARKERS if re.search(m, t, re.I))
    hs = sum(1 for m in HARSH_MARKERS if re.search(m, t, re.I))
    return {
        "transparent": tr >= 3 and hs == 0,
        "transparent_markers": tr,
        "harsh_markers": hs,
        "harshness": round(min(1.0, 0.35 * hs), 2),
    }


# --------------------------------------------------------------------------- 1. TIERS (Decoy)
def _tier_utility(p, pkg, menu, effects, bnpl_zero=False):
    m = p["metrics"]
    wtp = _wtp_eff(p, {"bnpl_zero": bnpl_zero})
    prices = [x["price"] for x in menu]
    pmax, pmin = max(prices), min(prices)
    need = 1.0 + (0.25 if p["condition_class"] in ("B", "D", "E") else 0.0)
    if p["health_vision"] == "Anxious Checker":
        need += 0.15
    u = 0.8 * pkg["value"] * need
    u -= _price_k(p) * pkg["price"] / wtp
    if pkg["price"] > wtp:
        u -= 2.5 * (pkg["price"] / wtp - 1.0)
    if effects.get("anchor") and pmax > pmin:
        u += 0.35 * (1.0 - pkg["price"] / pmax) * (1.0 - m["price_sensitivity"] / 200.0)
    if effects.get("compromise") and len(menu) >= 3:
        order = sorted(menu, key=lambda x: x["price"])
        if pkg["name"] == order[len(order) // 2]["name"]:
            u += 0.30 * (1.0 - m["veblen_effect"] / 200.0)
    if effects.get("status") and pkg["price"] == pmax and len(menu) >= 3:
        u += 0.5 * m["veblen_effect"] / 100.0 + (0.15 if p["medical_worldview"] == "Statusowy" else 0.0)
    return u


def _tier_choice(p, menu, effects):
    best, bu = None, 0.25 + (0.35 if p["market_relation"] == "Wyłącznie NFZ" else 0.0) - 0.4 * (p["urgency_score"] / 100.0)
    for pkg in menu:
        u = _tier_utility(p, pkg, menu, effects)
        if u > bu:
            best, bu = pkg["name"], u
    return best or "brak zakupu"


def run_tiers(patients, tiers=None, weights=None, market_size=DEFAULT_MARKET_SIZE) -> Dict[str, Any]:
    tiers = copy.deepcopy(tiers or DEFAULT_TIERS)
    if len(tiers) != 3:
        raise ValueError("Tryb tiers wymaga dokładnie 3 pakietów")
    tiers = sorted(tiers, key=lambda x: x["price"])
    w = _wmap(patients, weights)
    scale = market_size / (sum(w.values()) or 1.0)
    menu_base = tiers[:2]                      # bez wabika: tylko dwa najtańsze, brak efektów
    no_fx = {"anchor": False, "compromise": False, "status": False}
    all_fx = {"anchor": True, "compromise": True, "status": True}
    names = [t["name"] for t in tiers] + ["brak zakupu"]
    price = {t["name"]: t["price"] for t in tiers}
    price["brak zakupu"] = 0.0
    share_a: Dict[str, float] = {n: 0.0 for n in names}
    share_b: Dict[str, float] = {n: 0.0 for n in names}
    migration: Dict[str, Dict[str, float]] = {n: {m: 0.0 for m in names} for n in names}
    for p in patients:
        a = _tier_choice(p, menu_base, no_fx)
        b = _tier_choice(p, tiers, all_fx)
        wt = w[p["id"]]
        share_a[a] += wt
        share_b[b] += wt
        migration[a][b] += wt
    total = sum(w.values())

    def stats(share):
        buyers = sum(v for k, v in share.items() if k != "brak zakupu")
        revenue = sum(price[k] * v for k, v in share.items()) * scale
        return {
            "share_pct": {k: round(v / total * 100, 1) for k, v in share.items()},
            "buyers_pct": round(buyers / total * 100, 1),
            "arpu_per_buyer_pln": round(sum(price[k] * v for k, v in share.items()) / buyers, 2) if buyers else 0.0,
            "arpu_per_patient_pln": round(sum(price[k] * v for k, v in share.items()) / total, 2),
            "revenue_pln": round(revenue, 2),
        }

    sa, sb = stats(share_a), stats(share_b)
    basic, mid, vip = [t["name"] for t in tiers]
    cannib = {
        "basic_to_mid_pct_of_basic": round(migration[basic][mid] / share_a[basic] * 100, 1) if share_a[basic] else 0.0,
        "mid_to_vip_pct_of_mid": round(migration[mid][vip] / share_a[mid] * 100, 1) if share_a[mid] else 0.0,
        "no_purchase_to_buyer_pct": round(sum(migration["brak zakupu"][k] for k in (basic, mid, vip)) / total * 100, 1),
        "basic_to_no_purchase_pct_of_basic": round(migration[basic]["brak zakupu"] / share_a[basic] * 100, 1) if share_a[basic] else 0.0,
    }
    lift = (sb["arpu_per_buyer_pln"] / sa["arpu_per_buyer_pln"] - 1.0) * 100.0 if sa["arpu_per_buyer_pln"] else 0.0
    return {
        "mode": "tiers",
        "tiers": tiers,
        "without_decoy": sa,
        "with_decoy": sb,
        "arpu_lift_pct": round(lift, 1),
        "revenue_lift_pct": round((sb["revenue_pln"] / sa["revenue_pln"] - 1.0) * 100, 1) if sa["revenue_pln"] else 0.0,
        "cannibalization": cannib,
        "migration_matrix_pct_of_patients": {a: {b: round(v / total * 100, 1) for b, v in row.items() if v} for a, row in migration.items()},
        "insight": "Pakiet „%s” pełni rolę kotwicy/wabika: zwiększa udział „%s” i średni koszyk." % (vip, mid),
    }


# --------------------------------------------------------------------------- 2. BUNDLING
HIDDEN_FEE_PENALTY_WORLDVIEW = {"Sceptyk": 0.40, "Twardy EBM": 0.10, "Holistyczny": 0.05, "Techno-Entuzjasta": 0.05, "Statusowy": 0.05}
HIDDEN_FEE_PENALTY_MORAL = {"Wolnorynkowiec": 0.30, "Cyniczny Pragmatyk": 0.15, "Egalitarysta": 0.10}


def run_bundling(patients, bundle_price=450.0, split_prices=(250.0, 200.0), weights=None,
                 addon_value=0.45, market_size=DEFAULT_MARKET_SIZE) -> Dict[str, Any]:
    base_p, addon_p = split_prices
    w = _wmap(patients, weights)
    total = sum(w.values())
    scale = market_size / total
    out = {"bundle": {"buyers": 0.0, "revenue": 0.0}, "split": {"buyers": 0.0, "revenue": 0.0, "addon_buyers": 0.0}}
    seg = {"Sceptyk": {"n": 0.0, "bundle": 0.0, "split": 0.0}, "Wolnorynkowiec": {"n": 0.0, "bundle": 0.0, "split": 0.0}}
    backlash = 0.0
    for p in patients:
        wt = w[p["id"]]
        wtp = _wtp_eff(p, {})
        k = _price_k(p)
        out_u = 0.25 + (0.35 if p["market_relation"] == "Wyłącznie NFZ" else 0.0) - 0.4 * p["urgency_score"] / 100.0

        def over(x):
            return 2.5 * (x / wtp - 1.0) if x > wtp else 0.0

        u_bundle = 0.8 * (1.0 + addon_value) - k * bundle_price / wtp - over(bundle_price)
        u_base = 0.8 - k * base_p / wtp - over(base_p) + 0.12            # efekt niskiej ceny „nagłówkowej”
        gain_addon = 0.8 * addon_value - k * 0.75 * addon_p / wtp - over(addon_p)  # dopłaty bywają niedoszacowane (-25%)
        takes_addon = gain_addon > 0
        pen = HIDDEN_FEE_PENALTY_WORLDVIEW.get(p["medical_worldview"], 0.05) + HIDDEN_FEE_PENALTY_MORAL.get(p["moral_values"], 0.0)
        u_split = u_base + (gain_addon if takes_addon else 0.0) - pen
        buys_bundle = u_bundle > out_u
        buys_split = u_split > out_u
        if buys_bundle:
            out["bundle"]["buyers"] += wt
            out["bundle"]["revenue"] += wt * bundle_price
        if buys_split:
            out["split"]["buyers"] += wt
            out["split"]["revenue"] += wt * (base_p + (addon_p if takes_addon else 0.0))
            if takes_addon:
                out["split"]["addon_buyers"] += wt
        if (u_split + pen) > out_u and not buys_split:
            backlash += wt   # kupiłby, gdyby nie poczucie „ukrytych dopłat”
        for name in seg:
            if p["medical_worldview"] == name or p["moral_values"] == name:
                seg[name]["n"] += wt
                seg[name]["bundle"] += wt if buys_bundle else 0.0
                seg[name]["split"] += wt if buys_split else 0.0
    res = {}
    for key in ("bundle", "split"):
        b = out[key]["buyers"]
        res[key] = {
            "conversion_pct": round(b / total * 100, 1),
            "avg_basket_pln": round(out[key]["revenue"] / b, 2) if b else 0.0,
            "revenue_pln": round(out[key]["revenue"] * scale, 2),
        }
    res["split"]["addon_attach_pct"] = round(out["split"]["addon_buyers"] / out["split"]["buyers"] * 100, 1) if out["split"]["buyers"] else 0.0
    res["split"]["hidden_fee_backlash_pct_of_patients"] = round(backlash / total * 100, 1)
    segments = {
        n: {"patients": round(v["n"], 1),
            "conversion_all_inclusive_pct": round(v["bundle"] / v["n"] * 100, 1) if v["n"] else 0.0,
            "conversion_unbundled_pct": round(v["split"] / v["n"] * 100, 1) if v["n"] else 0.0}
        for n, v in seg.items()
    }
    winner = "all-inclusive" if res["bundle"]["revenue_pln"] >= res["split"]["revenue_pln"] else "unbundling"
    return {"mode": "bundling", "bundle_price": bundle_price, "split_prices": list(split_prices),
            "all_inclusive": res["bundle"], "unbundled": res["split"], "sceptics_and_free_marketeers": segments,
            "winner_by_revenue": winner,
            "insight": "Ukryte dopłaty obniżają konwersję u Sceptyków i Wolnorynkowców; wygrywa: %s." % winner}


# --------------------------------------------------------------------------- 3. SUBSCRIPTION
VISION_USAGE_UPLIFT = {"Anxious Checker": 0.60, "Inwestor w długowieczność": 0.40, "Impulsywny / Emocjonalny": 0.30,
                       "Analityk Excelowy": 0.10, "Napraw i zapomnij": 0.0, "Odkładacz do ostatniej chwili": 0.0}
VISION_EXTRAS_PREF = {"Anxious Checker": 1.0, "Inwestor w długowieczność": 1.0, "Analityk Excelowy": 0.7,
                      "Impulsywny / Emocjonalny": 0.7, "Napraw i zapomnij": 0.3, "Odkładacz do ostatniej chwili": 0.3}
MONTHLY_CHURN_FFS = {"A": 0.0, "B": 0.025, "C": 0.0, "D": 0.030, "E": 0.035}
MONTHLY_CHURN_SUB = 0.012
EXTRAS_COST_RATIO = 0.40   # koszt realizacji dodatków abonamentu jako % ich wartości


def run_subscription(patients, fee=299.0, ffs_price=450.0, extras_value_month=150.0, commission_pct=45.0,
                     variable_cost=45.0, weights=None, ours_ids=None, market_size=DEFAULT_MARKET_SIZE,
                     barrier=0.15) -> Dict[str, Any]:
    w = _wmap(patients, weights)
    total_w = sum(w.values())
    scale = market_size / total_w
    pool = [p for p in patients if (ours_ids is None or p["id"] in ours_ids)]
    comm = commission_pct / 100.0
    adopters, by_class = [], {c: [] for c in "ABCDE"}
    for p in pool:
        idx = CLASS_PRICE_INDEX[p["condition_class"]]
        price = ffs_price * idx
        usage = min(p["expected_annual_visits"] * (1.0 + VISION_USAGE_UPLIFT.get(p["health_vision"], 0.0)), 12.0)
        extras = 12.0 * extras_value_month * VISION_EXTRAS_PREF.get(p["health_vision"], 0.5)
        value = usage * price + extras
        cost = 12.0 * fee
        affordable = fee <= p["metrics"]["max_wtp_pln"] * 1.1
        # awersja do zobowiązania; Rodzinny Altruista chętniej płaci za spokój bliskich
        bar = barrier - (0.05 if p["moral_values"] == "Rodzinny Altruista" else 0.0)
        if affordable and value >= cost * (1.0 + bar):
            adopters.append((p, usage, price))
            by_class[p["condition_class"]].append((p, usage, price))
    pool_w = sum(w[p["id"]] for p in pool) or 1.0
    adopt_w = sum(w[p["id"]] for p, _, _ in adopters)
    mrr = adopt_w * scale * fee
    ltv = {}
    for c in "BDE":
        grp = by_class[c]
        if not grp:
            ltv[c] = {"adopters": 0.0, "ltv_ffs_12m_pln": 0.0, "ltv_subscription_12m_pln": 0.0, "revenue_cv_ffs": 0.0, "revenue_cv_subscription": 0.0}
            continue
        gw = sum(w[p["id"]] for p, _, _ in grp)
        contrib_ffs = sum(w[p["id"]] * (p["expected_annual_visits"] / 12.0 * (pr * (1 - comm) - variable_cost)) for p, _, pr in grp) / gw
        contrib_sub = sum(w[p["id"]] * (fee * (1 - comm) - variable_cost * (u / 12.0) - EXTRAS_COST_RATIO * extras_value_month) for p, u, _ in grp) / gw
        s_ffs = 1.0 - MONTHLY_CHURN_FFS[c]
        s_sub = 1.0 - MONTHLY_CHURN_SUB
        ltv_ffs = sum(contrib_ffs * s_ffs ** m for m in range(12))
        ltv_sub = sum(contrib_sub * s_sub ** m for m in range(12))
        cv = sum(w[p["id"]] / math.sqrt(max(p["expected_annual_visits"] / 12.0, 0.01)) for p, _, _ in grp) / gw
        ltv[c] = {"adopters": round(gw, 1), "ltv_ffs_12m_pln": round(ltv_ffs, 2), "ltv_subscription_12m_pln": round(ltv_sub, 2),
                  "ltv_lift_pct": round((ltv_sub / ltv_ffs - 1) * 100, 1) if ltv_ffs else 0.0,
                  "revenue_cv_ffs": round(cv, 2), "revenue_cv_subscription": 0.0}
    adopt_class = {c: round(sum(w[p["id"]] for p, _, _ in by_class[c]) / (sum(w[p["id"]] for p in pool if p["condition_class"] == c) or 1.0) * 100, 1)
                   for c in "ABCDE"}
    return {"mode": "subscription", "fee_pln_month": fee, "ffs_price_pln": ffs_price,
            "population": "pacjenci kliniki (baza)" if ours_ids is not None else "wszyscy 250",
            "adoption_pct": round(adopt_w / pool_w * 100, 1),
            "adoption_by_class_pct": adopt_class,
            "adopters_real": round(adopt_w * scale, 1),
            "mrr_pln": round(mrr, 2), "arr_pln": round(mrr * 12, 2),
            "ltv_stabilization": ltv,
            "insight": "Abonament stabilizuje przychód: współczynnik zmienności (CV) spada do ~0 dla adoptantów, a LTV rośnie dzięki niższemu churnowi."}


# --------------------------------------------------------------------------- 4. A/B COMMS
DEFAULT_COMMS_A = ("Od 1 stycznia podnosimy ceny konsultacji. Taka jest decyzja zarządu, bez wyjątków. "
                   "Promocja -20% tylko do piątku dla stałych pacjentów!")
DEFAULT_COMMS_B = ("Od 1 stycznia aktualizujemy cennik konsultacji. Wyjaśniamy dlaczego: zainwestowaliśmy w nową aparaturę "
                   "diagnostyczną, wydłużyliśmy czas wizyty i pokrywamy rosnące koszty pracy. Szczegóły cennika znajdziesz "
                   "w rejestracji i na stronie; chętnie odpowiemy na pytania podczas rozmowy.")


def run_ab_comms(patients, scenario, cfo, weights=None, market_size=DEFAULT_MARKET_SIZE, price_change_pct=25.0,
                 text_a=None, text_b=None, months=12, google_rating=4.8, google_reviews=140, base_cac=180.0,
                 monthly_ad_revenue=30000.0) -> Dict[str, Any]:
    variants = {}
    for label, text in (("A", text_a or DEFAULT_COMMS_A), ("B", text_b or DEFAULT_COMMS_B)):
        info = analyze_comms(text)
        comp = audit(text, monthly_ad_revenue=monthly_ad_revenue)
        sc = copy.deepcopy(scenario)
        sc["new_price"] = round(sc["base_price"] * (1 + price_change_pct / 100.0), 2)
        sc["transparent_comms"] = info["transparent"]
        sc["comms_harshness"] = info["harshness"]
        sc["ethics_penalty"] = comp["ethics_conversion_penalty"]
        fc = simulate_12m(patients, sc, cfo, weights, market_size, months, google_rating, google_reviews, base_cac)
        s = fc["summary"]
        variants[label] = {
            "text": text, "analysis": info,
            "compliance_score": comp["compliance_score"],
            "compliance_expected_risk_cost_pln": comp["risk"]["expected_cost_pln"],
            "churn_pct": s["churn_final_pct"], "one_star_total": s["one_star_total"],
            "rating_min": s["rating_min"], "rating_final": s["rating_final"],
            "ebitda_12m": s["ebitda_12m"],
            "risk_adjusted_ebitda_12m": round(s["ebitda_12m"] - comp["risk"]["expected_cost_pln"], 2),
            "outraged_patients": s["outraged_patients"],
        }
    a, b = variants["A"], variants["B"]
    winner = "B" if b["risk_adjusted_ebitda_12m"] >= a["risk_adjusted_ebitda_12m"] else "A"
    return {"mode": "ab-comms", "price_change_pct": price_change_pct, "variants": variants,
            "delta_B_minus_A": {
                "churn_pct": round(b["churn_pct"] - a["churn_pct"], 1),
                "one_star_total": round(b["one_star_total"] - a["one_star_total"], 1),
                "risk_adjusted_ebitda_12m": round(b["risk_adjusted_ebitda_12m"] - a["risk_adjusted_ebitda_12m"], 2),
            },
            "winner": winner}
