#!/usr/bin/env python3
"""
Deterministyczny generator 250 w 100% unikalnych syntetycznych pacjentów
dla pluginu Claude Code: med-market-sim v3.0.0 (data/patients_250.json).
"""

import hashlib
import json
import random
from pathlib import Path

SEED = 2026250
TOTAL_PATIENTS = 250

FIRST_NAMES_F = [
    "Anna", "Karolina", "Zofia", "Aleksandra", "Magdalena", "Ewa", "Natalia",
    "Weronika", "Beata", "Halina", "Marta", "Julia", "Iwona", "Dorota",
    "Krystyna", "Agnieszka", "Patrycja", "Oliwia", "Monika", "Teresa",
    "Paulina", "Wiktoria", "Renata", "Joanna", "Klaudia", "Barbara",
    "Katarzyna", "Małgorzata", "Sylwia", "Izabela", "Kamila", "Alicja",
    "Hanna", "Gabriela", "Dominika", "Edyta", "Bożena", "Urszula", "Lidia",
    "Danuta", "Marzena", "Kinga", "Justyna", "Emilia", "Milena", "Zuzanna",
    "Maja", "Lena", "Nadia", "Laura"
]

FIRST_NAMES_M = [
    "Marek", "Piotr", "Tomasz", "Jakub", "Krzysztof", "Michał", "Paweł",
    "Janusz", "Łukasz", "Dawid", "Szymon", "Grzegorz", "Robert", "Mateusz",
    "Filip", "Kacper", "Wojciech", "Stanisław", "Rafał", "Bartosz",
    "Sebastian", "Andrzej", "Damian", "Igor", "Henryk", "Adam", "Marcin",
    "Maciej", "Kamil", "Artur", "Dariusz", "Jacek", "Mariusz", "Przemysław",
    "Radosław", "Sławomir", "Tadeusz", "Waldemar", "Zbigniew", "Jerzy",
    "Roman", "Mirosław", "Konrad", "Dominik", "Oskar", "Wiktor", "Antoni",
    "Franciszek", "Jan", "Mikołaj"
]

LAST_NAMES_BASE = [
    ("Kowalczyk", "Kowalczyk"), ("Zieliński", "Zielińska"), ("Wiśniewski", "Wiśniewska"),
    ("Nowakowski", "Nowakowska"), ("Kamiński", "Kamińska"), ("Lewandowski", "Lewandowska"),
    ("Wójcik", "Wójcik"), ("Dąbrowski", "Dąbrowska"), ("Mazur", "Mazur"),
    ("Krawczyk", "Krawczyk"), ("Piotrowski", "Piotrowska"), ("Grabowski", "Grabowska"),
    ("Zając", "Zając"), ("Pawłowski", "Pawłowska"), ("Michalski", "Michalska"),
    ("Król", "Król"), ("Wieczorek", "Wieczorek"), ("Jabłoński", "Jabłońska"),
    ("Wróbel", "Wróbel"), ("Stępień", "Stępień"), ("Dudek", "Dudek"),
    ("Adamczyk", "Adamczyk"), ("Górski", "Górska"), ("Sikora", "Sikora"),
    ("Walczak", "Walczak"), ("Baran", "Baran"), ("Rutkowski", "Rutkowska"),
    ("Michalak", "Michalak"), ("Szewczyk", "Szewczyk"), ("Ostrowski", "Ostrowska"),
    ("Tomaszewski", "Tomaszewska"), ("Pietrzak", "Pietrzak"), ("Marciniak", "Marciniak"),
    ("Wróblewski", "Wróblewska"), ("Zalewski", "Zalewska"), ("Jakubowski", "Jakubowska"),
    ("Jasiński", "Jasińska"), ("Zawadzki", "Zawadzka"), ("Sadowski", "Sadowska"),
    ("Bąk", "Bąk"), ("Chmielewski", "Chmielewska"), ("Włodarczyk", "Włodarczyk"),
    ("Borkowski", "Borkowska"), ("Czarnecki", "Czarnecka"), ("Sawicki", "Sawicka"),
    ("Sokołowski", "Sokołowska"), ("Urbański", "Urbańska"), ("Kubiak", "Kubiak"),
    ("Maciejewski", "Maciejewska"), ("Szczepański", "Szczepańska"), ("Kucharski", "Kucharska"),
    ("Wilk", "Wilk"), ("Kalinowski", "Kalinowska"), ("Lis", "Lis"),
    ("Mazurek", "Mazurek"), ("Wysocki", "Wysocka"), ("Adamski", "Adamska"),
    ("Kaźmierczak", "Kaźmierczak"), ("Wasilewski", "Wasilewska"), ("Sobczak", "Sobczak"),
    ("Czerwiński", "Czerwińska"), ("Andrzejewski", "Andrzejewska"), ("Cieślak", "Cieślak"),
    ("Głowacki", "Głowacka"), ("Zakrzewski", "Zakrzewska"), ("Kołodziej", "Kołodziej"),
    ("Sikorski", "Sikorska"), ("Krajewski", "Krajewska"), ("Gajewski", "Gajewska"),
    ("Szymczak", "Szymczak"), ("Szulc", "Szulc"), ("Baranowski", "Baranowska"),
    ("Laskowski", "Laskowska"), ("Brzeziński", "Brzezińska"), ("Makowski", "Makowska"),
    ("Ziółkowski", "Ziółkowska"), ("Przybylski", "Przybylska"), ("Domański", "Domańska")
]

