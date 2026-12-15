"""MODUŁ 5 — KALIBRACJA LOKALNA (BYOD: Bring Your Own Data).

Dopasowuje uniwersalną kohortę 250 pacjentów do konkretnej placówki bez utraty różnorodności:
* tryb profilowy (``--clinic-profile "location=Metropolia|Przedmieścia premium;specialty=stomatologia;segment=premium;target_volume=250"``)
  — wagi 0.2–3.0 znormalizowane do target_volume;
* tryb CSV (``--csv-path``; kolumny age, location, visit_price_pln, condition_class) — Iterative Proportional
  Fitting (IPF) rozkładów brzegowych: wiek, lokalizacja, klasa schorzenia i pasmo cenowe.
Wynik zapisuje do ``data/calibration_profile.json``.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

W_MIN, W_MAX = 0.2, 3.0
WEALTH_ORDER = ["Przetrwanie", "Oszczędny", "Średnia niższa", "Średnia wyższa", "Zamożny", "UHNW"]
LOCATIONS = ["Metropolia", "Miasto średnie", "Małe miasteczko", "Wieś", "Przedmieścia premium"]
AGE_BANDS = [("18-25", 18, 25), ("26-35", 26, 35), ("36-45", 36, 45), ("46-59", 46, 59), ("60-64", 60, 64), ("65+", 65, 200)]
PRICE_BANDS = ["budżet (<300)", "średni (300-700)", "premium (>700)"]
WEALTH_TO_PRICE_BAND = {"Przetrwanie": PRICE_BANDS[0], "Oszczędny": PRICE_BANDS[0],
                        "Średnia niższa": PRICE_BANDS[1], "Średnia wyższa": PRICE_BANDS[1],
                        "Zamożny": PRICE_BANDS[2], "UHNW": PRICE_BANDS[2]}

SPECIALTY_CLASS = {
    "stomatologia": {"A": 1.4, "B": 0.6, "C": 2.2, "D": 0.5, "E": 0.4},
    "estetyka": {"A": 0.5, "B": 0.5, "C": 2.5, "D": 1.2, "E": 0.7},
    "longevity": {"A": 0.4, "B": 1.2, "C": 0.8, "D": 2.8, "E": 1.0},
    "ogólna": {"A": 1.5, "B": 2.0, "C": 0.6, "D": 0.7, "E": 1.0},
    "psychiatria": {"A": 0.4, "B": 0.8, "C": 0.3, "D": 0.5, "E": 3.0},
}
SEGMENT_WEALTH = {
    "premium": dict(zip(WEALTH_ORDER, [0.3, 0.5, 0.8, 1.4, 2.0, 2.5])),
    "mid": dict(zip(WEALTH_ORDER, [0.6, 0.9, 1.5, 1.5, 0.8, 0.4])),
    "budget": dict(zip(WEALTH_ORDER, [2.2, 2.0, 1.4, 0.6, 0.3, 0.15])),
}
LOCATION_MATCH, LOCATION_MISS = 2.0, 0.6


def age_band(age: int) -> str:
    for label, lo, hi in AGE_BANDS:
        if lo <= age <= hi:
            return label
    return AGE_BANDS[-1][0]


def price_band(price: float) -> str:
    if price < 300:
        return PRICE_BANDS[0]
    if price <= 700:
        return PRICE_BANDS[1]
    return PRICE_BANDS[2]


def normalize_with_bounds(weights: List[float], total: float, lo: float = W_MIN, hi: float = W_MAX,
                          iterations: int = 200) -> List[float]:
    """Skaluje wagi tak, by sumowały się do `total`, nie wychodząc poza [lo, hi] (water-filling)."""
    n = len(weights)
    if n == 0:
        return []
    x = [max(v, 1e-9) for v in weights]
    if total <= lo * n:
        return [lo] * n
    if total >= hi * n:
        return [hi] * n

    def clipped_sum(k: float) -> float:
        return sum(min(max(v * k, lo), hi) for v in x)

    k_lo, k_hi = 1e-9, 1e9
    for _ in range(max(iterations, 100)):
        k = (k_lo * k_hi) ** 0.5
        if clipped_sum(k) < total:
            k_lo = k
        else:
            k_hi = k
    k = (k_lo * k_hi) ** 0.5
    return [min(max(v * k, lo), hi) for v in x]


def parse_profile(text: str) -> Dict[str, Any]:
    prof: Dict[str, Any] = {}
    sep = ";" if ";" in text else ","
    for part in text.split(sep):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k, v = k.strip().lower(), v.strip()
        if k == "location":
            prof["location"] = [x.strip() for x in v.split("|") if x.strip()]
        elif k == "target_volume":
            prof["target_volume"] = float(v)
        else:
            prof[k] = v.lower()
    if prof.get("specialty") and prof["specialty"] not in SPECIALTY_CLASS:
        raise ValueError("Nieznana specjalizacja: %s (dostępne: %s)" % (prof["specialty"], ", ".join(SPECIALTY_CLASS)))
    if prof.get("segment") and prof["segment"] not in SEGMENT_WEALTH:
        raise ValueError("Nieznany segment: %s (premium|mid|budget)" % prof["segment"])
    for loc in prof.get("location", []):
        if loc not in LOCATIONS:
            raise ValueError("Nieznana lokalizacja: %s (dostępne: %s)" % (loc, ", ".join(LOCATIONS)))
    return prof


def calibrate_profile(patients: List[Dict[str, Any]], profile: Dict[str, Any]) -> Dict[str, Any]:
    target = float(profile.get("target_volume", len(patients)))
    raw = []
    for p in patients:
        f = 1.0
        locs = profile.get("location")
        if locs:
            f *= LOCATION_MATCH if p["location"] in locs else LOCATION_MISS
        if profile.get("specialty"):
            f *= SPECIALTY_CLASS[profile["specialty"]][p["condition_class"]]
        if profile.get("segment"):
            f *= SEGMENT_WEALTH[profile["segment"]][p["wealth_tier"]]
        raw.append(min(max(f, W_MIN), W_MAX))
    weights = normalize_with_bounds(raw, target)
    return _package("profile", patients, weights, target, {"profile": profile})


def read_csv(path: str) -> List[Dict[str, Any]]:
    rows = []
    with open(path, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            rows.append({
                "age": int(float(r["age"])), "location": r["location"].strip(),
                "visit_price_pln": float(r["visit_price_pln"]), "condition_class": r["condition_class"].strip().upper(),
            })
    return rows


def _patient_cats(p: Dict[str, Any]) -> Dict[str, str]:
    return {"age": age_band(p["age"]), "location": p["location"], "class": p["condition_class"],
            "price": WEALTH_TO_PRICE_BAND[p["wealth_tier"]]}


def _csv_targets(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    n = float(len(rows))
    tg: Dict[str, Dict[str, float]] = {"age": {}, "location": {}, "class": {}, "price": {}}
    for r in rows:
        for dim, key in (("age", age_band(r["age"])), ("location", r["location"]),
                         ("class", r["condition_class"]), ("price", price_band(r["visit_price_pln"]))):
            tg[dim][key] = tg[dim].get(key, 0.0) + 1.0 / n
    return tg


def calibrate_csv(patients: List[Dict[str, Any]], rows: List[Dict[str, Any]], target_volume: Optional[float] = None,
                  iterations: int = 200, tol: float = 1e-4, floor_share: float = 0.01) -> Dict[str, Any]:
    if not rows:
        raise ValueError("Pusty plik CSV")
    target = float(target_volume or len(patients))
    targets = _csv_targets(rows)
    cats = [_patient_cats(p) for p in patients]
    # kategorie nieobecne w CSV dostają minimalny udział, by nie wyzerować różnorodności
    all_values = {
        "age": [a[0] for a in AGE_BANDS], "location": LOCATIONS, "class": list("ABCDE"), "price": PRICE_BANDS,
    }
    for dim, vals in all_values.items():
        for v in vals:
            targets[dim].setdefault(v, 0.0)
        s = 0.0
        for v in vals:
            targets[dim][v] = max(targets[dim][v], floor_share)
            s += targets[dim][v]
        for v in vals:
            targets[dim][v] /= s
    w = [target / len(patients)] * len(patients)
    baseline_err = _max_error(w, cats, targets, target)
    err = 1.0
    used = 0
    for it in range(iterations):
        used = it + 1
        for dim in ("age", "location", "class", "price"):
            sums: Dict[str, float] = {}
            for wi, c in zip(w, cats):
                sums[c[dim]] = sums.get(c[dim], 0.0) + wi
            for i, c in enumerate(cats):
                cur = sums.get(c[dim], 0.0)
                if cur > 0:
                    # IPF z ograniczeniem wag do [W_MIN, W_MAX] (wagi nigdy nie wychodzą poza zakres)
                    w[i] = min(W_MAX, max(W_MIN, w[i] * targets[dim][c[dim]] * target / cur))
        scale_all = target / sum(w)
        w = [min(W_MAX, max(W_MIN, x * scale_all)) for x in w]
        err = _max_error(w, cats, targets, target)
        if err < tol:
            break
    w = normalize_with_bounds(w, target)
    err = _max_error(w, cats, targets, target)
    res = _package("csv", patients, w, target, {"csv_rows": len(rows)})
    res["fit"] = {"iterations": used, "uniform_max_abs_marginal_error": round(baseline_err, 5), "max_abs_marginal_error": round(err, 5),
                  "targets": {d: {k: round(v, 4) for k, v in m.items()} for d, m in targets.items()},
                  "achieved": _achieved(w, cats, target)}
    return res


def _achieved(w, cats, target):
    out: Dict[str, Dict[str, float]] = {}
    for dim in ("age", "location", "class", "price"):
        d: Dict[str, float] = {}
        for wi, c in zip(w, cats):
            d[c[dim]] = d.get(c[dim], 0.0) + wi / target
        out[dim] = {k: round(v, 4) for k, v in sorted(d.items())}
    return out


def _max_error(w, cats, targets, target) -> float:
    err = 0.0
    for dim in ("age", "location", "class", "price"):
        d: Dict[str, float] = {}
        for wi, c in zip(w, cats):
            d[c[dim]] = d.get(c[dim], 0.0) + wi / target
        for k, tv in targets[dim].items():
            err = max(err, abs(d.get(k, 0.0) - tv))
    return err


def _package(mode, patients, weights, target, extra) -> Dict[str, Any]:
    n_eff = (sum(weights) ** 2) / sum(x * x for x in weights)
    out = {
        "mode": mode,
        "target_volume": target,
        "weights": {p["id"]: round(x, 4) for p, x in zip(patients, weights)},
        "stats": {
            "sum_weights": round(sum(weights), 3), "min_weight": round(min(weights), 3),
            "max_weight": round(max(weights), 3), "effective_sample_size": round(n_eff, 1),
            "diversity_pct": round(n_eff / len(weights) * 100, 1),
        },
    }
    out.update(extra)
    return out


def save_profile(result: Dict[str, Any], path: str) -> str:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_weights(path: str) -> Dict[str, float]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: float(v) for k, v in data["weights"].items()}
