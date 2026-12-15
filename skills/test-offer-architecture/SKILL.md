---
name: test-offer-architecture
description: "Testy architektury oferty na 250 pacjentach: 3 pakiety z efektem wabika (Decoy), all-inclusive vs unbundling, abonament medyczny (MRR/ARR/LTV) oraz A/B test komunikatów o podwyżce. Użyj przy projektowaniu cennika, pakietów, abonamentów i komunikacji zmian cen."
---

# Architektura ofert

Cztery tryby przez `--offer-mode`.

## 1. Trzy pakiety (Decoy / kotwiczenie)

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode offer --offer-mode tiers \
  --tiers-json '[{"name":"Podstawowy","price":250,"value":1.0},{"name":"Kompleksowy","price":480,"value":2.0},{"name":"VIP Profesorski","price":900,"value":2.6}]' --format md
```

Pokaż: migrację między pakietami, kanibalizację, wzrost ARPU i przychodu względem menu bez wabika.

## 2. All-inclusive vs unbundling

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode offer --offer-mode bundling --bundle-price 450 --split-prices 250,200 --format md
```

Pokaż reakcję Sceptyków i Wolnorynkowców na „ukryte dopłaty” oraz zwycięzcę wg przychodu.

## 3. Abonament (retainer)

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode offer --offer-mode subscription --subscription-fee 299 --extras-value-month 150 --format md
```

Pokaż adopcję (łącznie i per klasa), MRR, ARR i stabilizację LTV w klasach B, D, E.

## 4. A/B test komunikatu o podwyżce

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode offer --offer-mode ab-comms --price-change-pct 25 \
  --comms-a "Od 1 stycznia podnosimy ceny. Bez wyjątków." \
  --comms-b "Aktualizujemy cennik. Wyjaśniamy dlaczego: zainwestowaliśmy w nową aparaturę. Szczegóły cennika w rejestracji." --format md
```

Porównaj churn, liczbę 1★, ocenę Google po 12 miesiącach, EBITDA i wynik audytu Compliance obu wariantów. Wariant wygrywa po **Risk-Adjusted EBITDA**, nie po samym churnie.

## Prezentacja

Tabele porównawcze + jedno zdanie rekomendacji. Zaznacz, że efekty wabika, kotwicy i kompromisu są parametrami modelu (README → Założenia). Jeśli generujesz dashboard (`--export-html`), podaj pełną ścieżkę do pliku HTML.