LOCATIONS = ["Metropolia", "Miasto średnie", "Małe miasteczko", "Wieś", "Przedmieścia premium"]

CONDITIONS_BY_CLASS = {
    "A": [
        ("Ostry ból korzeniowy", False, 92),
        ("Pęknięcie zęba trzonowego", False, 88),
        ("Zespół Ostrego Skurczu Oczodołowego", True, 95),
        ("Nagła Neuro-Migrena Świetlna", True, 90),
        ("Ostry skurcz lędźwiowy", False, 86),
        ("Nagłe zapalenie ucha środkowego", False, 85),
    ],
    "B": [
        ("Cukrzyca typu 2", False, 65),
        ("Hashimoto i choroby tarczycy", False, 60),
        ("Zwyrodnienie stawów kolanowych", False, 68),
        ("Przewlekły Zespół Przeciążenia Synaptycznego", True, 64),
        ("Idiopatyczna Nadwrażliwość Mikronaczyniowa", True, 62),
        ("Przewlekła bezsenność metaboliczna", False, 58),
    ],
    "C": [
        ("Ortodoncja nakładkowa", False, 30),
        ("Implantologia pełnołukowa", False, 42),
        ("Korekcja wzroku laserem", False, 35),
        ("Korekta Asymetrii Mikromimicznej", True, 25),
        ("Mezoterapia regeneracyjna", False, 20),
        ("Rekonstrukcja Szkliwa Bio-Laminatem", True, 38),
    ],
    "D": [
        ("Pakiet Longevity 360", False, 22),
        ("Terapia hormonalna TRT/HTZ", False, 34),
        ("Diagnostyka genetyczna rozszerzona", False, 28),
        ("Optymalizacja Rytmu Mito-Kortykalnego", True, 26),
        ("Protokół Regeneracji Telomerowej", True, 18),
        ("Panel mikrobiomu i metabolomiki", False, 24),
    ],
    "E": [
        ("Wypalenie zawodowe", False, 55),
        ("ADHD dorosłych", False, 50),
        ("Zaburzenia lękowe uogólnione", False, 62),
        ("Cyfrowa Atrofia Skupienia", True, 48),
        ("Zespół Wyczerpania Dopaminowego", True, 52),
        ("Przeciążenie Sensoryczne Wysokiej Częstotliwości", True, 56),
    ],
}

WEALTH_TIERS = [
    ("Przetrwanie", 0.14, 180, 320, 88),
    ("Oszczędny", 0.18, 260, 480, 76),
    ("Średnia niższa", 0.22, 380, 750, 64),
    ("Średnia wyższa", 0.22, 620, 1450, 42),
    ("Zamożny", 0.16, 1200, 2900, 24),
    ("UHNW", 0.08, 2600, 4800, 10),
]

MORAL_PROFILES = [
    "Egalitarysta",
    "Wolnorynkowiec",
    "Rodzinny Altruista",
    "Eko-Purysta",
    "Cyniczny Pragmatyk",
    "Tradycjonalista",
]

WORLDVIEWS = [
    "Twardy EBM",
    "Holistyczny",
    "Techno-Entuzjasta",
    "Sceptyk",
    "Statusowy",
]

