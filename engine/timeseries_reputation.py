"""MODUŁ 2 — SYMULACJA 12-MIESIĘCZNA, KASKADA OCEN GOOGLE MAPS I LTV.

Pętla miesięczna m = 1..12:
* 1★ od zbuntowanych pacjentów (M1–M2), publikowane z prawdopodobieństwem wom_multiplier/100 i ważone ich
  głośnością (wom_multiplier) — głośne skargi obniżają widoczność bardziej;
* 5★ od zadowolonych lojalnych (≈12%/rok) i nowo pozyskanych (≈12% konwertujących);
* sprzężenie zwrotne: ocena <4.5★ obniża użyteczność segmentów Anxious Checker / Świeży pacjent z rynku /
  Rodzinny Altruista oraz podnosi effective_cac (do +60% przy 4.0★);
* LTV per klasa A–E, skumulowany churn, miesięczna i skumulowana EBITDA.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .behavioral_core import OUR
from .cfo_capacity import DEFAULT_MARKET_SIZE, simulate_market

POSITIVE_REVIEW_RATE = 0.12      # odsetek zadowolonych publikujących opinię
REPLACEMENT_RATE = 0.03          # miesięczny zakup pacjentów w miejsce naturalnej utraty (CAC)


def effective_cac(base_cac: float, rating: float, cac_mult: float = 1.0) -> float:
    """CAC rośnie do +60% przy ocenie 4.0★ (liniowo od 4.5★)."""
    penalty = 0.6 * min(1.0, max(0.0, (4.5 - rating) / 0.5))
    return base_cac * cac_mult * (1.0 + penalty)


def simulate_12m(patients: List[Dict[str, Any]], scenario: Dict[str, Any], cfo: Dict[str, float],
                 weights: Optional[Dict[str, float]] = None, market_size: float = DEFAULT_MARKET_SIZE,
                 months: int = 12, google_rating: float = 4.8, google_reviews: int = 140,
                 base_cac: float = 180.0) -> Dict[str, Any]:
    weights = weights or {}

    def w(pid: str) -> float:
        return weights.get(pid, 1.0)

    pmap = {p["id"]: p for p in patients}
    wsum = sum(w(p["id"]) for p in patients) or 1.0
    scale = market_size / wsum
    comm = cfo["doctor_commission_pct"] / 100.0
    var_cost = cfo["variable_cost"]
    cac_mult = scenario.get("cac_mult", 1.0)

    # --- stan wyjściowy (przed zmianą ceny): baza pacjentów kliniki ---
    base_sc = dict(scenario)
    base_sc.update(new_price=scenario["base_price"], google_rating=google_rating, ethics_penalty=0.0)
    base_res = simulate_market(patients, base_sc, cfo, weights, market_size, announce=False)
    incumbents = {d["id"]: d["decision"] for d in base_res["decisions"]}
    baseline_ours = {d["id"] for d in base_res["decisions"] if d["decision"] == OUR}
    baseline_weight = sum(w(i) for i in baseline_ours) or 1.0
    baseline_cac = effective_cac(base_cac, google_rating, cac_mult)
    baseline_replacement = REPLACEMENT_RATE * baseline_weight * scale * baseline_cac
    baseline_ebitda = base_res["pnl"]["ebitda"] - baseline_replacement

    rating_sum = google_rating * google_reviews
    rating_w = float(google_reviews)
    reviews_count = float(google_reviews)
    one_star_cum = 0.0
    prev_ours = set(baseline_ours)
    ever_ours = set(baseline_ours)
    churned: set = set()
    grudges: Dict[str, float] = {}
    neg_schedule: Dict[int, List[tuple]] = {}
    outraged_ids: List[str] = []
    class_contrib = {c: 0.0 for c in "ABCDE"}
    cum_ebitda = 0.0
    monthly: List[Dict[str, Any]] = []

    for m in range(1, months + 1):
        rating = max(1.0, rating_sum / rating_w)
        sc = dict(scenario)
        sc["google_rating"] = rating
        res = simulate_market(patients, sc, cfo, weights, market_size, incumbents=incumbents, excluded=churned,
                              announce=(m == 1), grudges=grudges)
        decisions = res["decisions"]
        pnl = res["pnl"]
        ours = {d["id"] for d in decisions if d["decision"] == OUR}
        new_ids = ours - prev_ours

        if m == 1:
            for d in decisions:
                if d["outrage_review_1star"]:
                    pid = d["id"]
                    wom = pmap[pid]["metrics"]["wom_multiplier"]
                    n = w(pid) * wom / 100.0          # prawdopodobieństwo publikacji ∝ wom/100
                    factor = 1.0 + wom / 200.0        # waga głośności (widoczność)
                    neg_schedule.setdefault(1, []).append((0.5 * n, factor))
                    neg_schedule.setdefault(2, []).append((0.5 * n, factor))
                    outraged_ids.append(pid)
                if d["grudge"]:
                    grudges[d["id"]] = d["grudge"]
        outraged_now = set(outraged_ids) if m == 1 else set()

        new_w = sum(w(i) for i in new_ids)
        retained_w = sum(w(i) for i in (ours & prev_ours) - outraged_now)
        pos = POSITIVE_REVIEW_RATE * new_w + POSITIVE_REVIEW_RATE / 12.0 * retained_w
        rating_sum += 5.0 * pos
        rating_w += pos
        reviews_count += pos
        for n, factor in neg_schedule.get(m, []):
            rating_sum += 1.0 * n * factor
            rating_w += n * factor
            reviews_count += n
            one_star_cum += n
        new_rating = max(1.0, rating_sum / rating_w)

        cac = effective_cac(base_cac, rating, cac_mult)
        acquired_real = new_w * scale + REPLACEMENT_RATE * sum(w(i) for i in ours) * scale
        cac_spend = acquired_real * cac
        ebitda = pnl["ebitda"] - cac_spend
        cum_ebitda += ebitda

        frac = pnl["delivered_fraction"]
        for d in decisions:
            if d["decision"] == OUR:
                pc = pmap[d["id"]]["condition_class"]
                visits = d["visits_demand"] * frac
                class_contrib[pc] += visits * (d["price_paid"] * (1.0 - comm) - var_cost)
        ever_ours |= ours

        lost_w = sum(w(i) for i in baseline_ours - ours)
        churn_cum = lost_w / baseline_weight * 100.0

        monthly.append({
            "month": m,
            "revenue": pnl["revenue"],
            "visits": pnl["delivered_visits"],
            "utilization_pct": pnl["utilization_pct"],
            "ebitda_before_cac": pnl["ebitda"],
            "cac_spend": round(cac_spend, 2),
            "effective_cac": round(cac, 2),
            "ebitda": round(ebitda, 2),
            "cum_ebitda": round(cum_ebitda, 2),
            "google_rating": round(new_rating, 3),
            "google_reviews": int(round(reviews_count)),
            "one_star_cum": round(one_star_cum, 1),
            "churn_cum_pct": round(churn_cum, 1),
            "our_share_pct": res["our_share_pct"],
            "new_patients": round(new_w * scale, 1),
        })

        if m == 1:
            churned |= outraged_now
        for d in decisions:
            if d["decision"] != "churned_outrage":
                incumbents[d["id"]] = d["decision"]
        prev_ours = ours

    # --- LTV per klasa ---
    served: Dict[str, float] = {c: 0.0 for c in "ABCDE"}
    for pid in ever_ours:
        served[pmap[pid]["condition_class"]] += w(pid) * scale
    ltv = {}
    for c in "ABCDE":
        ltv[c] = {
            "patients_served": round(served[c], 1),
            "contribution_12m_pln": round(class_contrib[c], 2),
            "ltv_12m_pln": round(class_contrib[c] / served[c], 2) if served[c] > 0 else 0.0,
        }
    total_served = sum(served.values())
    avg_ltv = sum(class_contrib.values()) / total_served if total_served else 0.0

    ratings = [x["google_rating"] for x in monthly]
    summary = {
        "months": months,
        "revenue_12m": round(sum(x["revenue"] for x in monthly), 2),
        "ebitda_12m": round(cum_ebitda, 2),
        "baseline_monthly_ebitda": round(baseline_ebitda, 2),
        "baseline_ebitda_12m": round(baseline_ebitda * months, 2),
        "ebitda_delta_vs_baseline_12m": round(cum_ebitda - baseline_ebitda * months, 2),
        "rating_start": google_rating,
        "rating_min": round(min(ratings), 3) if ratings else google_rating,
        "rating_final": ratings[-1] if ratings else google_rating,
        "one_star_total": round(one_star_cum, 1),
        "churn_final_pct": monthly[-1]["churn_cum_pct"] if monthly else 0.0,
        "outraged_patients": len(outraged_ids),
        "outraged_ids": outraged_ids,
        "class_a_pain_payers": sum(1 for pid in outraged_ids if pmap[pid]["condition_class"] == "A"),
        "peak_effective_cac": max((x["effective_cac"] for x in monthly), default=baseline_cac),
        "avg_ltv_pln": round(avg_ltv, 2),
    }
    return {"monthly": monthly, "ltv_by_class": ltv, "summary": summary, "baseline": base_res["pnl"],
            "baseline_share_pct": base_res["our_share_pct"]}
