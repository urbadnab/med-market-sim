"""Testy bazy 250 pacjentów i reguł demograficznych."""
import copy
import json
import unittest
from collections import Counter

import _common  # noqa: F401  (ustawia sys.path)
from _common import ROOT, load_patients

import validate_uniqueness as vu


class TestPatientDatabase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patients = load_patients()
        cls.schema = json.loads((ROOT / "data" / "schema.json").read_text(encoding="utf-8"))

    def test_exactly_250_patients(self):
        self.assertEqual(len(self.patients), 250)

    def test_ids_names_and_dna_are_100_percent_unique(self):
        for field in ("id", "name", "dna_hash"):
            self.assertEqual(len({p[field] for p in self.patients}), 250, field)

    def test_dna_hash_matches_patient_fields(self):
        for p in self.patients:
            self.assertEqual(vu.recompute_dna(p), p["dna_hash"], p["id"])

    def test_class_balance_50_each(self):
        counts = Counter(p["condition_class"] for p in self.patients)
        self.assertEqual(dict(counts), {c: 50 for c in "ABCDE"})

    def test_age_matches_cohort_and_occupation_rules(self):
        for p in self.patients:
            lo, hi = vu.COHORT_RANGES[p["cohort"]]
            self.assertTrue(lo <= p["age"] <= hi, p["id"])
            if p["age"] >= 65:
                self.assertIn(p["occupation"], ("Emeryt", "Inwestor/Rentier"))
            if p["age"] <= 25:
                self.assertNotIn(p["occupation"], ("Zarząd korporacji", "Emeryt", "Inwestor/Rentier"))

    def test_uhnw_is_coherent(self):
        uhnw = [p for p in self.patients if p["wealth_tier"] == "UHNW"]
        self.assertGreater(len(uhnw), 10)
        for p in uhnw:
            self.assertIn(p["location"], ("Metropolia", "Przedmieścia premium"))
            self.assertEqual(p["payment_method"], "Gotówka bez patrzenia")
            self.assertGreaterEqual(p["metrics"]["max_wtp_pln"], 2600)

    def test_class_a_patients_are_urgent_and_less_price_sensitive(self):
        a = [p for p in self.patients if p["condition_class"] == "A"]
        self.assertTrue(all(p["urgency_score"] >= 70 for p in a))
        mean = lambda xs: sum(xs) / len(xs)
        others = [p for p in self.patients if p["condition_class"] != "A"]
        self.assertLess(mean([p["metrics"]["price_sensitivity"] for p in a]),
                        mean([p["metrics"]["price_sensitivity"] for p in others]))

    def test_heatmap_6x6_is_fully_populated(self):
        cells = {(p["moral_values"], p["wealth_tier"]) for p in self.patients}
        self.assertEqual(len(cells), 36)

    def test_full_validator_passes(self):
        errors, _warnings, stats = vu.validate(self.patients, self.schema)
        self.assertEqual(errors, [])
        self.assertEqual(stats["unique_dna"], 250)

    def test_validator_detects_duplicate_dna_and_schema_breaks(self):
        broken = copy.deepcopy(self.patients)
        broken[1]["dna_hash"] = broken[0]["dna_hash"]
        broken[2]["metrics"]["max_wtp_pln"] = "dużo"
        errors, _w, _s = vu.validate(broken, self.schema)
        self.assertTrue(any("Duplikaty DNA" in e for e in errors))
        self.assertTrue(any("max_wtp_pln" in e for e in errors))

    def test_cli_validator_exit_code_zero(self):
        self.assertEqual(vu.main([str(ROOT / "data" / "patients_250.json")]), 0)


if __name__ == "__main__":
    unittest.main()