HEALTH_VISIONS = [
    "Napraw i zapomnij",
    "Inwestor w długowieczność",
    "Anxious Checker",
    "Odkładacz do ostatniej chwili",
    "Analityk Excelowy",
    "Impulsywny / Emocjonalny",
]

MARKET_RELATIONS = [
    ("Lojalny pacjent kliniki", 0.22),
    ("Niezadowolony pacjent kliniki", 0.14),
    ("Pacjent konkurencji Premium", 0.16),
    ("Pacjent konkurencji Budżetowej", 0.18),
    ("Wyłącznie NFZ", 0.14),
    ("Świeży pacjent z rynku", 0.16),
]

ANNUAL_VISITS_BY_CLASS = {"A": 1.2, "B": 6.0, "C": 2.2, "D": 4.0, "E": 5.0}


def clamp(val: float, lo: int = 0, hi: int = 100) -> int:
    return max(lo, min(hi, int(round(val))))


def pick_coherent_demographics(rng: random.Random, wealth_tier: str):
    cohort_choice = rng.choice([
        ("Gen Z (18-25)", 18, 25),
        ("Młodzi dorośli (26-35)", 26, 35),
        ("30-45 lat", 36, 45),
        ("46-59 lat", 46, 59),
        ("Przedemerytalni (60-64)", 60, 64),
        ("Seniorzy (65-84)", 65, 84),
    ])
    cohort_label, a_min, a_max = cohort_choice
    age = rng.randint(a_min, a_max)

    if age <= 25:
        job = rng.choice(["Student", "Freelancer/Twórca", "Korporacja", "Pracownik fizyczny"])
        if wealth_tier in ("Zamożny", "UHNW"):
            job = rng.choice(["Freelancer/Twórca", "Przedsiębiorca"])
        family = rng.choice(["Singiel", "Para bez dzieci (DINK)"])
    elif age >= 65:
        job = "Emeryt" if wealth_tier != "UHNW" else rng.choice(["Emeryt", "Inwestor/Rentier"])
        family = rng.choice(["Senior samodzielny", "Senior z pomocą rodziny", "Rodzina wielopokoleniowa"])
    else:
        if wealth_tier == "UHNW":
            job = rng.choice(["Przedsiębiorca", "Inwestor/Rentier", "Zarząd korporacji"])
        elif wealth_tier == "Zamożny":
            job = rng.choice(["Przedsiębiorca", "Korporacja", "Inwestor/Rentier", "Freelancer/Twórca"])
        elif wealth_tier in ("Przetrwanie", "Oszczędny"):
            job = rng.choice(["Pracownik fizyczny", "Budżetówka", "Freelancer/Twórca"])
        else:
            job = rng.choice(["Korporacja", "Budżetówka", "Przedsiębiorca", "Freelancer/Twórca", "Pracownik fizyczny"])
        family = rng.choice(["Singiel", "Para bez dzieci (DINK)", "Rodzina z dziećmi", "Samotny rodzic"])

    if wealth_tier == "UHNW":
        location = rng.choice(["Metropolia", "Przedmieścia premium"])
    elif wealth_tier == "Zamożny":
        location = rng.choice(["Metropolia", "Przedmieścia premium", "Miasto średnie"])
    else:
        location = rng.choice(LOCATIONS)

    if wealth_tier in ("UHNW", "Zamożny"):
        payment = "Gotówka bez patrzenia" if wealth_tier == "UHNW" else rng.choice(["Gotówka bez patrzenia", "Pakiet firmowy + dopłata"])
    elif job == "Korporacja":
        payment = rng.choice(["Pakiet firmowy + dopłata", "Poduszka finansowa", "MediRaty (BNPL)"])
    elif wealth_tier == "Przetrwanie":
        payment = rng.choice(["Zapożyczenie u rodziny", "MediRaty (BNPL)"])
    else:
        payment = rng.choice(["Poduszka finansowa", "MediRaty (BNPL)", "Pakiet firmowy + dopłata"])

    return age, cohort_label, location, family, job, payment


