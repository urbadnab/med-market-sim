---
name: competitor-war-game
description: "3-turowa wojna cenowa z 2-3 konkurentami (premium, budżetowy, agresywna sieć) i kontrofensywa marżowa - test odpowiedzi hold / match / cut / premium-up / value-add pod kątem EBITDA i zysku na godzinę fotela. Użyj, gdy konkurent obniżył ceny lub wchodzi nowa sieć."
---

# Wojna cenowa (3 tury)

## Wywołania

Trzech konkurentów (premium + budżetowy + sieć):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode wargame --competitor-count 3 --rounds 3 --format md
```

Dwóch konkurentów, własne ceny i koszty:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode wargame --competitor-count 2 \
  --competitors-json '[{"name":"Klinika Premium Medica","tier":"premium","price":560,"wait_days":6},{"name":"Budżet-Med Sieć","tier":"budget","price":290,"wait_days":9}]' \
  --variable-cost 60 --format md
```

W połączeniu z szokami (np. `--shocks inflation-squeeze`) i kalibracją (`--calibration`).

## Prezentacja

1. Dla każdej tury: ruchy konkurentów → tabela odpowiedzi (cena, EBITDA, udział, obłożenie) → wybór o najwyższej EBITDA.
2. Sekwencja strategii i **wartość kontrofensywy** (skumulowana EBITDA vs bierne trzymanie ceny).
3. Wyjaśnij „kontrofensywę marżową”: nie dołączamy do wyścigu w dół — chronimy zysk na godzinę fotela, dodajemy wartość i komunikujemy transparentnie.
4. Powiedz wprost, że efekt „wartości dodanej” (+0.12 jakości, koszt +15 zł/wizytę i 2000 zł stałych) to założenie modelu (`assumptions` w JSON) do zweryfikowania w praktyce.
5. Jeśli generowano HTML — podaj pełną ścieżkę.
