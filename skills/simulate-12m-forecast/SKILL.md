---
name: simulate-12m-forecast
description: "12-miesięczna symulacja LTV, churnu i kaskady ocen Google Maps po zmianie ceny. Pokazuje, jak opinie 1★ obniżają ocenę (np. 4.8★ → 4.3★), podnoszą koszt pozyskania pacjenta (CAC) i uderzają w EBITDA. Użyj do oceny długofalowych skutków podwyżki lub zmiany komunikacji."
---

# Symulacja 12-miesięczna: LTV, churn, Google Maps

## Wywołania

Nieostrożna podwyżka +25% bez transparentnej komunikacji (scenariusz ryzyka):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode forecast --price-change-pct 25 \
  --months 12 --google-rating 4.8 --google-reviews 140 --base-cac 180 --format md
```

Ta sama podwyżka z transparentnym komunikatem (porównaj wyniki):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode forecast --price-change-pct 25 --transparent-comms --format md
```

Z audytem komunikatu i szokiem rynkowym:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode forecast --price-change-pct 20 \
  --promo-copy "Promocja -30% tylko do piątku!" --shocks new-chain-500m --format md
```

Pełny raport z dashboardem: dodaj `--export-html "${CLAUDE_PLUGIN_ROOT}/reports/forecast.html"` (wymusza tryb `full`).

## Jak przedstawić wynik

1. Szereg czasowy 12 miesięcy: EBITDA miesięczna i skumulowana, ocena Google, 1★ skumulowane, churn skumulowany, efektywny CAC.
2. Trajektoria oceny (np. `4.80★ → 4.29★`) i moment, w którym spada poniżej 4.5★ (próg kar dla Anxious Checker / Świeży pacjent z rynku / Rodzinny Altruista).
3. **LTV per klasa A–E** — wskaż klasy przewlekłe (B), longevity (D), psychosomatyczne (E) jako nośniki wartości.
4. Pacjenci Klasy A, którzy zapłacili z bólu i odeszli na stałe z 1★ (`class_a_pain_payers`).
5. Porównanie do baseline (bez zmiany ceny): `ebitda_delta_vs_baseline_12m`.
6. Zastrzeż: to model na syntetycznej kohorcie; pokaż założenia.
7. Jeśli generowano HTML — podaj pełną ścieżkę do pliku.