def build_monologue(moral: str, worldview: str, wealth: str, cond: str, cond_cls: str) -> str:
    openers = {
        "Egalitarysta": "Zdrowie nie powinno zależeć od grubości portfela — jak podnoszą ceny bez powodu, to zwykłe żerowanie.",
        "Wolnorynkowiec": "Rozumiem, że dobra medycyna kosztuje, ale chcę widzieć jasny cennik i konkretny efekt, bez ukrytych dopłat.",
        "Rodzinny Altruista": "Na sobie mogę przyoszczędzić, ale jeśli chodzi o zdrowie moje lub bliskich, jakoś te pieniądze znajdę.",
        "Eko-Purysta": "Wolę zapłacić więcej miejscu, które działa etycznie i nie wciska agresywnych reklam z gwiazdkami.",
        "Cyniczny Pragmatyk": "Nie mam żadnego sentymentu do klinik — liczy się wynik i cena za usługę, kropka.",
        "Tradycjonalista": "Szukam prawdziwego autorytetu i profesora z doświadczeniem, a nie nowomodnych obietnic.",
    }
    tails = {
        "Twardy EBM": f"Przy problemie takim jak {cond} interesują mnie wyłącznie dowody kliniczne i certyfikowany sprzęt.",
        "Holistyczny": f"Z {cond} nikt mnie nie zbędzie w 10 minut — płacę za uważną rozmowę i szukanie przyczyny.",
        "Techno-Entuzjasta": f"Jeśli przy {cond} konkurencja daje lepszą apkę, diagnostykę AI i zapis online, idę do nich.",
        "Sceptyk": f"Mam wrażenie, że każda klinika chce mnie przy {cond} naciągnąć na dodatkowe badania.",
        "Statusowy": f"Przy moim poziomie ({wealth}) niska cena za {cond} od razu wzbudza podejrzenie o słabą jakość.",
    }
    urgency_note = " Ból nie pozwala mi jednak czekać w nieskończoność." if cond_cls == "A" else ""
    return f"{openers[moral]} {tails[worldview]}{urgency_note}"


