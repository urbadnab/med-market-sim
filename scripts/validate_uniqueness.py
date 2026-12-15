#!/usr/bin/env python3
"""Walidator bazy 250 pacjentów: unikalność DNA/imion/ID, rozkłady, spójność demograficzna, zgodność ze schematem.

Użycie:  python3 scripts/validate_uniqueness.py [ścieżka/do/patients_250.json]
Kod wyjścia 0 = OK, 1 = wykryto błędy. Wyłącznie biblioteka standardowa.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "patients_250.json"
SCHEMA = ROOT / "data" / "schema.json"

COHORT_RANGES = {
    "Gen Z (18-25)": (18, 25),
    "Młodzi dorośli (26-35)": (26, 35),
    "30-45 lat": (36, 45),
    "46-59 lat": (46, 59),
    "Przedemerytalni (60-64)": (60, 64),
    "Seniorzy (65-84)": (65, 84),
}


# --------------------------------------------------------------------------- mini JSON Schema
def _type_ok(value, expected):
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    return True


def validate_schema(value, schema, path="$"):
    """Minimalny walidator podzbioru JSON Schema (type, enum, required, properties, items,
    minimum/maximum, minLength, pattern, minItems/maxItems, additionalProperties)."""
    errors = []
    t = schema.get("type")
    if t and not _type_ok(value, t):
        return ["%s: oczekiwano typu %s" % (path, t)]
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: wartość %r spoza enum" % (path, value))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append("%s: %r < minimum %r" % (path, value, schema["minimum"]))
        if "maximum" in schema and value > schema["maximum"]:
            errors.append("%s: %r > maximum %r" % (path, value, schema["maximum"]))
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append("%s: za krótki tekst" % path)
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append("%s: %r nie pasuje do wzorca" % (path, value))
    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errors.append("%s: brak pola %s" % (path, req))
        props = schema.get("properties", {})
        for k, v in value.items():
            if k in props:
                errors.extend(validate_schema(v, props[k], "%s.%s" % (path, k)))
            elif schema.get("additionalProperties") is False:
                errors.append("%s: niedozwolone pole %s" % (path, k))
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append("%s: za mało elementów (%d)" % (path, len(value)))
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append("%s: za dużo elementów (%d)" % (path, len(value)))
        if "items" in schema:
            for i, item in enumerate(value):
                errors.extend(validate_schema(item, schema["items"], "%s[%d]" % (path, i)))
    return errors


# --------------------------------------------------------------------------- reguły biznesowe
def recompute_dna(p):
    raw = "|".join([
        p["cohort"], p["location"], p["family_status"], p["occupation"], p["wealth_tier"],
        p["condition"], p["moral_values"], p["medical_worldview"], p["health_vision"], p["market_relation"],
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def validate(patients, schema=None):
    errors = []
    warnings = []
    n = len(patients)
    if n != 250:
        errors.append("Oczekiwano 250 pacjentów, jest %d" % n)

    for field, label in (("id", "ID"), ("name", "imion i nazwisk"), ("dna_hash", "DNA")):
        c = Counter(p[field] for p in patients)
        dups = [k for k, v in c.items() if v > 1]
        if dups:
            errors.append("Duplikaty %s: %s" % (label, dups[:5]))

    for p in patients:
        if recompute_dna(p) != p["dna_hash"]:
            errors.append("%s: dna_hash nie zgadza się z polami pacjenta" % p["id"])
        lo, hi = COHORT_RANGES.get(p["cohort"], (0, 200))
        if not lo <= p["age"] <= hi:
            errors.append("%s: wiek %d poza kohortą %s" % (p["id"], p["age"], p["cohort"]))
        if p["age"] >= 65 and p["occupation"] not in ("Emeryt", "Inwestor/Rentier"):
            errors.append("%s: senior z zawodem %s" % (p["id"], p["occupation"]))
        if p["age"] <= 25 and p["occupation"] in ("Zarząd korporacji", "Emeryt", "Inwestor/Rentier"):
            errors.append("%s: Gen Z z zawodem %s" % (p["id"], p["occupation"]))
        if p["wealth_tier"] == "UHNW" and p["location"] not in ("Metropolia", "Przedmieścia premium"):
            errors.append("%s: UHNW w lokalizacji %s" % (p["id"], p["location"]))
        if p["wealth_tier"] == "UHNW" and p["payment_method"] != "Gotówka bez patrzenia":
            errors.append("%s: UHNW z płatnością %s" % (p["id"], p["payment_method"]))
        m = p["metrics"]
        if p["condition_class"] == "A" and p["urgency_score"] < 70:
            errors.append("%s: klasa A z niską pilnością %d" % (p["id"], p["urgency_score"]))
        if m["veblen_effect"] >= 60 and p["wealth_tier"] in ("Przetrwanie", "Oszczędny") and p["medical_worldview"] != "Statusowy":
            warnings.append("%s: wysoki Veblen przy niskiej zamożności" % p["id"])

    classes = Counter(p["condition_class"] for p in patients)
    for cls in "ABCDE":
        if classes.get(cls, 0) != 50:
            errors.append("Klasa %s: %d pacjentów (oczekiwano 50)" % (cls, classes.get(cls, 0)))

    wealth = Counter(p["wealth_tier"] for p in patients)
    if len(wealth) != 6:
        errors.append("Nie wszystkie 6 progów zamożności są obecne: %s" % dict(wealth))
    moral = Counter(p["moral_values"] for p in patients)
    if len(moral) != 6 or min(moral.values()) < 15:
        errors.append("Zbyt nierówny rozkład profili moralnych: %s" % dict(moral))
    cells = Counter((p["moral_values"], p["wealth_tier"]) for p in patients)
    if len(cells) < 30:
        warnings.append("Mapa ciepła 6x6 ma tylko %d niepustych komórek" % len(cells))
    rel = Counter(p["market_relation"] for p in patients)
    if len(rel) != 6:
        errors.append("Brak pełnego zestawu relacji z rynkiem: %s" % dict(rel))

    if schema is not None:
        errors.extend(validate_schema(patients, schema)[:20])
    return errors, warnings, {
        "total": n,
        "unique_dna": len({p["dna_hash"] for p in patients}),
        "unique_names": len({p["name"] for p in patients}),
        "classes": dict(classes),
        "wealth": dict(wealth),
        "moral": dict(moral),
        "relation": dict(rel),
        "heatmap_cells_nonempty": len(cells),
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    path = Path(argv[0]) if argv else DEFAULT_DB
    patients = json.loads(path.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8")) if SCHEMA.exists() else None
    errors, warnings, stats = validate(patients, schema)
    for w in warnings:
        print("UWAGA:", w)
    if errors:
        for e in errors:
            print("BŁĄD:", e)
        print("WALIDACJA NIEUDANA (%d błędów)" % len(errors))
        return 1
    print("OK: %d pacjentów, %d unikalnych DNA, %d unikalnych imion, schemat zgodny, rozkłady poprawne."
          % (stats["total"], stats["unique_dna"], stats["unique_names"]))
    print("    klasy:", stats["classes"], "| niepuste komórki mapy ciepła:", stats["heatmap_cells_nonempty"], "/ 36")
    return 0


if __name__ == "__main__":
    sys.exit(main())
