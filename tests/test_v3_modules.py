"""Testy modułów v3: compliance, oferty, kalibracja BYOD, szoki, wargame, kohorta, CLI i dashboard."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from _common import ROOT, SAMPLE_CSV, load_patients

from engine import behavioral_core as bc
from engine import calibration as cal
from engine import cfo_capacity as cc
from engine import compliance_gatekeeper as cg
from engine import offer_architecture as oa
from engine import shocks as sh

import export_dashboard
import simulate_pricing

FLAWED = ("Gwarantujemy 100% skuteczność! Zdjęcia przed i po. Promocja -50% tylko dziś, "
          "ostatnie miejsca! Jedyny najlepszy lekarz w mieście.")


class TestCompliance(unittest.TestCase):
    def test_flawed_copy_flagged_under_uodl_and_meta(self):
        a = cg.audit(FLAWED)
        self.assertEqual(a["pillars"]["UoDL"]["status"], "naruszenie")
        self.assertGreater(a["pillars"]["UoDL"]["points"], 0)
        self.assertEqual(a["pillars"]["META"]["status"], "naruszenie")
        self.assertLess(a["compliance_score"], 50)
        self.assertTrue(a["safe_rewrite"])
        self.assertNotIn("100%", a["safe_rewrite"])

    def test_clean_copy_scores_100(self):
        a = cg.audit("Zapraszamy na konsultację. Zakres i cena wizyty według cennika.")
        self.assertEqual(a["compliance_score"], 100)

    def test_ai_act_art50_requires_disclosure(self):
        bad = cg.audit("Zapraszamy.", uses_ai_visuals=True, ai_disclosed=False)
        ok = cg.audit("Zapraszamy.", uses_ai_visuals=True, ai_disclosed=True)
        self.assertEqual(bad["pillars"]["AI_ACT"]["status"], "naruszenie")
        self.assertEqual(ok["pillars"]["AI_ACT"]["points"], 0)
        self.assertLess(bad["compliance_score"], ok["compliance_score"])

    def test_risk_adjusted_roi_and_disclaimer(self):
        a = cg.audit(FLAWED, agency_campaign=True)
        self.assertIn("roi", a)
        self.assertIn("disclaimer", a)
        self.assertEqual(a["legal_basis_date"], "2026-12")
        self.assertGreaterEqual(a["meta_ban_probability_pct"], 0)


class TestOffers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patients = load_patients()

    def test_decoy_tiers_lift_arpu(self):
        t = oa.run_tiers(self.patients)
        self.assertGreater(t["arpu_lift_pct"], 0)
        self.assertEqual(len(t["tiers"]), 3)

    def test_tiers_require_three_packages(self):
        with self.assertRaises(ValueError):
            oa.run_tiers(self.patients, tiers=oa.DEFAULT_TIERS[:2])

    def test_bundling_returns_winner(self):
        b = oa.run_bundling(self.patients)
        self.assertIn(b["winner_by_revenue"], ("bundling", "unbundling"))
        self.assertIn("sceptics_and_free_marketeers", b)

    def test_subscription_adoption_and_mrr(self):
        sb = oa.run_subscription(self.patients)
        self.assertGreater(sb["adoption_pct"], 0)
        self.assertLess(sb["adoption_pct"], 100)
        self.assertGreater(sb["mrr_pln"], 0)
        self.assertAlmostEqual(sb["arr_pln"], sb["mrr_pln"] * 12, delta=1.0)

    def test_comms_analysis_and_ab_winner(self):
        self.assertGreater(len(oa.analyze_comms(oa.DEFAULT_COMMS_B)), 0)
        ab = oa.run_ab_comms(self.patients, bc.default_scenario(), cc.make_cfo())
        self.assertEqual(ab["winner"], "B")


class TestCalibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patients = load_patients()

    def test_csv_ipf_reduces_marginal_error_and_respects_bounds(self):
        rows = cal.read_csv(str(SAMPLE_CSV))
        self.assertEqual(len(rows), 60)
        res = cal.calibrate_csv(self.patients, rows)
        fit = res["fit"]
        self.assertLess(fit["max_abs_marginal_error"], fit["uniform_max_abs_marginal_error"])
        ws = list(res["weights"].values())
        self.assertGreaterEqual(min(ws), 0.2 - 1e-6)
        self.assertLessEqual(max(ws), 3.0 + 1e-6)
        self.assertAlmostEqual(sum(ws), res["target_volume"], delta=0.5)

    def test_profile_calibration_shifts_weights_toward_location(self):
        prof = cal.parse_profile("specialty=estetyka; segment=premium; location=Metropolia|Przedmieścia premium")
        res = cal.calibrate_profile(self.patients, prof)
        w = res["weights"]
        inside = [w[p["id"]] for p in self.patients if p["location"] in prof["location"]]
        outside = [w[p["id"]] for p in self.patients if p["location"] not in prof["location"]]
        self.assertGreater(sum(inside) / len(inside), sum(outside) / len(outside))

    def test_profile_rejects_unknown_values(self):
        with self.assertRaises(ValueError):
            cal.parse_profile("segment=luksusowy")
        with self.assertRaises(ValueError):
            cal.parse_profile("location=Księżyc")

    def test_save_and_load_roundtrip(self):
        res = cal.calibrate_profile(self.patients, cal.parse_profile("segment=budget"))
        with tempfile.TemporaryDirectory() as d:
            path = cal.save_profile(res, os.path.join(d, "profile.json"))
            loaded = cal.load_weights(path)
        self.assertEqual(set(loaded), set(res["weights"]))

    def test_normalize_with_bounds(self):
        out = cal.normalize_with_bounds([0.01, 1.0, 50.0, 1.0], 4.0)
        self.assertAlmostEqual(sum(out), 4.0, places=3)
        self.assertTrue(all(0.2 - 1e-9 <= x <= 3.0 + 1e-9 for x in out))


class TestShocks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patients = load_patients()
        cls.cfo = cc.make_cfo()

    def test_new_chain_hits_share_and_ebitda_without_mutating_inputs(self):
        s = bc.default_scenario()
        before = json.dumps(s, sort_keys=True)
        base = cc.simulate_market(self.patients, s, self.cfo)
        pts, s2, cfo2, notes = sh.apply_shocks(self.patients, s, self.cfo, "new-chain-500m")
        shocked = cc.simulate_market(pts, s2, cfo2)
        self.assertEqual(before, json.dumps(s, sort_keys=True))
        self.assertTrue(any(c["name"] == sh.CHAIN_NAME for c in s2["competitors"]))
        self.assertLess(shocked["our_share_pct"], base["our_share_pct"])
        self.assertLess(shocked["pnl"]["ebitda"], base["pnl"]["ebitda"])
        self.assertTrue(notes)

    def test_all_named_shocks_run(self):
        for name in sh.SHOCK_DESCRIPTIONS:
            pts, s2, cfo2, _ = sh.apply_shocks(self.patients, bc.default_scenario(), self.cfo, name)
            r = cc.simulate_market(pts, s2, cfo2)
            self.assertIn("pnl", r, name)

    def test_unknown_shock_rejected(self):
        with self.assertRaises(Exception):
            sh.apply_shocks(self.patients, bc.default_scenario(), self.cfo, "meteoryt")


class TestExtraModules(unittest.TestCase):
    def test_wargame_runs(self):
        from engine import wargame
        res = wargame.run_war_game(load_patients(), bc.default_scenario(), cc.make_cfo())
        self.assertIn("assumptions", res)

    def test_cohort_filters(self):
        from engine import cohort
        pats = load_patients()
        f = cohort.parse_filters("class=A")
        sel = cohort.select_patients(pats, filters=f, limit=1000)
        self.assertTrue(sel)
        self.assertTrue(all(p["condition_class"] == "A" for p in sel))


class TestCLIAndDashboard(unittest.TestCase):
    def _run(self, argv):
        args = simulate_pricing.parse_args(argv)
        return simulate_pricing.run(args)

    def test_cli_price_mode_returns_json_serializable_report(self):
        report = self._run(["--mode", "price", "--price-change-pct", "10"])
        json.dumps(report, ensure_ascii=False)
        self.assertIsInstance(report, dict)

    def test_cli_main_prints_valid_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            simulate_pricing.main(["--mode", "price", "--price-change-pct", "5"])
        json.loads(buf.getvalue())

    def test_full_report_and_html_dashboard(self):
        report = self._run(export_dashboard.DEMO_ARGV)
        html = export_dashboard.render_html(report)
        self.assertGreater(len(html), 10000)
        self.assertGreaterEqual(html.count("<svg"), 2)
        self.assertNotIn("<script src", html)
        self.assertIn("</html>", html)

    def test_committed_demo_dashboard_is_valid(self):
        path = ROOT / "reports" / "demo_executive_dashboard.html"
        self.assertTrue(path.exists())
        html = path.read_text(encoding="utf-8")
        self.assertGreater(len(html), 10000)
        self.assertGreaterEqual(html.count("<svg"), 2)


if __name__ == "__main__":
    unittest.main()
