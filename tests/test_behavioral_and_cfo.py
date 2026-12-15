"""Testy rdzenia behawioralnego, CFO/pojemności i szeregu 12-miesięcznego."""
import copy
import unittest

from _common import load_patients

from engine import behavioral_core as bc
from engine import cfo_capacity as cc
from engine import timeseries_reputation as ts


def _patient(**metric_overrides):
    """Syntetyczny pacjent testowy — izoluje jedną cechę."""
    p = copy.deepcopy(load_patients()[0])
    p.update({"condition_class": "B", "urgency_score": 40, "wealth_tier": "Zamożny",
              "medical_worldview": "Statusowy", "market_relation": "Świeży pacjent z rynku"})
    p["metrics"].update({"price_sensitivity": 3, "veblen_effect": 50, "switching_friction": 20,
                         "competitor_pull_threshold_pct": 60, "moral_outrage_risk": 10,
                         "max_wtp_pln": 900, "wom_multiplier": 30})
    p["metrics"].update(metric_overrides)
    return p


class TestVeblen(unittest.TestCase):
    def _utility_our(self, p, price):
        s = bc.default_scenario(base_price=450.0, new_price=price)
        d = bc.decide(p, s, incumbent=None, announce=False)
        return d["utilities"][bc.OUR]

    def test_high_veblen_penalizes_deep_discount_below_premium_average(self):
        """Cena <80% średniej Premium obniża użyteczność pacjenta o wysokim Veblenie."""
        high = _patient(veblen_effect=95)
        low = _patient(veblen_effect=10)
        premium_avg = 540.0
        cheap = 0.7 * premium_avg      # ~378 < 80% średniej Premium
        fair = 0.9 * premium_avg
        gap_high = self._utility_our(high, fair) - self._utility_our(high, cheap)
        gap_low = self._utility_our(low, fair) - self._utility_our(low, cheap)
        # bez Veblena tańsza = lepiej (gap ujemny); z Veblenem tańsza traci względnie więcej
        self.assertGreater(gap_high, gap_low)


class TestMoralOutrage(unittest.TestCase):
    def test_outrage_after_large_non_transparent_increase(self):
        p = _patient(moral_outrage_risk=90)
        s = bc.default_scenario(new_price=450 * 1.30, transparent_comms=False)
        d = bc.decide(p, s, incumbent=bc.OUR, announce=True)
        self.assertTrue(d["outrage"])
        self.assertTrue(d["outrage_review_1star"])
        self.assertTrue(d["permanent_churn"])

    def test_no_outrage_below_threshold(self):
        p = _patient(moral_outrage_risk=90)
        s = bc.default_scenario(new_price=450 * 1.10)
        d = bc.decide(p, s, incumbent=bc.OUR, announce=True)
        self.assertFalse(d["outrage"])

    def test_transparent_comms_reduce_outrage(self):
        pats = load_patients()
        base = dict(new_price=450 * 1.25)
        n_opaque = sum(d["outrage"] for d in bc.decide_all(pats, bc.default_scenario(**base)))
        n_open = sum(d["outrage"] for d in bc.decide_all(pats, bc.default_scenario(transparent_comms=True, **base)))
        self.assertGreater(n_opaque, 0)
        self.assertLess(n_open, n_opaque)

    def test_class_a_pain_payer_pays_once_then_leaves(self):
        p = _patient(moral_outrage_risk=95, switching_friction=90)
        p.update({"condition_class": "A", "urgency_score": 95})
        s = bc.default_scenario(new_price=450 * 1.35)
        d = bc.decide(p, s, incumbent=bc.OUR, announce=True)
        if d["decision"] == bc.OUR:
            self.assertTrue(d["class_a_pain_payer"])
            self.assertTrue(d["paid_once"])
        self.assertTrue(d["permanent_churn"])


class TestPainRule(unittest.TestCase):
    def test_long_wait_pushes_urgent_patient_away(self):
        p = _patient()
        p.update({"condition_class": "A", "urgency_score": 95})
        short = bc.default_scenario(our_wait_days=2)
        long_ = bc.default_scenario(our_wait_days=40)
        u_short = bc.decide(p, short, incumbent=None, announce=False)["utilities"][bc.OUR]
        u_long = bc.decide(p, long_, incumbent=None, announce=False)["utilities"][bc.OUR]
        self.assertLess(u_long, u_short)


