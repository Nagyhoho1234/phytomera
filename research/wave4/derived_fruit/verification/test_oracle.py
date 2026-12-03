"""Focused regressions for the authored fixtures and independent audit."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal as D, localcontext
from fractions import Fraction
from math import fsum
from types import SimpleNamespace
import unittest

from .checks import audit, nodes
from .oracle import MASS, STATE, witness
from .run import bad_requests, check_manufactured, custody_check, fixture, fixture_catalog, simulate


class OracleExamples(unittest.TestCase):
    def test_exact_contact_basis(self):
        water_released = Fraction(MASS[3]) * 390625
        self.assertEqual(water_released, Fraction(3603, 512))
        self.assertEqual(Fraction("8.587890625") + water_released, Fraction("15.625"))
        triple = witness(fixture("triple_contact"))
        self.assertEqual(triple.brackets["water"], (D("62.5"), D("62.5")))
        check_manufactured("triple_contact", {"rows": triple.rows})

    def test_repeated_output_time(self):
        exact = 1 / (1 + Fraction(1, 2**55))
        self.assertLess(exact, 1)
        self.assertEqual(float(exact), 1)
        repeated = witness(fixture("repeated_output_time"))
        event, knot = [row for row in repeated.rows if float(row["time_min"]) == 1]
        self.assertLess(event["time_min"], knot["time_min"])
        self.assertNotEqual(set(event["markers"]), set(knot["markers"]))
        self.assertEqual(event["rates_left"]["repeat_construction_umol_per_min"], D.from_float(2**-55))
        self.assertEqual(event["rates_right"]["repeat_construction_umol_per_min"], 0)

    def test_coupled_targets(self):
        trajectory = witness(fixture("coupled_refill"))
        final = trajectory.rows[-1]
        target = (2.164042561333445, 0.156096230637253, 2.142267459832193, 0.004818741572819392)
        for key, value in zip(STATE, target):
            self.assertAlmostEqual(float(final[key]), value, places=14)
        zeros = [row for row in trajectory.rows if "hexose_zero_contact" in row["markers"]]
        self.assertEqual(len(zeros), 1)
        self.assertEqual(zeros[0]["rates_left"]["growth_oxidation_umol_per_min"], D("0.5"))
        self.assertEqual(zeros[0]["rates_right"]["growth_oxidation_umol_per_min"], 0)

    def test_interior_loss_is_detected_before_recovery(self):
        wet = witness(fixture("water_minimum_positive"))
        drying = witness(fixture("water_minimum_negative"))
        self.assertEqual(wet.status, "completed")
        self.assertEqual(drying.status, "water_depleted")
        self.assertLess(drying.minutes[-1], 1)
        self.assertGreater(wet.rows[-1]["water_g"], D("0.00000002"))

    def test_gauss_rules_integrate_polynomial_moments(self):
        for order in (8, 16):
            for exponent in range(2 * order):
                terms = [weight * float(node)**exponent for node, weight in nodes(order)]
                expected = 0 if exponent % 2 else 2 / (exponent + 1)
                self.assertAlmostEqual(fsum(terms), expected, places=14)


class ReferenceAudit(unittest.TestCase):
    def setUp(self):
        from research.wave4.derived_fruit import reference

        self.reference = reference

    def test_full_fixture_catalog(self):
        for item in fixture_catalog()["requests"]:
            with self.subTest(case=item["id"]):
                request = fixture(item["id"])
                trace = simulate(self.reference, request)
                evidence = audit(trace, request, witness(request))
                check_manufactured(item["id"], trace.to_dict())
                if item["id"] != "dry_opening":
                    self.assertGreater(evidence["panels"], 0)

    def test_cumulative_mutation_fails(self):
        request = fixture("open_oxidation")
        trace = simulate(self.reference, request)
        corrupted = deepcopy(trace.to_dict())
        corrupted["rows"][-1]["cumulative"]["oxygen_in_umol"] += 1
        simulated = SimpleNamespace(to_dict=lambda: corrupted, intervals=trace.intervals)
        with self.assertRaisesRegex(AssertionError, "oxygen_in_umol"):
            audit(simulated, request, witness(request))

    def test_dense_mutation_fails_with_unchanged_reported_rows(self):
        request = fixture("open_oxidation")
        trace = simulate(self.reference, request)

        def altered_rate(interval, time):
            rates = dict(interval.rates(time))
            with localcontext() as ctx:
                ctx.prec = 100
                phase = (time - interval.start_min) / (interval.end_min - interval.start_min)
                if D("0.28") < phase < D("0.4"):
                    rates["carbon_dioxide_out_umol_per_min"] += 1
            return rates

        altered = tuple(SimpleNamespace(start_min=i.start_min, end_min=i.end_min, mode=i.mode,
                                        hydrolysis_per_min=i.hydrolysis_per_min,
                                        rates=lambda t, i=i: altered_rate(i, t)) for i in trace.intervals)
        with self.assertRaises((AssertionError, ArithmeticError)):
            audit(SimpleNamespace(to_dict=trace.to_dict, intervals=altered), request, witness(request))

    def test_bad_requests(self):
        receipts = bad_requests(self.reference)
        self.assertGreaterEqual(len(receipts), 11)
        self.assertTrue(all(receipt["status"] == "rejected" for receipt in receipts))

    def test_bad_dense_queries(self):
        trace = simulate(self.reference, fixture("coupled_refill"))
        for sample in ([True], ["1"], [float("nan")], [float("inf")], [2, 1], [3], iter(range(16386))):
            with self.subTest(sample=sample):
                with self.assertRaises(ValueError):
                    trace.to_dict(sample_minutes=sample)

    def test_validated_checkpoint_and_artifact_custody(self):
        result = custody_check(self.reference, fixture_catalog()["required_numerical_failure"])
        self.assertEqual(result["validation_failure_exit"], 2)
        self.assertEqual(result["late_numerical_failure_exit"], 3)
        self.assertEqual(result["publication_failure_exit"], 4)
        self.assertTrue(result["no_partial_outputs"])


if __name__ == "__main__":
    unittest.main()
