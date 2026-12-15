---
name: calibrate-market
description: "Kalibracja lokalna BYOD (Bring Your Own Data) - ważenie 250 pacjentów pod profil kliniki (lokalizacja, specjalizacja, segment) albo pod zanonimizowany plik CSV z systemu rejestracji (Iterative Proportional Fitting). Użyj, gdy symulacja ma odzwierciedlać konkretną placówkę."
---

# Kalibracja rynku (BYOD)

Wagi pacjentów mieszczą się w zakresie 0.2–3.0 i sumują do `target_volume`, więc różnorodność kohorty nie ginie.

## Tryb profilowy

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode calibrate \
  --clinic-profile "location=Metropolia|Przedmieścia premium;specialty=stomatologia;segment=premium;target_volume=250" --format md
```

- `location`: `Metropolia`, `Przedmieścia premium`, `Miasto średnie`, `Małe miasteczko`, `Wieś` (można kilka po `|`)
- `specialty`: `stomatologia | estetyka | longevity | ogólna | psychiatria`
- `segment`: `premium | mid | budget`

## Tryb CSV

Kolumny: `age,location,visit_price_pln,condition_class` (zanonimizowany eksport — bez imion, PESEL i innych danych identyfikujących!).

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode calibrate \
  --csv-path "${CLAUDE_PLUGIN_ROOT}/data/sample_clinic_export.csv" --format md
```

Wynik zapisuje się w `data/calibration_profile.json` (zmień: `--calibration-out`).

## Użycie wag w kolejnych symulacjach

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode full --calibration "${CLAUDE_PLUGIN_ROOT}/data/calibration_profile.json" \
  --price-change-pct 15 --export-html "${CLAUDE_PLUGIN_ROOT}/reports/dashboard.html"
```

## Prezentacja

1. Sumę wag, zakres, **efektywną próbę** i różnorodność %.
2. Dla CSV: błąd dopasowania rozkładów brzegowych po IPF vs rozkład jednostajny (np. 27.7% → 9.3%). Jeśli błąd jest wysoki — powiedz, że ograniczenia wag 0.2–3.0 nie pozwoliły dopasować w pełni i zaproponuj większy/inny plik.
3. Pacjenci o najwyższych i najniższych wagach.
4. Przypomnij o ochronie danych: do narzędzia wgrywamy wyłącznie dane zanonimizowane.
