---
name: run-price-simulation
description: "Symulacja cenowa kliniki z modułem CFO/Capacity (EBITDA, zysk na godzinę fotela, kolejki, przepełnienie grafiku), szokami rynkowymi i eksportem Executive Dashboard HTML. Użyj, gdy właściciel pyta „co się stanie, jeśli podniosę/obniżę cenę”, „jaka cena jest optymalna” lub „czy stać mnie na więcej pacjentów”."
---

# Symulacja cenowa + CFO / Capacity

Wszystkie liczby pochodzą ze skryptu — nigdy z pamięci.

## Wywołania

Podstawowa symulacja zmiany ceny o +15% (z komunikacją transparentną):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode price --price-change-pct 15 --transparent-comms --format md
```

Pełny price sweep (-40% … +60% co 5%) z dwoma optimami (Revenue Sweet Spot vs EBITDA / Chair-Hour Sweet Spot):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode price --sweep --format md
```

Parametry kosztowe i szoki:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode price --price-change-pct 20 \
  --fixed-costs 28000 --variable-cost 45 --doctor-commission-pct 45 --visit-duration-min 30 --capacity-hours 120 \
  --shocks nfz-collapse,new-chain-500m,inflation-squeeze --bnpl-zero --sweep --format md
```

Pełny raport + **Executive Dashboard HTML** (zawsze podaj ścieżkę do pliku!):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode full --price-change-pct 15 \
  --export-html "${CLAUDE_PLUGIN_ROOT}/reports/dashboard.html" --format md
```

Szoki: `nfz-collapse`, `new-chain-500m`, `inflation-squeeze`, `seasonality-flu`, `seasonality-aesthetics`.

## Jak przedstawić wynik

1. Wniosek decyzyjny w jednym zdaniu (np. „+10% zwiększa EBITDA o X zł mimo −Y wizyt”).
2. Tabela przed/po: przychód, prowizje, koszty zmienne, marża brutto, **EBITDA**, **zysk na godzinę fotela**, obłożenie, overflow, czas oczekiwania.
3. **Przychód ≠ zysk**: wskaż oba sweet spoty i koszt pogoni za obrotem.
4. Ostrzeżenia: obłożenie >85% (kolejka odstrasza Klasę A i Premium), podwyżka >15% bez `--transparent-comms` (bunt moralny, 1★), cena >20% poniżej konkurentów Premium (efekt Veblena).
5. Wypisz przyjęte wartości domyślne.
6. Na końcu podaj pełną ścieżkę do HTML (jeśli generowano) w formie klikalnej.
