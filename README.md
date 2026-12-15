# med-market-sim v3.0.0

**Medical Market, CFO & Compliance Simulation Engine** — wtyczka Claude Code do symulacji decyzji cenowych, finansowych i zgodności prawnej prywatnej placówki medycznej.

Silnik (`engine/`) i skrypty (`scripts/`) to **czysty Python 3 (biblioteka standardowa), bez zależności `pip`**. Baza to **250 syntetycznych, unikalnych pacjentów** (6 kohort wiekowych, 6 progów zamożności, 6 profili moralnych, 5 klas schorzeń A–E po 50 osób, mapa ciepła 6×6 w 100% wypełniona).

> Wszystkie liczby to wynik **modelu opartego na jawnych założeniach**, nie prognoza rynku. Warstwa prawna jest heurystyczna i **nie stanowi porady prawnej** (patrz „Założenia i ograniczenia”).

## Co robi

| # | Moduł | Plik | Co daje |
|---|---|---|---|
| rdzeń | Silnik behawioralny | `engine/behavioral_core.py` | Efekt Veblena, moralne oburzenie na podwyżkę, reguła bólu (pilność vs kolejka), koszt zmiany, BNPL, ruch do konkurencji / NFZ |
| 1 | CFO i pojemność | `engine/cfo_capacity.py` | P&L, zysk na godzinę fotela, kolejka rosnąca powyżej 85% obłożenia, sweep cen −40…+60% z dwoma „sweet spotami” (przychód vs EBITDA) |
| 2 | Szereg 12-miesięczny | `engine/timeseries_reputation.py` | Kaskada ocen Google, CAC rosnący do +60% przy 4,0★, LTV klas A–E |
| 3 | Compliance Gatekeeper | `engine/compliance_gatekeeper.py` | Audyt tekstu: art. 14 UoDL / art. 147a § 2 KW, art. 71 KEL (2025), Meta Ads, art. 50 AI Act; Risk-Adjusted ROI i bezpieczna przeróbka |
| 4 | Architektura oferty | `engine/offer_architecture.py` | Pakiety z wabikiem (decoy), bundling vs unbundling, abonament, test A/B komunikatów o podwyżce |
| 5 | Kalibracja BYOD | `engine/calibration.py` | Wagi 0,2–3,0 z profilu kliniki lub z eksportu CSV (ograniczone IPF), zapis `data/calibration_profile.json` |
| 6 | Szoki | `engine/shocks.py` | `nfz-collapse`, `new-chain-500m`, `inflation-squeeze`, `seasonality-flu`, `seasonality-aesthetics` |
| 7 | Dashboard HTML | `scripts/export_dashboard.py` | Samodzielny plik HTML/SVG w stylu „Editorial Clinical Minimalism” |
| + | War game konkurencji | `engine/wargame.py` | Reakcje sieci / budżetu / premium i najlepsza odpowiedź kliniki |
| + | Inspekcja kohorty | `engine/cohort.py` | Przekroje segmentów, mapa ciepła, „głosy pacjentów”, pakiet do wywiadu |

Wtyczka zawiera 2 agentów (`market-simulator`, `compliance-gatekeeper`) i 7 skilli: `run-price-simulation`, `simulate-12m-forecast`, `test-offer-architecture`, `calibrate-market`, `audit-promo-compliance`, `competitor-war-game`, `inspect-cohort`.

## Instalacja

Repozytorium jest **prywatne** — potrzebny jest dostęp przez `gh auth login` (lub klucz SSH). W Claude Code:

```
/plugin marketplace add <twoj-login>/med-market-sim
/plugin install med-market-sim@med-market-sim
```

Z lokalnego katalogu: `/plugin marketplace add ./med-market-sim`.

## Szybki start (CLI)

```bash
python3 scripts/generate_250_patients.py     # data/patients_250.json
python3 scripts/validate_uniqueness.py       # 250 unikalnych DNA, schemat, rozkłady
python3 -m unittest discover -s tests -v     # testy
```

Przykłady symulatora (wyjście: JSON; `--format md` daje raport Markdown/ASCII):

