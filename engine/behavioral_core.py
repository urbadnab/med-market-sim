"""RDZEŃ BEHAWIORALNY — użyteczność decyzyjna pacjenta.

Dla każdego pacjenta wylicza decyzję: ``our_clinic``, nazwę konkretnego konkurenta albo ``drop_out_nfz``.
Uwzględnia: max_wtp_pln (+25% przy BNPL 0%), efekt Veblena, bunt moralny (1★), regułę bólu
(pilność obniża wrażliwość cenową, ale mocno karze czas oczekiwania), koszt zmiany dostawcy
i próg przyciągania konkurenta. Wszystko deterministyczne (brak losowości).
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

OUR = "our_clinic"
NFZ = "drop_out_nfz"
CHURNED = "churned_outrage"

# Indeks cenowy usług wg klasy schorzenia (cena bazowa = średnia wizyta konsultacyjna).
CLASS_PRICE_INDEX = {"A": 1.0, "B": 0.85, "C": 1.5, "D": 1.35, "E": 0.95}
TIER_QUALITY = {"premium": 1.05, "budget": 0.80, "chain": 0.85}

OUTRAGE_INCREASE_THRESHOLD_PCT = 15.0
OUTRAGE_RISK_THRESHOLD = 55
VEBLEN_MIN = 60
PULL_BASE = 0.25
PULL_EXTRA_MAX = 0.20
VEBLEN_DISCOUNT_LIMIT = 0.80  # cena < 80% średniej konkurentów Premium (czyli o >20% niższa)

DEFAULT_COMPETITORS = [
    {"name": "Klinika Premium Medica", "tier": "premium", "price": 540.0, "wait_days": 6, "marketing": 0.0},
    {"name": "Budżet-Med Sieć", "tier": "budget", "price": 300.0, "wait_days": 9, "marketing": 0.0},
]


def default_scenario(**overrides: Any) -> Dict[str, Any]:
    s = {
        "base_price": 450.0,          # dotychczasowa cena bazowa wizyty (PLN)
        "new_price": None,            # nowa cena; None = bez zmiany
        "our_wait_days": 3.0,
        "nfz_wait_days": 60.0,
        "competitors": copy.deepcopy(DEFAULT_COMPETITORS),
        "transparent_comms": False,
        "comms_harshness": 0.0,       # 0..1 — surowość komunikatu o podwyżce
        "bnpl_zero": False,
        "google_rating": 4.8,
        "ethics_penalty": 0.0,        # 0..1 — z audytu Compliance (bije w Eko-Purystów i Tradycjonalistów)
        "cac_mult": 1.0,
    }
    s.update(overrides)
    if s["new_price"] is None:
        s["new_price"] = s["base_price"]
    return s


def price_increase_pct(s: Dict[str, Any]) -> float:
    return (s["new_price"] - s["base_price"]) / s["base_price"] * 100.0


def initial_incumbent(p: Dict[str, Any], s: Dict[str, Any]) -> Optional[str]:
    rel = p["market_relation"]
    comps = s["competitors"]
    if rel in ("Lojalny pacjent kliniki", "Niezadowolony pacjent kliniki"):
        return OUR
    if rel == "Wyłącznie NFZ":
        return NFZ
    if rel == "Pacjent konkurencji Premium":
        prem = [c for c in comps if c.get("tier") == "premium"]
        pool = prem or sorted(comps, key=lambda c: -c["price"])
        return pool[0]["name"] if pool else None
    if rel == "Pacjent konkurencji Budżetowej":
        bud = [c for c in comps if c.get("tier") == "budget"]
        pool = bud or sorted(comps, key=lambda c: c["price"])
        return pool[0]["name"] if pool else None
    return None


def build_options(s: Dict[str, Any]) -> List[Dict[str, Any]]:
    rating = s["google_rating"]
    opts = [{
        "name": OUR, "kind": "our", "price": s["new_price"], "wait": s["our_wait_days"],
        "quality": 1.0 + 0.15 * (rating - 4.8) + s.get("our_quality_bonus", 0.0), "tier": "own", "marketing": 0.0,
    }]
    for c in s["competitors"]:
        tier = c.get("tier", "budget")
        opts.append({
            "name": c["name"], "kind": "comp", "price": c["price"], "wait": c.get("wait_days", 5),
            "quality": c.get("quality", TIER_QUALITY.get(tier, 0.8)), "tier": tier,
            "marketing": c.get("marketing", 0.0),
        })
    opts.append({"name": NFZ, "kind": "nfz", "price": 0.0, "wait": s["nfz_wait_days"],
                 "quality": 0.45, "tier": "public", "marketing": 0.0})
    return opts


def prepare_context(s: Dict[str, Any]) -> Dict[str, Any]:
    opts = build_options(s)
    prem = [o["price"] for o in opts if o["tier"] == "premium"]
    return {
        "options": opts,
        "prices": {o["name"]: o["price"] for o in opts},
        "avg_premium": (sum(prem) / len(prem)) if prem else None,
        "inc_pct": price_increase_pct(s),
    }


def _wtp_eff(p: Dict[str, Any], s: Dict[str, Any]) -> float:
    w = float(p["metrics"]["max_wtp_pln"])
    if s.get("bnpl_zero") and p["payment_method"] == "MediRaty (BNPL)":
        w *= 1.25
    return max(w, 1.0)


def _urg(p: Dict[str, Any]) -> float:
    return p["urgency_score"] / 100.0


def _price_k(p: Dict[str, Any]) -> float:
    """Wrażliwość cenowa; ból (pilność) ją obniża."""
    return (0.35 + 1.1 * p["metrics"]["price_sensitivity"] / 100.0) * (1.0 - 0.55 * _urg(p))


def _wait_w(p: Dict[str, Any]) -> float:
    """Kara za 1 dzień oczekiwania — rośnie kwadratowo z pilnością (reguła Bólu)."""
    return 0.004 + 0.07 * _urg(p) ** 2


def outrage_status(p: Dict[str, Any], s: Dict[str, Any], incumbent: Optional[str], announce: bool,
                   inc_pct: float) -> Dict[str, Any]:
    """Zwraca {'outraged': bool, 'penalty': float} dla istniejącego pacjenta kliniki."""
    if not announce or incumbent != OUR or inc_pct <= OUTRAGE_INCREASE_THRESHOLD_PCT:
        return {"outraged": False, "penalty": 0.0}
    mor = p["metrics"]["moral_outrage_risk"]
    harsh = float(s.get("comms_harshness", 0.0))
    if s.get("transparent_comms"):
        outraged = inc_pct > 30.0 and mor >= 80
        mild = 0.0
    else:
        outraged = mor >= OUTRAGE_RISK_THRESHOLD - 20.0 * harsh
        mild = 0.5 * (mor / 100.0) * min(1.0, (inc_pct - OUTRAGE_INCREASE_THRESHOLD_PCT) / 30.0)
    if outraged:
        pen = 1.6 * (mor / 100.0) * min(1.5, (inc_pct - OUTRAGE_INCREASE_THRESHOLD_PCT) / 20.0)
        return {"outraged": True, "penalty": pen}
    return {"outraged": False, "penalty": mild}


def _utility(p, s, o, incumbent, ctx, out, grudge):
    m = p["metrics"]
    idx = CLASS_PRICE_INDEX.get(p["condition_class"], 1.0)
    wtp = _wtp_eff(p, s)
    wv = p["medical_worldview"]
    c: Dict[str, float] = {}

    q = o["quality"]
    if o["tier"] == "premium" and wv == "Statusowy":
        q += 0.15
    if o["tier"] == "budget" and wv == "Statusowy":
        q -= 0.10
    if o["kind"] == "comp" and wv == "Techno-Entuzjasta" and o.get("marketing", 0) > 0:
        q += 0.10
    c["quality"] = q

    price = o["price"] * idx
    if o["kind"] != "nfz":
        c["price"] = -_price_k(p) * price / wtp
        if price > wtp:
            c["over_budget"] = -2.5 * (price / wtp - 1.0)
    c["wait"] = -_wait_w(p) * o["wait"] * (0.25 if o["kind"] == "nfz" else 1.0)

    if o["name"] == incumbent:
        c["switching_friction"] = 0.6 * m["switching_friction"] / 100.0
    if o["kind"] == "comp":
        # Próg przyciągania: konkurent „zauważalnie” tańszy od nas (>= competitor_pull_threshold_pct)
        # dostaje premię. Reguła zależy tylko od cen (nie od stanu pacjenta), więc nie powoduje oscylacji.
        our_price = ctx["prices"][OUR]
        if our_price:
            adv = (our_price - o["price"]) / our_price * 100.0
            thr = m["competitor_pull_threshold_pct"]
            if adv >= thr:
                c["competitor_pull"] = PULL_BASE + min(PULL_EXTRA_MAX, 0.01 * (adv - thr))

    if o.get("marketing", 0) > 0 and p["market_relation"] == "Świeży pacjent z rynku":
        c["marketing_pull"] = 0.35 * o["marketing"]

    avg_prem = ctx["avg_premium"]
    if o["kind"] != "nfz" and avg_prem and m["veblen_effect"] >= VEBLEN_MIN:
        ratio = o["price"] / avg_prem
        veb = m["veblen_effect"] / 100.0
        if ratio < VEBLEN_DISCOUNT_LIMIT:
            c["veblen"] = -veb * (0.5 + 2.0 * (VEBLEN_DISCOUNT_LIMIT - ratio))
        else:
            c["veblen"] = 0.5 * veb * min(ratio - VEBLEN_DISCOUNT_LIMIT, 0.4) / 0.4

    if o["kind"] == "nfz" and p["market_relation"] == "Wyłącznie NFZ":
        c["nfz_habit"] = 0.15

    if o["kind"] == "our":
        rating = s["google_rating"]
        if rating < 4.5 and (p["health_vision"] == "Anxious Checker"
                             or p["market_relation"] == "Świeży pacjent z rynku"
                             or p["moral_values"] == "Rodzinny Altruista"):
            c["rating_penalty"] = -1.0 * (4.5 - rating)
        eth = float(s.get("ethics_penalty", 0.0))
        if eth > 0 and p["moral_values"] in ("Eko-Purysta", "Tradycjonalista"):
            c["ethics_penalty"] = -1.2 * eth
        pen = out["penalty"] if out["penalty"] else grudge
        if pen:
            c["moral_outrage"] = -pen
    return sum(c.values()), c


def decide(p: Dict[str, Any], s: Dict[str, Any], weight: float = 1.0, incumbent: Any = "__auto__",
           announce: bool = True, ctx: Optional[Dict[str, Any]] = None, grudge: float = 0.0) -> Dict[str, Any]:
    """Decyzja pojedynczego pacjenta. Zwraca słownik z decyzją, flagami buntu i najważniejszymi czynnikami."""
    ctx = ctx or prepare_context(s)
    if incumbent == "__auto__":
        incumbent = initial_incumbent(p, s)
    out = outrage_status(p, s, incumbent, announce, ctx["inc_pct"])
    best, best_u, best_c, utils = None, -1e9, {}, {}
    for o in ctx["options"]:
        u, comps = _utility(p, s, o, incumbent, ctx, out, grudge)
        utils[o["name"]] = round(u, 3)
        if u > best_u:
            best, best_u, best_c = o, u, comps
    decision = best["name"]
    idx = CLASS_PRICE_INDEX.get(p["condition_class"], 1.0)
    outraged = out["outraged"]
    drivers = sorted(best_c.items(), key=lambda kv: -abs(kv[1]))[:4]
    return {
        "id": p["id"],
        "weight": weight,
        "decision": decision,
        "incumbent": incumbent,
        "utilities": utils,
        "price_paid": round(best["price"] * idx, 2) if best["kind"] != "nfz" else 0.0,
        "outrage": outraged,
        "outrage_review_1star": outraged,
        "permanent_churn": outraged,
        "paid_once": bool(outraged and decision == OUR),
        "class_a_pain_payer": bool(outraged and decision == OUR and p["condition_class"] == "A"),
        "grudge": round(out["penalty"], 3),
        "drivers": [(k, round(v, 3)) for k, v in drivers],
    }


def decide_all(patients: List[Dict[str, Any]], s: Dict[str, Any], weights: Optional[Dict[str, float]] = None,
               incumbents: Optional[Dict[str, Any]] = None, excluded: Optional[set] = None,
               announce: bool = True, grudges: Optional[Dict[str, float]] = None) -> List[Dict[str, Any]]:
    weights = weights or {}
    incumbents = incumbents or {}
    excluded = excluded or set()
    grudges = grudges or {}
    ctx = prepare_context(s)
    out = []
    for p in patients:
        w = weights.get(p["id"], 1.0)
        if p["id"] in excluded:
            out.append({"id": p["id"], "weight": w, "decision": CHURNED, "incumbent": CHURNED, "utilities": {},
                        "price_paid": 0.0, "outrage": False, "outrage_review_1star": False,
                        "permanent_churn": True, "paid_once": False, "class_a_pain_payer": False,
                        "grudge": 0.0, "drivers": []})
            continue
        inc = incumbents[p["id"]] if p["id"] in incumbents else "__auto__"
        out.append(decide(p, s, w, inc, announce, ctx, grudges.get(p["id"], 0.0)))
    return out


def explain(decision: Dict[str, Any]) -> str:
    """Krótkie uzasadnienie decyzji (z czynników użyteczności)."""
    labels = {
        "quality": "postrzegana jakość", "price": "cena", "over_budget": "przekroczony budżet",
        "wait": "czas oczekiwania", "switching_friction": "koszt zmiany dostawcy",
        "competitor_pull": "przyciąganie cenowe konkurenta", "veblen": "efekt Veblena (sygnał jakości ceną)",
        "moral_outrage": "bunt moralny wobec podwyżki", "rating_penalty": "niższa ocena w Google Maps",
        "ethics_penalty": "etyka komunikatu reklamowego", "marketing_pull": "agresywny marketing konkurenta",
        "nfz_habit": "przyzwyczajenie do NFZ",
    }
    parts = ["%s %+.2f" % (labels.get(k, k), v) for k, v in decision.get("drivers", [])[:3]]
    return "; ".join(parts)
