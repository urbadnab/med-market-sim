---
name: inspect-cohort
description: "Segmentacja bazy 250 syntetycznych pacjentów i wywiady fokusowe 1-na-1 z wybranymi personami (po ID lub segmencie). Pokazuje, kto odchodzi, kto zostaje i dlaczego (czynniki użyteczności), z odpowiedziami w stylu pacjenta. Użyj do zrozumienia motywacji segmentów i testowania komunikatów."
---

# Inspekcja kohorty i wywiady fokusowe

## Wywołania

Wywiad z konkretnymi pacjentami po podwyżce +25%:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode cohort --price-change-pct 25 --ids P001,P014,P050
```

Wywiady z segmentem (filtry: `class`, `wealth`, `moral`, `relation`, `worldview`, `vision`, `location`, `decision`):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode cohort --price-change-pct 25 \
  --filters "class=A,wealth=Średnia niższa,moral=Egalitarysta" --limit 4 --format md
```

Segmentacja bazy po podwyżce z transparentnym komunikatem (porównaj ze standardową):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/simulate_pricing.py" --mode cohort --price-change-pct 25 --transparent-comms --limit 3
```

## Prowadzenie wywiadu

1. Wybierz 3–5 osób; w JSON-ie masz `persona`, `metrics`, `drivers` (realne czynniki decyzji), `answers` i `monologue`.
2. Odpowiadaj **w stylu każdego pacjenta** (ton wynika z profilu moralnego i światopoglądu medycznego) i **wyłącznie w oparciu o dane z JSON-a** — nie dodawaj liczb spoza niego.
3. Po każdej wypowiedzi: krótka nota „co to znaczy dla właściciela”.
4. Podsumuj: kto odchodzi i dlaczego, co zatrzymałoby każdego (abonament, BNPL 0%, krótszy termin, transparentny komunikat, wycofanie agresywnej promocji).
5. Tabela segmentacji z `overview` (klasa A–E, zamożność, profil moralny): udział naszej kliniki / konkurenta / NFZ / zbuntowani.
6. Pełny raport z dashboardem: `--mode full --export-html …` — zawsze podaj pełną ścieżkę do HTML.

Pacjenci są syntetyczni — nie przedstawiaj ich wypowiedzi jako opinii realnych osób.