```bash
# podwyżka o 20% + sweep cen (tryb price)
python3 scripts/simulate_pricing.py --mode price --price-change-pct 20 --variable-cost 70

# 12 miesięcy: podwyżka +25% bez przejrzystej komunikacji vs z nią
python3 scripts/simulate_pricing.py --mode forecast --price-change-pct 25
python3 scripts/simulate_pricing.py --mode forecast --price-change-pct 25 --transparent-comms

# oferta: pakiety / bundling / abonament / A-B komunikatów
python3 scripts/simulate_pricing.py --mode offer

# audyt tekstu promocji
python3 scripts/simulate_pricing.py --mode compliance --promo-copy "Gwarantujemy 100% skuteczność! Promocja -50% tylko dziś" --uses-ai-visuals

# kalibracja pod własną klinikę (eksport CSV: age, location, visit_price_pln, condition_class)
python3 scripts/simulate_pricing.py --mode calibrate --csv-path data/sample_clinic_export.csv

# pełny raport z szokiem rynkowym i dashboardem HTML
python3 scripts/simulate_pricing.py --mode full --price-change-pct 20 --shocks new-chain-500m --export-html
```

Flagi pomocnicze zobaczysz przez `python3 scripts/simulate_pricing.py --help`.

## Przykładowe prompty w Claude Code

- „Uruchom symulację podwyżki cen o 20% i pokaż dwa sweet spoty.”
- „Co stanie się z oceną Google i EBITDA przez 12 miesięcy, jeśli podniosę ceny o 25% bez komunikatu?”
- „Sprawdź ten tekst promocji pod kątem art. 14 UoDL, KEL i Meta Ads: …”
- „Co jeśli wejdzie sieć z 500 mln zł kapitału?”
- „Skalibruj rynek pod mój eksport z gabinetu” (załącz CSV).

## Demo

`reports/demo_executive_dashboard.html` — samodzielny plik (bez zewnętrznych skryptów). To **celowo stresowy scenariusz**: podwyżka +20%, koszt zmienny 70 zł, rynek 3000 pacjentów, wejście sieci 500 mln zł oraz wadliwy tekst promocji z grafikami AI bez oznaczenia. Dlatego EBITDA bywa ujemna, a wynik compliance wynosi 0/100. Nie jest to rekomendacja, tylko test wytrzymałościowy modelu.

Regenerowanie: `python3 scripts/export_dashboard.py --demo --output reports/demo_executive_dashboard.html`.

## Założenia i ograniczenia

- **Pacjenci są syntetyczni.** Kohorta 250 osób reprezentuje rynek `market_size` (domyślnie 2400 realnych pacjentów); skala = `market_size / suma wag`.
- **Parametry modelu to założenia**, nie estymacje z danych: indeksy cen klas, progi oburzenia (>15% podwyżki bez przejrzystej komunikacji), siła Veblena, reakcja konkurencji, tempo recenzji, kształt kolejki, parametry pakietów/decoy/abonamentu (`EXTRAS_COST_RATIO` = 0,40), war game (jakość +0,12, +15 zł na wizytę, 2000 zł kosztów stałych).
- **Kalibracja IPF jest przybliżona.** Na przykładowym CSV maksymalny błąd brzegowy spada z ok. 27,7% (wagi jednakowe) do ok. 9,3%; wagi są ograniczone do [0,2; 3,0], więc dopasowanie nie zawsze jest idealne.
- **Warstwa prawna jest heurystyczna** (reguły regex + punktacja), stan prawny przyjęty wg specyfikacji na `2026-12`. Nie zastępuje prawnika; przed publikacją reklamy zweryfikuj tekst z radcą prawnym i aktualnymi przepisami / politykami platform. Prawdopodobieństwo blokady konta Meta i koszty kar to jawne założenia w `ASSUMPTIONS`.
- W wielu scenariuszach domyślnych sweet spot przychodu i EBITDA **pokrywają się**; rozchodzą się przy presji kosztowej lub szokach.
- Silnik jest deterministyczny (bez losowości) — te same dane wejściowe dają ten sam wynik.

## Struktura repozytorium

```
.claude-plugin/   plugin.json, marketplace.json
agents/           market-simulator.md, compliance-gatekeeper.md
skills/           7 × SKILL.md
engine/           silnik (stdlib)
scripts/          generator, walidator, CLI, raport, dashboard
data/             schema.json, patients_250.json, sample_clinic_export.csv
reports/          demo_executive_dashboard.html
tests/            testy jednostkowe (unittest)
.github/workflows CI: manifest, generowanie, walidacja, testy, demo
```

## Wymagania i CI

Python ≥ 3.8 (CI: 3.9, 3.11, 3.12). Brak zależności zewnętrznych. Workflow `validate-plugin.yml` sprawdza manifest (2 agenci, 7 skilli), generuje i waliduje bazę, uruchamia testy i eksportuje demo.

## Zastrzeżenie

Narzędzie ma charakter analityczny i edukacyjny. Wyniki symulacji i audytu nie są poradą prawną, medyczną, podatkową ani inwestycyjną.
