"""Moduł pomocniczy — INSPEKCJA KOHORTY: segmentacja 250 pacjentów, wywiady fokusowe 1-na-1, mapa ciepła i
wybór 10 reprezentatywnych głosów pacjentów do dashboardu."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .behavioral_core import CHURNED, NFZ, OUR, explain, price_increase_pct

MORAL_PROFILES = ["Egalitarysta", "Wolnorynkowiec", "Rodzinny Altruista", "Eko-Purysta", "Cyniczny Pragmatyk", "Tradycjonalista"]
WEALTH_ORDER = ["Przetrwanie", "Oszczędny", "Średnia niższa", "Średnia wyższa", "Zamożny", "UHNW"]

FILTER_ALIASES = {
    "class": "condition_class", "klasa": "condition_class", "wealth": "wealth_tier", "zamoznosc": "wealth_tier",
    "moral": "moral_values", "relation": "market_relation", "relacja": "market_relation",
    "worldview": "medical_worldview", "vision": "health_vision", "location": "location", "lokalizacja": "location",
    "cohort": "cohort", "occupation": "occupation", "decision": "_decision", "decyzja": "_decision",
}


def parse_filters(text: str) -> Dict[str, str]:
    out = {}
    for part in (text or "").replace(";", ",").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            key = FILTER_ALIASES.get(k.strip().lower())
            if key is None:
                raise ValueError("Nieznany filtr: %s (dostępne: %s)" % (k.strip(), ", ".join(sorted(FILTER_ALIASES))))
            out[key] = v.strip()
    return out


def select_patients(patients: List[Dict[str, Any]], decisions: Optional[Dict[str, Dict[str, Any]]] = None,
                    ids: Optional[List[str]] = None, filters: Optional[Dict[str, str]] = None,
                    limit: int = 5) -> List[Dict[str, Any]]:
    decisions = decisions or {}
    if ids:
        wanted = {i.strip().upper() for i in ids}
        return [p for p in patients if p["id"] in wanted][:max(limit, len(wanted))]
    res = []
    for p in patients:
        ok = True
        for k, v in (filters or {}).items():
            if k == "_decision":
                if decisions.get(p["id"], {}).get("decision") != v:
                    ok = False
            elif str(p.get(k, "")).lower() != v.lower():
                ok = False
        if ok:
            res.append(p)
    return res[:limit]


def segment_overview(patients: List[Dict[str, Any]], decisions: List[Dict[str, Any]]) -> Dict[str, Any]:
    dmap = {d["id"]: d for d in decisions}
    out: Dict[str, Any] = {}
    for dim in ("condition_class", "wealth_tier", "moral_values", "market_relation", "medical_worldview", "health_vision", "location"):
        seg: Dict[str, Dict[str, float]] = {}
        for p in patients:
            d = dmap[p["id"]]
            s = seg.setdefault(p[dim], {"n": 0.0, "our_clinic": 0.0, "competitor": 0.0, "nfz": 0.0, "outraged": 0.0})
            w = d["weight"]
            s["n"] += w
            if d["decision"] == OUR:
                s["our_clinic"] += w
            elif d["decision"] == NFZ:
                s["nfz"] += w
            elif d["decision"] != CHURNED:
                s["competitor"] += w
            if d["outrage_review_1star"]:
                s["outraged"] += w
        out[dim] = {k: {"n": round(v["n"], 1), "our_clinic_pct": round(v["our_clinic"] / v["n"] * 100, 1) if v["n"] else 0.0,
                        "competitor_pct": round(v["competitor"] / v["n"] * 100, 1) if v["n"] else 0.0,
                        "nfz_pct": round(v["nfz"] / v["n"] * 100, 1) if v["n"] else 0.0,
                        "outraged": round(v["outraged"], 1)} for k, v in sorted(seg.items())}
    return out


def heatmap(patients: List[Dict[str, Any]], decisions: List[Dict[str, Any]]) -> Dict[str, Any]:
    dmap = {d["id"]: d for d in decisions}
    cells = {m: {w: {"n": 0.0, "ours": 0.0, "outraged": 0, "patients": 0} for w in WEALTH_ORDER} for m in MORAL_PROFILES}
    for p in patients:
        d = dmap[p["id"]]
        c = cells[p["moral_values"]][p["wealth_tier"]]
        c["n"] += d["weight"]
        c["patients"] += 1
        if d["decision"] == OUR:
            c["ours"] += d["weight"]
        if d["outrage_review_1star"]:
            c["outraged"] += 1
    return {"rows": MORAL_PROFILES, "cols": WEALTH_ORDER,
            "cells": [[{"patients": cells[m][w]["patients"],
                        "conversion_pct": round(cells[m][w]["ours"] / cells[m][w]["n"] * 100, 1) if cells[m][w]["n"] else 0.0,
                        "outraged": cells[m][w]["outraged"]} for w in WEALTH_ORDER] for m in MORAL_PROFILES]}


def _fem(p: Dict[str, Any]) -> bool:
    first = p["name"].split()[0]
    return first.endswith("a") and first not in ("Kuba", "Barnaba")


def interview_packet(p: Dict[str, Any], d: Dict[str, Any], scenario: Dict[str, Any]) -> Dict[str, Any]:
    """Pakiet do wywiadu fokusowego 1-na-1: realne czynniki decyzji + odpowiedzi w stylu pacjenta."""
    m = p["metrics"]
    f = _fem(p)
    inc = price_increase_pct(scenario)
    dec = d["decision"]
    label = {OUR: "zostaję w Twojej klinice", NFZ: "rezygnuję z prywatnej opieki i zostaję przy NFZ",
             CHURNED: "już nie wracam"}.get(dec, "wybieram konkurenta: %s" % dec)
    answers = {}
    answers["Co zdecydowało o Twoim wyborze?"] = "%s. Najmocniej ważyło: %s. %s" % (label[0].upper() + label[1:], explain(d) or "brak dominującego czynnika", p["internal_monologue"])
    if d["outrage_review_1star"]:
        answers["Jak przyjmujesz podwyżkę?"] = ("To dla mnie przekroczenie granicy (podwyżka %+.0f%%, ryzyko buntu %d/100). %s Zostawiam 1★ i nie wracam — "
                                                "powiem o tym znajomym (zasięg opinii %d/100)." % (inc, m["moral_outrage_risk"], ("Zapłaciłam raz, bo boli i nie mam wyboru." if f else "Zapłaciłem raz, bo boli i nie mam wyboru.") if d["paid_once"] else "", m["wom_multiplier"]))
    elif inc > 15:
        answers["Jak przyjmujesz podwyżkę?"] = "Nie jestem zachwycon%s (%+.0f%%), ale %s." % ("a" if f else "y", inc, "komunikat był rzetelny i zostaję" if scenario.get("transparent_comms") else "koszt zmiany dostawcy mnie trzyma")
    else:
        answers["Jak przyjmujesz zmianę ceny?"] = "Zmiana %+.0f%% jest dla mnie w granicach rozsądku." % inc
    answers["Co musiałoby się stać, żebyś odszed%s?" % ("ła" if f else "ł")] = (
        "Gdyby konkurent był tańszy o ok. %d%% albo termin u Was przekroczył kilka dni (pilność %d/100). Koszt zmiany oceniam na %d/100."
        % (m["competitor_pull_threshold_pct"], p["urgency_score"], m["switching_friction"]))
    vision = p["health_vision"]
    sub = {"Anxious Checker": "Abonament brzmi uspokajająco — chętnie, jeśli obejmuje regularne kontrole.",
           "Inwestor w długowieczność": "Abonament to dla mnie inwestycja — jeśli zawiera panele diagnostyczne, biorę.",
           "Analityk Excelowy": "Policzę: opłaca się powyżej ok. 8 wizyt w roku. Pokaż mi arkusz.",
           "Napraw i zapomnij": "Nie chcę stałych opłat za coś, z czego korzystam raz na jakiś czas.",
           "Odkładacz do ostatniej chwili": "Abonament byłby dla mnie martwą opłatą — i tak przychodzę w ostatniej chwili.",
           "Impulsywny / Emocjonalny": "Zależy, jak to ładnie zakomunikujecie — emocje robią swoje."}[vision]
    answers["Co sądzisz o abonamencie medycznym?"] = sub
    ad = {"Eko-Purysta": "Agresywne „promocje -30%” z gwiazdkami to dla mnie sygnał, że nie jesteście etyczni.",
          "Tradycjonalista": "Reklamy medyczne z obietnicami gwarancji podważają zaufanie do lekarza.",
          "Egalitarysta": "Promocje tylko do piątku wyglądają jak granie na strachu chorych.",
          "Wolnorynkowiec": "Promocja jest OK, jeśli cena i warunki są jasne.",
          "Cyniczny Pragmatyk": "Reklama mnie nie rusza — liczy się wynik i cena.",
          "Rodzinny Altruista": "Jeśli promocja pomoże mi opłacić leczenie rodziny, skorzystam, ale nie lubię presji."}[p["moral_values"]]
    answers["Jak reagujesz na reklamy typu „promocja -30% tylko do piątku”?"] = ad
    return {
        "id": p["id"], "name": p["name"], "profile": "%s, %d l., %s, %s" % (p["condition_class"], p["age"], p["wealth_tier"], p["occupation"]),
        "persona": {"moral_values": p["moral_values"], "medical_worldview": p["medical_worldview"], "health_vision": vision,
                    "market_relation": p["market_relation"], "condition": p["condition"]},
        "metrics": m, "decision": dec, "utilities": d.get("utilities", {}), "drivers": d.get("drivers", []),
        "flags": {"outrage_review_1star": d["outrage_review_1star"], "paid_once": d["paid_once"], "permanent_churn": d["permanent_churn"]},
        "answers": answers, "monologue": p["internal_monologue"],
    }


def pick_voices(patients: List[Dict[str, Any]], decisions: List[Dict[str, Any]], n: int = 10) -> List[Dict[str, Any]]:
    """10 reprezentatywnych głosów: 3 zbuntowanych, 3 przejętych od konkurencji, 2 lojalnych mimo podwyżki,
    2 skrajne przypadki (Veblen / ból)."""
    dmap = {d["id"]: d for d in decisions}
    pmap = {p["id"]: p for p in patients}
    chosen: List[tuple] = []
    used = set()

    def take(cands, k, tag):
        for pid in cands:
            if len([c for c in chosen if c[1] == tag]) >= k:
                break
            if pid not in used:
                used.add(pid)
                chosen.append((pid, tag))

    by_wom = lambda ids: sorted(ids, key=lambda i: -pmap[i]["metrics"]["wom_multiplier"])
    outraged = by_wom([d["id"] for d in decisions if d["outrage_review_1star"]])
    captured = sorted([d["id"] for d in decisions if d["decision"] == OUR and d["incumbent"] not in (OUR, None, NFZ, CHURNED)],
                      key=lambda i: -dmap[i]["weight"])
    loyal = sorted([d["id"] for d in decisions if d["decision"] == OUR and d["incumbent"] == OUR and not d["outrage_review_1star"]],
                   key=lambda i: -pmap[i]["metrics"]["switching_friction"])
    veblen = sorted(pmap, key=lambda i: -pmap[i]["metrics"]["veblen_effect"])
    pain = sorted([i for i in pmap if pmap[i]["condition_class"] == "A"], key=lambda i: -pmap[i]["urgency_score"])
    take(outraged, 3, "zbuntowany")
    take(captured, 3, "przejęty od konkurencji")
    take(loyal, 2, "lojalny mimo podwyżki")
    take(veblen, 1, "skrajny Veblen")
    take(pain, 1, "skrajny ból")
    # uzupełnienie do n, jeśli którejś kategorii zabrakło
    rest = sorted(pmap, key=lambda i: -dmap[i]["weight"])
    for pid in rest:
        if len(chosen) >= n:
            break
        if pid not in used:
            used.add(pid)
            chosen.append((pid, "reprezentatywny"))
    voices = []
    for pid, tag in chosen[:n]:
        p, d = pmap[pid], dmap[pid]
        voices.append({
            "tag": tag, "id": pid, "name": p["name"], "age": p["age"], "wealth_tier": p["wealth_tier"],
            "condition_class": p["condition_class"], "condition": p["condition"], "moral_values": p["moral_values"],
            "metrics": p["metrics"], "urgency_score": p["urgency_score"], "decision": d["decision"],
            "incumbent": d["incumbent"], "outrage": d["outrage_review_1star"], "paid_once": d["paid_once"],
            "why": explain(d), "monologue": p["internal_monologue"],
        })
    return voices