class TestCFO(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patients = load_patients()
        cls.cfo = cc.make_cfo()

    def test_max_slots(self):
        self.assertEqual(cc.max_slots(self.cfo), 240)

    def test_pnl_identity_and_overflow(self):
        pnl = cc.compute_pnl(400, 400 * 450.0, self.cfo)
        self.assertLessEqual(pnl["delivered_visits"], pnl["slots_available"])
        self.assertGreater(pnl["overflow_patients"], 0)
        expected = (pnl["revenue"] - pnl["doctor_commission"] - pnl["variable_costs"]
                    - pnl["fixed_costs"] - pnl["extra_costs"])
        self.assertAlmostEqual(pnl["ebitda"], expected, delta=1.0)

    def test_queue_grows_nonlinearly_above_85_percent(self):
        self.assertEqual(cc.queue_wait_days(0.80, 3.0), 3.0)
        self.assertEqual(cc.queue_wait_days(0.85, 3.0), 3.0)
        w90, w100 = cc.queue_wait_days(0.90, 3.0), cc.queue_wait_days(1.0, 3.0)
        self.assertGreater(w90, 3.0)
        self.assertGreater(w100, w90)

    def test_profit_per_chair_hour_rises_with_price_despite_fewer_visits(self):
        # rynek ograniczony pojemnością gabinetu (popyt > sloty): wyższa cena = mniej wizyt, ale więcej zysku na godzinę
        s = bc.default_scenario()
        sweep = cc.price_sweep(self.patients, s, self.cfo, market_size=4500)
        rows = {r["change_pct"]: r for r in sweep["rows"]}
        self.assertLess(rows[25]["visits"], rows[0]["visits"])
        self.assertGreater(rows[25]["profit_per_chair_hour_pln"], rows[0]["profit_per_chair_hour_pln"])

    def test_sweep_range_and_sweet_spots(self):
        sw = cc.price_sweep(self.patients, bc.default_scenario(), self.cfo)
        pcts = [r["change_pct"] for r in sw["rows"]]
        self.assertEqual((min(pcts), max(pcts)), (-40, 60))
        self.assertIn("price", sw["revenue_sweet_spot"])
        self.assertIn("price", sw["ebitda_sweet_spot"])
        # przy kosztach zmiennych EBITDA nie optymalizuje się przy niższej cenie niż przychód
        self.assertGreaterEqual(sw["ebitda_sweet_spot"]["price"], sw["revenue_sweet_spot"]["price"])

    def test_market_shares_sum_to_100(self):
        r = cc.simulate_market(self.patients, bc.default_scenario(), self.cfo)
        self.assertAlmostEqual(sum(r["shares_pct"].values()), 100.0, delta=0.5)


class TestTimeseriesReputation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patients = load_patients()
        cls.cfo = cc.make_cfo()

    def test_careless_hike_drops_google_rating_below_4_8(self):
        s = bc.default_scenario(new_price=450 * 1.25, transparent_comms=False)
        res = ts.simulate_12m(self.patients, s, self.cfo)
        self.assertEqual(len(res["monthly"]), 12)
        self.assertLess(res["summary"]["rating_min"], 4.8)
        self.assertGreater(res["summary"]["one_star_total"], 0)

    def test_transparent_hike_protects_rating_better(self):
        bad = ts.simulate_12m(self.patients, bc.default_scenario(new_price=562.5), self.cfo)
        good = ts.simulate_12m(self.patients, bc.default_scenario(new_price=562.5, transparent_comms=True), self.cfo)
        self.assertGreater(good["summary"]["rating_final"], bad["summary"]["rating_final"])
        self.assertGreater(good["summary"]["ebitda_12m"], bad["summary"]["ebitda_12m"])

    def test_cac_increases_up_to_60_percent_at_4_0_stars(self):
        self.assertAlmostEqual(ts.effective_cac(100.0, 4.8), 100.0, places=6)
        self.assertAlmostEqual(ts.effective_cac(100.0, 4.0), 160.0, places=6)
        self.assertGreater(ts.effective_cac(100.0, 4.4), 100.0)
        self.assertLessEqual(ts.effective_cac(100.0, 3.0), 160.0 + 1e-6)

    def test_ltv_by_class_present(self):
        res = ts.simulate_12m(self.patients, bc.default_scenario(), self.cfo)
        self.assertEqual(sorted(res["ltv_by_class"].keys()), list("ABCDE"))


if __name__ == "__main__":
    unittest.main()