def generate_patients():
    rng = random.Random(SEED)

    name_pool = []
    for fn in FIRST_NAMES_F:
        for _, ln_f in LAST_NAMES_BASE:
            name_pool.append(f"{fn} {ln_f}")
    for fn in FIRST_NAMES_M:
        for ln_m, _ in LAST_NAMES_BASE:
            name_pool.append(f"{fn} {ln_m}")
    rng.shuffle(name_pool)

    class_schedule = ["A"] * 50 + ["B"] * 50 + ["C"] * 50 + ["D"] * 50 + ["E"] * 50
    rng.shuffle(class_schedule)

    wealth_schedule = []
    for name, weight, *_ in WEALTH_TIERS:
        wealth_schedule.extend([name] * round(TOTAL_PATIENTS * weight))
    while len(wealth_schedule) < TOTAL_PATIENTS:
        wealth_schedule.append("Średnia wyższa")
    wealth_schedule = wealth_schedule[:TOTAL_PATIENTS]
    rng.shuffle(wealth_schedule)

    rel_schedule = []
    for name, weight in MARKET_RELATIONS:
        rel_schedule.extend([name] * round(TOTAL_PATIENTS * weight))
    while len(rel_schedule) < TOTAL_PATIENTS:
        rel_schedule.append("Świeży pacjent z rynku")
    rel_schedule = rel_schedule[:TOTAL_PATIENTS]
    rng.shuffle(rel_schedule)

    wealth_lookup = {w[0]: w for w in WEALTH_TIERS}
    seen_dna = set()
    patients = []

    for idx in range(TOTAL_PATIENTS):
        cond_cls = class_schedule[idx]
        wealth_name = wealth_schedule[idx]
        market_rel = rel_schedule[idx]
        _, _, wtp_lo, wtp_hi, base_ps = wealth_lookup[wealth_name]

        while True:
            age, cohort, location, family, job, payment = pick_coherent_demographics(rng, wealth_name)
            cond_name, is_fictional, base_urgency = rng.choice(CONDITIONS_BY_CLASS[cond_cls])
            moral = MORAL_PROFILES[(idx + rng.randint(0, 5)) % len(MORAL_PROFILES)]
            worldview = rng.choice(WORLDVIEWS)
            if wealth_name in ("Przetrwanie", "Oszczędny") and worldview == "Statusowy":
                worldview = rng.choice(["Sceptyk", "Holistyczny", "Twardy EBM"])
            vision = rng.choice(HEALTH_VISIONS)

            dna_raw = f"{cohort}|{location}|{family}|{job}|{wealth_name}|{cond_name}|{moral}|{worldview}|{vision}|{market_rel}"
            dna_hash = hashlib.sha256(dna_raw.encode("utf-8")).hexdigest()[:16]
            if dna_hash not in seen_dna:
                seen_dna.add(dna_hash)
                break

        urgency = clamp(base_urgency + rng.randint(-6, 6), 5, 100)
        ps = float(base_ps + rng.randint(-7, 7))
        veb = float(rng.randint(4, 22))
        sf = float(rng.randint(25, 55))
        mor = float(rng.randint(15, 40))
        wtp = float(rng.randint(wtp_lo, wtp_hi))
        wom = float(rng.randint(40, 72))

        if cond_cls == "A":
            ps *= 0.60
            wtp *= 1.15
            if wealth_name in ("Przetrwanie", "Oszczędny") and moral == "Egalitarysta":
                mor += 48

        if worldview == "Statusowy" or wealth_name == "UHNW":
            veb += 58 if wealth_name in ("Zamożny", "UHNW") else 30
            ps -= 14
        if moral in ("Egalitarysta", "Cyniczny Pragmatyk"):
            veb = max(2, veb - 18)

        if moral == "Rodzinny Altruista" and wealth_name in ("Przetrwanie", "Oszczędny", "Średnia niższa"):
            wtp *= 1.35
            payment = "MediRaty (BNPL)" if rng.random() < 0.7 else "Zapożyczenie u rodziny"
            wom += 14

        if moral == "Egalitarysta":
            mor += 42
            wom += 16
        elif moral == "Eko-Purysta":
            mor += 24
            wom += 15
        elif moral == "Tradycjonalista":
            sf += 26
        elif moral == "Cyniczny Pragmatyk":
            sf -= 24
            ps += 10

        if worldview == "Sceptyk":
            mor += 22
        if vision == "Analityk Excelowy":
            ps += 12
        elif vision == "Inwestor w długowieczność":
            sf += 18
            wtp *= 1.15
        elif vision == "Anxious Checker":
            wom += 15

        if market_rel == "Lojalny pacjent kliniki":
            sf += 32
        elif market_rel == "Niezadowolony pacjent kliniki":
            sf -= 28
            mor += 16
        elif market_rel == "Pacjent konkurencji Premium":
            veb += 15
        elif market_rel == "Wyłącznie NFZ":
            ps += 12

        ps_i = clamp(ps, 4, 98)
        veb_i = clamp(veb, 1, 98)
        sf_i = clamp(sf, 8, 96)
        mor_i = clamp(mor, 5, 98)
        wom_i = clamp(wom, 15, 98)
        cpt_i = clamp(5 + (sf_i * 0.32) + ((100 - ps_i) * 0.22), 5, 60)
        wtp_i = int(round(wtp / 10.0) * 10)
        annual_visits = round(ANNUAL_VISITS_BY_CLASS[cond_cls] * rng.uniform(0.85, 1.2), 1)

        patients.append({
            "id": f"P{idx + 1:03d}",
            "name": name_pool[idx],
            "age": age,
            "cohort": cohort,
            "location": location,
            "family_status": family,
            "occupation": job,
            "wealth_tier": wealth_name,
            "payment_method": payment,
            "condition": cond_name,
            "condition_class": cond_cls,
            "is_fictional_condition": is_fictional,
            "urgency_score": urgency,
            "expected_annual_visits": annual_visits,
            "moral_values": moral,
            "medical_worldview": worldview,
            "health_vision": vision,
            "market_relation": market_rel,
            "metrics": {
                "price_sensitivity": ps_i,
                "veblen_effect": veb_i,
                "switching_friction": sf_i,
                "competitor_pull_threshold_pct": cpt_i,
                "moral_outrage_risk": mor_i,
                "max_wtp_pln": wtp_i,
                "wom_multiplier": wom_i,
            },
            "internal_monologue": build_monologue(moral, worldview, wealth_name, cond_name, cond_cls),
            "dna_hash": dna_hash,
        })

    assert len(patients) == TOTAL_PATIENTS
    assert len({p["dna_hash"] for p in patients}) == TOTAL_PATIENTS, "Wykryto duplikat DNA!"
    assert len({p["name"] for p in patients}) == TOTAL_PATIENTS, "Wykryto duplikat imienia!"

    out_path = Path(__file__).resolve().parent.parent / "data" / "patients_250.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(patients, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: Wygenerowano {len(patients)} w 100% unikalnych pacjentów -> {out_path}")


if __name__ == "__main__":
    generate_patients()
