from datetime import datetime, timezone
from django.test import TestCase

from .risk import (
    HIGH,
    LOW,
    MODERATE,
    NO_TRAVEL,
    SEVERE,
    evaluate_checkpoint_risk,
    route_rank_key,
)
from .services import sample_checkpoints


class RiskRuleTests(TestCase):
    def test_wind_thresholds(self):
        self.assertEqual(evaluate_checkpoint_risk(20, 0, 0, 20000)["risk_score"], LOW)
        self.assertEqual(evaluate_checkpoint_risk(25, 0, 0, 20000)["risk_score"], MODERATE)
        self.assertEqual(evaluate_checkpoint_risk(35, 0, 0, 20000)["risk_score"], HIGH)
        self.assertEqual(evaluate_checkpoint_risk(45, 0, 0, 20000)["risk_score"], SEVERE)
        self.assertEqual(evaluate_checkpoint_risk(55, 0, 0, 10000)["risk_score"], NO_TRAVEL)

    def test_rain_and_snow_thresholds(self):
        self.assertEqual(evaluate_checkpoint_risk(5, 0.15, 0, 20000)["risk_score"], MODERATE)
        self.assertEqual(evaluate_checkpoint_risk(5, 0.40, 0, 20000)["risk_score"], HIGH)
        self.assertEqual(evaluate_checkpoint_risk(5, 0.75, 0, 20000)["risk_score"], SEVERE)
        self.assertEqual(evaluate_checkpoint_risk(5, 1.20, 0, 20000)["risk_score"], NO_TRAVEL)

        self.assertEqual(evaluate_checkpoint_risk(5, 0, 0.8, 20000)["risk_score"], MODERATE)
        self.assertEqual(evaluate_checkpoint_risk(5, 0, 1.5, 20000)["risk_score"], HIGH)
        self.assertEqual(evaluate_checkpoint_risk(5, 0, 2.5, 20000)["risk_score"], SEVERE)
        self.assertEqual(evaluate_checkpoint_risk(5, 0, 3.5, 20000)["risk_score"], NO_TRAVEL)

    def test_load_weight_rules(self):
        # 45-54 mph + >30,000 lb -> No Travel (normally Severe)
        res_heavy = evaluate_checkpoint_risk(48, 0, 0, 35000)
        self.assertEqual(res_heavy["risk_level"], "No Travel")
        self.assertTrue(res_heavy["load_rule_triggered"])

        # 45-54 mph + <=30,000 lb -> stays Severe
        res_light = evaluate_checkpoint_risk(48, 0, 0, 28000)
        self.assertEqual(res_light["risk_level"], "Severe")
        self.assertFalse(res_light["load_rule_triggered"])

        # 35-44 mph + >40,000 lb -> Severe (normally High)
        res_42k = evaluate_checkpoint_risk(38, 0, 0, 42000)
        self.assertEqual(res_42k["risk_level"], "Severe")
        self.assertTrue(res_42k["load_rule_triggered"])

    def test_route_ranking_priority(self):
        r1 = {"no_travel_miles": 0, "severe_miles": 10, "high_miles": 0, "avg_risk": 0.5, "duration_minutes": 180}
        r2 = {"no_travel_miles": 0, "severe_miles": 0, "high_miles": 50, "avg_risk": 1.2, "duration_minutes": 220}
        r3 = {"no_travel_miles": 0, "severe_miles": 0, "high_miles": 25, "avg_risk": 0.8, "duration_minutes": 240}
        r4 = {"no_travel_miles": 0, "severe_miles": 0, "high_miles": 25, "avg_risk": 0.8, "duration_minutes": 200}

        ranked = sorted([r1, r2, r3, r4], key=route_rank_key)
        self.assertEqual(ranked, [r4, r3, r2, r1])


class CheckpointSamplingTests(TestCase):
    def test_sample_checkpoints_interval(self):
        # ~69 miles per degree of latitude
        coords = [[40.0, -88.0], [41.0, -88.0]]
        dep = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
        cps = sample_checkpoints(coords, total_miles=69.0, total_minutes=69.0, interval_miles=25, departure_dt=dep)

        self.assertEqual([cp["mile_marker"] for cp in cps], [0.0, 25.0, 50.0])
        self.assertEqual(cps[1]["eta"], datetime(2026, 12, 6, 12, 25, tzinfo=timezone.utc))
        self.assertEqual(cps[2]["eta"], datetime(2026, 12, 6, 12, 50, tzinfo=timezone.utc))
