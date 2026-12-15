---
name: audit-promo-compliance
description: "Audyt prawny kampanii i promocji medycznej (Art. 14 UoDL, Art. 147a §2 KW, Art. 71 KEL 2025, Meta Ads Zdrowie, Art. 50 AI Act 2026) z Risk-Adjusted ROI i bezpiecznym przepisaniem treści. Użyj przed publikacją każdego komunikatu cenowego, promocji, posta lub reklamy kliniki."
---

# Audyt Compliance Gatekeeper

## Wywołanie

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode compliance \
  --promo-copy "Najlepsza klinika w mieście! Gwarantujemy 100% skuteczności i zabieg bez bólu. Promocja -30% tylko do piątku!" \
  --uses-ai-visuals --agency-campaign --campaign-cost 3000 --promo-gross-gain 15000 --monthly-ad-revenue 30000 --format md
```

Flagi: `--uses-ai-visuals` (grafiki AI), `--ai-disclosed` (oznaczono AI), `--agency-campaign` (kampania agencji → KEL art. 71 ust. 4).

Z wpływem na symulację 12-miesięczną i dashboardem HTML:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode full --price-change-pct 15 \
  --promo-copy "<treść>" --export-html "${CLAUDE_PLUGIN_ROOT}/reports/compliance.html" --format md
```

## Prezentacja

1. `compliance_score` (0–100) i werdykt (ZGODNY / DO POPRAWY / WSTRZYMAJ PUBLIKACJĘ).
2. Status czterech filarów: UoDL, KEL, Meta Ads, AI Act.
3. Lista naruszeń: fraza → dokładny przepis → waga → bezpieczny zamiennik.
4. `meta_ban_probability_pct`, oczekiwany koszt ryzyka i maksymalna ekspozycja w PLN.
5. **ROI naiwny vs Risk-Adjusted ROI** oraz Risk-Adjusted EBITDA (gdy liczono 12 miesięcy).
6. **Bezpieczne przepisanie** — wersja z silnika jest robocza; napisz finalną, merytoryczną wersję i **uruchom audyt ponownie**, pokazując wzrost wyniku.
7. Wpływ na konwersję: Eko-Purystów i Tradycjonalistów (`ethics_conversion_penalty`).
8. Zawsze dodaj zastrzeżenie: heurystyka, nie porada prawna — weryfikacja z radcą prawnym. Jeśli wygenerowano HTML, podaj jego pełną ścieżkę.
