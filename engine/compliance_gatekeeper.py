"""MODUŁ 3 — COMPLIANCE GATEKEEPER (stan prawny przyjęty w specyfikacji: grudzień 2026).

Deterministyczny audytor komunikatów cenowo-reklamowych w świetle czterech filarów:
1. Art. 14 Ustawy o działalności leczniczej + Art. 147a § 2 Kodeksu wykroczeń,
2. Art. 71 Kodeksu Etyki Lekarskiej (nowelizacja 2025, ust. 4 — odpowiedzialność także za kampanie agencji),
3. Polityka reklamowa Meta Ads (Zdrowie),
4. Art. 50 Rozporządzenia UE 2024/1689 (AI Act, obowiązki przejrzystości od sierpnia 2026).

UWAGA: to narzędzie heurystyczne (wyszukiwanie fraz + model kosztu ryzyka), nie porada prawna.
Wskazane przepisy odzwierciedlają założenia specyfikacji projektu — przed publikacją kampanii zweryfikuj je
z radcą prawnym / pełnomocnikiem ds. reklamy w ochronie zdrowia.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional

LEGAL_BASIS_DATE = "2026-12"

REF_UODL = "Art. 14 ust. 1–2 ustawy o działalności leczniczej; Art. 147a § 2 Kodeksu wykroczeń"
REF_KEL = "Art. 71 Kodeksu Etyki Lekarskiej (nowelizacja 2025, w tym ust. 4)"
REF_META = "Polityka reklamowa Meta Ads — Zdrowie i dobre samopoczucie / atrybuty osobiste"
REF_AI = "Art. 50 ust. 4 rozporządzenia (UE) 2024/1689 (AI Act) — obowiązek ujawnienia treści generowanych przez AI od 2 sierpnia 2026"

# (regex, bezpieczny zamiennik)
RULES: List[Dict[str, Any]] = [
    {"id": "UODL-WARTOSCIOWANIE", "pillar": "UoDL", "points": 18, "ref": REF_UODL,
     "label": "Wartościowanie / superlatywy (najlepszy, numer 1, bezkonkurencyjny)",
     "patterns": [
         (r"najleps\w+(?:\s+\w+)?", "doświadczony zespół"),
         (r"(?<!\w)(?:numer|nr)\s*1(?!\d)|#1(?!\d)", "z wieloletnim doświadczeniem"),
         (r"bezkonkurencyjn\w+(?:\s+\w+)?", "oferta opisana w cenniku"),
         (r"najtańsz\w+(?:\s+\w+)?", "ceny jawne w cenniku"),
         (r"jedyn\w+\s+w\s+(?:polsce|mieście|regionie)", "działamy lokalnie"),
         (r"lider\w*\s+(?:w|na)\s+\w+", "z doświadczeniem w tej dziedzinie"),
     ]},
    {"id": "UODL-OBIETNICA-EFEKTU", "pillar": "UoDL", "points": 22, "ref": REF_UODL,
     "label": "Obietnica efektu leczenia (gwarancja, 100% skuteczności, bez bólu)",
     "patterns": [
         (r"100\s*%\s*(?:skuteczn\w+|pewn\w+|efekt\w*|bezpiecz\w+)", "skuteczność zależy od indywidualnej sytuacji klinicznej"),
         (r"gwarantuj\w+", "informujemy o możliwych efektach na konsultacji"),
         (r"gwarancj\w+", "informacja o przebiegu procedury"),
         (r"bez\s+bólu|bezbolesn\w+", "ze znieczuleniem dobranym przez lekarza"),
         (r"na\s+pewno|pewny\s+efekt|natychmiastow\w+\s+efekt\w*", "efekt oceni lekarz podczas konsultacji"),
     ]},
    {"id": "UODL-PRESJA-SPRZEDAZOWA", "pillar": "UoDL", "points": 20, "ref": REF_UODL,
     "label": "Agresywna presja sprzedażowa (promocja -%, tylko do piątku, ostatnie miejsca)",
     "patterns": [
         (r"promocj\w+(?:\s+[-−–]?\s*\d{1,2}\s*%)?", "aktualny cennik"),
         (r"[-−–]\s*\d{1,2}\s*%", "cena zgodna z cennikiem"),
         (r"rabat\w*|zniżk\w+|wyprzedaż\w*|okazj\w+|limitowan\w+(?:\s+\w+)?", "informacja o cenie"),
         (r"tylko\s+do\s+\w+|tylko\s+dziś|tylko\s+w\s+tym\s+tygodniu", "terminy według dostępności"),
         (r"ostatnie\s+\d+\s+miejsc\w*|do\s+wyczerpania\s+\w+", "terminy według dostępności"),
     ]},
    {"id": "KEL-REKLAMA-OSOBISTA", "pillar": "KEL", "points": 12, "ref": REF_KEL,
     "label": "Opinie pacjentów / porównania z innymi lekarzami / „tylko u nas”",
     "patterns": [
         (r"opini\w+\s+pacjent\w+|pacjenci\s+polecaj\w+|polecan\w+\s+przez\s+\w+", "rzetelna informacja o zakresie świadczeń"),
         (r"lepsz\w+\s+niż\s+\w+|w\s+przeciwieństwie\s+do\s+(?:innych|konkurencji)", "informacja o własnej ofercie"),
         (r"tylko\s+u\s+nas", "w naszej ofercie"),
     ]},
    {"id": "META-ATRYBUTY-OSOBISTE", "pillar": "META", "points": 25, "ref": REF_META,
     "label": "Przed i po / zwracanie się do cech osobistych / szybka przemiana",
     "patterns": [
         (r"(?:zdjęci\w+\s+)?(?:przed\s+i\s+po|before\s*(?:&|and)\s*after)", "informacje o przebiegu konsultacji"),
         (r"pozb(?:ą|a)d(?:ź|z)\s+się\s+\w+(?:\s+\w+)?", "dowiedz się więcej na konsultacji"),
         (r"kompleks(?:y|ów|ami|ach|om|u)?\b", "dolegliwości omawiane na konsultacji"),
         (r"szybk\w+\s+przemian\w+|metamorfoz\w+", "plan leczenia ustalany z lekarzem"),
         (r"schudnij|stracisz\s+\d+\s*kg", "indywidualny plan leczenia"),
         (r"czy\s+(?:masz|cierpisz|borykasz\s+się)\s+\w+", "umów konsultację"),
         (r"wstydzisz\s+się\s+\w+(?:\s+\w+)?", "umów konsultację"),
     ]},
]

# Założenia modelu kosztu ryzyka (jawne, do zmiany parametrami).
ASSUMPTIONS = {
    "kw_fine_max_pln": 5000.0,                 # górna granica grzywny za wykroczenie (art. 24 KW)
    "uodl_proceedings_cost_pln": 2000.0,       # koszt postępowania / obsługi prawnej
    "kel_defense_cost_pln": 15000.0,           # obrona w postępowaniu dyscyplinarnym + reputacja
    "meta_downtime_months": 2.0,               # miesiące bez reklam po blokadzie konta
    "meta_recovery_cost_pln": 3000.0,
    "ai_act_fine_pct_turnover": 3.0,           # górna granica kary dla naruszeń art. 50: 3% obrotu lub 15 mln EUR
    "ai_act_cap_eur": 15_000_000.0,
    "eur_pln": 4.30,
    "ai_act_enforcement_probability": 0.03,
    "meta_ban_k": 0.018,
}

SEVERITY_LABELS = [(25, "krytyczne"), (18, "wysokie"), (0, "średnie")]


def _severity(points: float) -> str:
    for threshold, label in SEVERITY_LABELS:
        if points >= threshold:
            return label
    return "średnie"


def _scan(text: str) -> List[Dict[str, Any]]:
    findings = []
    for rule in RULES:
        matches = []
        for pattern, repl in rule["patterns"]:
            for mt in re.finditer(pattern, text, flags=re.IGNORECASE | re.UNICODE):
                matches.append({"matched": mt.group(0).strip(), "replace_with": repl, "pattern": pattern})
        if matches:
            seen = set()
            uniq = []
            for mt in matches:
                key = mt["matched"].lower()
                if key not in seen:
                    seen.add(key)
                    uniq.append(mt)
            pts = rule["points"] + 3 * (len(uniq) - 1)
            pts = min(pts, rule["points"] * 1.5)
            findings.append({"rule": rule, "matches": uniq, "points": pts})
    return findings


def _mechanics(text: str) -> Dict[str, Any]:
    pct = re.findall(r"[-−–]\s*(\d{1,2})\s*%", text) + re.findall(r"(\d{1,2})\s*%\s*(?:taniej|rabat|zniżk)", text, re.I)
    return {
        "discount_pct": max([int(x) for x in pct], default=0),
        "deadline": bool(re.search(r"tylko\s+do\s+\w+|tylko\s+dziś|do\s+końca\s+\w+", text, re.I)),
        "scarcity": bool(re.search(r"ostatnie\s+\d+\s+miejsc|do\s+wyczerpania", text, re.I)),
    }


def audit(copy_text: str = "", uses_ai_visuals: bool = False, ai_disclosed: bool = False,
          agency_campaign: bool = False, monthly_ad_revenue: float = 30000.0,
          annual_revenue: float = 1_080_000.0, campaign_cost: float = 3000.0,
          promo_gross_gain: float = 15000.0, ebitda_pln: Optional[float] = None,
          assumptions: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    A = dict(ASSUMPTIONS)
    A.update(assumptions or {})
    text = copy_text or ""
    findings = _scan(text)

    pts = {"UoDL": 0.0, "KEL": 0.0, "META": 0.0, "AI_ACT": 0.0}
    violations: List[Dict[str, Any]] = []
    for f in findings:
        rule = f["rule"]
        pts[rule["pillar"]] += f["points"]
        for mt in f["matches"]:
            violations.append({
                "pillar": rule["pillar"], "rule_id": rule["id"], "matched": mt["matched"],
                "legal_ref": rule["ref"], "severity": _severity(rule["points"]),
                "points": round(f["points"] / len(f["matches"]), 1),
                "explanation": rule["label"], "safe_alternative": mt["replace_with"],
            })

    # KEL: odpowiedzialność zawodowa lekarza rośnie wraz z naruszeniami reklamowymi (i kampanią agencji).
    kel_derived = 0.5 * pts["UoDL"] * (1.2 if agency_campaign else 1.0)
    if agency_campaign and pts["UoDL"] > 0:
        violations.append({
            "pillar": "KEL", "rule_id": "KEL-AGENCJA", "matched": "(kampania prowadzona przez agencję)",
            "legal_ref": REF_KEL, "severity": "wysokie", "points": round(0.1 * pts["UoDL"], 1),
            "explanation": "Lekarz odpowiada zawodowo także za reklamę prowadzoną w jego imieniu przez agencję (ust. 4).",
            "safe_alternative": "Akceptacja treści przez lekarza i radcę przed publikacją; pisemne instrukcje dla agencji.",
        })
    pts["KEL"] += kel_derived

    if uses_ai_visuals and not ai_disclosed:
        pts["AI_ACT"] = 30.0
        violations.append({
            "pillar": "AI_ACT", "rule_id": "AIACT-ART50-BRAK-OZNACZENIA", "matched": "(grafiki AI bez ujawnienia)",
            "legal_ref": REF_AI, "severity": "krytyczne", "points": 30.0,
            "explanation": "Treści obrazowe wygenerowane lub zmanipulowane przez AI muszą być jasno oznaczone.",
            "safe_alternative": "Dodaj widoczne oznaczenie „Grafika wygenerowana przez AI” i nie przedstawiaj jej jako realnych efektów leczenia.",
        })
        if re.search(r"przed\s+i\s+po|before", text, re.I):
            pts["AI_ACT"] += 10.0
            violations.append({
                "pillar": "AI_ACT", "rule_id": "AIACT-AI-PRZED-PO", "matched": "(AI + przed i po)",
                "legal_ref": REF_AI, "severity": "krytyczne", "points": 10.0,
                "explanation": "Syntetyczne zdjęcia „przed i po” wprowadzają w błąd co do rzeczywistych efektów.",
                "safe_alternative": "Zrezygnuj z syntetycznych efektów leczenia.",
            })

    total_penalty = pts["UoDL"] + 0.5 * pts["KEL"] + pts["META"] + pts["AI_ACT"]
    score = int(max(0, min(100, round(100 - total_penalty))))
    ethics_penalty = round(min(1.0, total_penalty / 100.0), 3)

    # --- model kosztu ryzyka ---
    meta_x = pts["META"] + 0.25 * pts["UoDL"] + 0.15 * pts["AI_ACT"]
    meta_prob = round(100.0 * (1.0 - math.exp(-A["meta_ban_k"] * meta_x)), 1)
    p_uodl = min(0.6, pts["UoDL"] / 100.0)
    p_kel = min(0.5, pts["KEL"] / 150.0)
    uodl_exposure = (A["kw_fine_max_pln"] + A["uodl_proceedings_cost_pln"]) * max(1, len({v["rule_id"] for v in violations if v["pillar"] == "UoDL"}))
    kel_exposure = A["kel_defense_cost_pln"]
    meta_exposure = monthly_ad_revenue * A["meta_downtime_months"] + A["meta_recovery_cost_pln"]
    ai_exposure = min(annual_revenue * A["ai_act_fine_pct_turnover"] / 100.0, A["ai_act_cap_eur"] * A["eur_pln"])
    p_ai = A["ai_act_enforcement_probability"] if pts["AI_ACT"] > 0 else 0.0
    breakdown = {
        "UoDL": {"probability": round(p_uodl, 3), "exposure_pln": round(uodl_exposure if pts["UoDL"] else 0.0, 2),
                 "expected_pln": round(p_uodl * uodl_exposure, 2)},
        "KEL": {"probability": round(p_kel, 3), "exposure_pln": round(kel_exposure if pts["KEL"] else 0.0, 2),
                "expected_pln": round(p_kel * kel_exposure, 2)},
        "META": {"probability": round(meta_prob / 100.0, 3), "exposure_pln": round(meta_exposure if meta_x else 0.0, 2),
                 "expected_pln": round(meta_prob / 100.0 * meta_exposure, 2)},
        "AI_ACT": {"probability": round(p_ai, 3), "exposure_pln": round(ai_exposure if pts["AI_ACT"] else 0.0, 2),
                   "expected_pln": round(p_ai * ai_exposure, 2)},
    }
    expected_total = round(sum(b["expected_pln"] for b in breakdown.values()), 2)
    max_exposure = round(sum(b["exposure_pln"] for b in breakdown.values()), 2)

    safe = _rewrite(text) if text else ""
    recs = []
    seen = set()
    for v in violations:
        key = (v["rule_id"], v["matched"].lower())
        if key in seen:
            continue
        seen.add(key)
        recs.append({"original": v["matched"], "replace_with": v["safe_alternative"], "pillar": v["pillar"]})

    pillars = {}
    for name, label in (("UoDL", REF_UODL), ("KEL", REF_KEL), ("META", REF_META), ("AI_ACT", REF_AI)):
        p = round(pts[name], 1)
        status = "zgodne" if p == 0 else ("ryzyko" if p < 20 else "naruszenie")
        if name == "AI_ACT" and uses_ai_visuals and ai_disclosed:
            status = "zgodne (ujawnienie AI)"
        pillars[name] = {"status": status, "points": p, "legal_ref": label,
                         "violations": [v for v in violations if v["pillar"] == name]}

    roi = {
        "campaign_cost_pln": campaign_cost,
        "promo_gross_gain_pln": promo_gross_gain,
        "roi_pct": round((promo_gross_gain - campaign_cost) / campaign_cost * 100.0, 1) if campaign_cost else 0.0,
        "expected_risk_cost_pln": expected_total,
        "risk_adjusted_roi_pct": round((promo_gross_gain - campaign_cost - expected_total) / campaign_cost * 100.0, 1)
        if campaign_cost else 0.0,
    }
    result = {
        "compliance_score": score,
        "verdict": "ZGODNY" if score >= 90 else ("DO POPRAWY" if score >= 60 else "WSTRZYMAJ PUBLIKACJĘ"),
        "pillars": pillars,
        "violations": violations,
        "meta_ban_probability_pct": meta_prob,
        "risk": {"expected_cost_pln": expected_total, "max_exposure_pln": max_exposure, "breakdown": breakdown},
        "roi": roi,
        "ethics_conversion_penalty": ethics_penalty,
        "mechanics": _mechanics(text),
        "recommendations": recs,
        "safe_rewrite": safe,
        "legal_basis_date": LEGAL_BASIS_DATE,
        "assumptions": A,
        "disclaimer": "Narzędzie heurystyczne, nie porada prawna. Zweryfikuj z radcą prawnym przed publikacją.",
    }
    if ebitda_pln is not None:
        result = risk_adjust(result, ebitda_pln)
    return result


def risk_adjust(result: Dict[str, Any], ebitda_pln: float) -> Dict[str, Any]:
    """Dodaje Risk-Adjusted EBITDA (EBITDA pomniejszona o oczekiwany koszt ryzyka prawnego)."""
    cost = result["risk"]["expected_cost_pln"]
    result["risk_adjusted"] = {
        "ebitda_pln": round(ebitda_pln, 2),
        "expected_risk_cost_pln": cost,
        "risk_adjusted_ebitda_pln": round(ebitda_pln - cost, 2),
    }
    return result


def _rewrite(text: str) -> str:
    out = text
    used = set()

    def make_sub(repl):
        def _sub(_m):
            if repl in used:
                return ""
            used.add(repl)
            return repl
        return _sub

    for rule in RULES:
        for pattern, repl in rule["patterns"]:
            out = re.sub(pattern, make_sub(repl), out, flags=re.IGNORECASE | re.UNICODE)
    out = re.sub(r"\s{2,}", " ", out)
    out = re.sub(r"\s+([,.!?;:])", r"\1", out)
    out = re.sub(r"([,.!?;:])(?:\s*[,.!?;:])+", r"\1", out)
    out = re.sub(r"(^|[.!?]\s+)([a-ząćęłńóśźż])", lambda m: m.group(1) + m.group(2).upper(), out.strip())
    if out and out[-1] not in ".!?":
        out += "."
    return out + " Informacja ma charakter ogólny i nie zastępuje konsultacji lekarskiej."
