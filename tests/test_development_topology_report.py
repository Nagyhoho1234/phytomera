"""Checks for reconstruction custody and development-topology report rendering."""

import copy
import importlib.util
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest
from urllib.parse import unquote

REPORT_SCRIPT = Path(__file__).resolve().parents[1] / "research/wave4/development_topology/report.py"
SPEC = importlib.util.spec_from_file_location("development_topology_report_under_test", REPORT_SCRIPT)
report = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(report)


def no_event_case(history):
    scenario = {
        "scenario_id": "unit-case",
        "start_day": 4,
        "end_day": 4,
        "opening": {"history": history, "events": []},
        "inventory": {"positions": [{"id": "p1"}]},
        "events": [],
    }
    complete = history == "complete"
    zeros = dict.fromkeys(report.EXIT_KINDS, 0)
    opening = {"day": None, "planned_capacity": 1, "appeared_positions": 0, "planned_positions": int(complete),
               "unknown_positions": int(not complete), "buds": 0, "flowers": 0, "floral_aborted": 0,
               "attached_green": 0, "attached_ripe": 0, "standing": 0, "never_issued": int(complete),
               "opening_standing": 0, "run_set": 0, "opening_known_exits": zeros, "run_exits": zeros,
               "known_lifetime_set": 0, "lifetime_set": 0 if complete else None,
               "lifetime_exits": zeros if complete else None}
    result = {"schema": report.RESULT_SCHEMA, "scenario_id": "unit-case", "history": history,
              "start_day": 4, "end_day": 4, "opening": opening, "daily": [{**opening, "day": 4}], "ledger": []}
    return scenario, result


class ReportTest(unittest.TestCase):
    def test_strict_json(self):
        for text in ('{"x": 1, "x": 2}', '{"x": 1e309}', '{"x": NaN}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                report.load_json(text, "fixture")

    def test_checks_complete_and_partial_ledgers(self):
        for scope in ("complete", "partial"):
            with self.subTest(scope=scope):
                scenario, result = no_event_case(scope)
                self.assertEqual(report.ledger_checks(scenario, result), 2)
                changed = copy.deepcopy(result)
                changed["daily"][0]["run_set"] = 1
                with self.assertRaisesRegex(ValueError, "accounting differs"):
                    report.ledger_checks(scenario, changed)

    def test_partial_lifetime_zero_has_no_empirical_meaning(self):
        scenario, result = no_event_case("partial")
        result["daily"][0]["lifetime_set"] = 0
        with self.assertRaisesRegex(ValueError, "Partial history"):
            report.ledger_checks(scenario, result)

    def test_escape_labels_and_render_one_day_chart(self):
        _, result = no_event_case("partial")
        result["scenario_id"] = '<img src="bad">'
        chart = report.graph(result, 1)
        self.assertIn("&lt;img src=&quot;bad&quot;&gt;", chart)
        self.assertIn("aria-labelledby=\"chart-1\"", chart)
        self.assertIn("<circle", chart)
        self.assertIn("Daily closing counts per plant", chart)
        self.assertNotIn("<img", chart)

    def test_failure_matrix_requires_matching_inputs_and_last_good(self):
        ref = {"expected": "event", "exit_code": 1, "input_sha256": "a" * 64,
               "diagnostic": "event rejected", "last_good_preserved": True}
        native = {**ref, "exit_code": 2, "expected_context": "event", "absent_target_preserved": True,
                  "stdout_empty": True, "temporary_files_absent": True}
        reference, native_manifest = {"invalid_cases": {"bad-event": ref}}, {"invalid_cases": {"bad-event": native}}
        rows = report.failure_rows(reference, native_manifest)
        self.assertEqual(rows[0]["category"], "event")
        self.assertEqual(rows[0]["native"], "Rejected · exit 2")
        native["last_good_preserved"] = False
        with self.assertRaisesRegex(ValueError, "preservation"):
            report.failure_rows(reference, native_manifest)
        native.update(last_good_preserved=True, input_sha256="b" * 64)
        with self.assertRaisesRegex(ValueError, "inputs differ"):
            report.failure_rows(reference, native_manifest)

    def test_stale_working_tree_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report.git(root, "init")
            file = root / "example.json"
            original = b'{"a": 1}\n'
            file.write_bytes(original)
            report.git(root, "add", "example.json")
            report.git(root, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-m", "fixture")
            revision = report.git(root, "rev-parse", "HEAD").decode().strip()
            pin = {"path": "example.json", "revision": revision, **report.digest(original)}
            self.assertEqual(report.pinned_file(root, pin), original)
            file.write_bytes(b'{"a": 2}\n')
            with self.assertRaisesRegex(ValueError, "Working-tree artifact"):
                report.pinned_file(root, pin)



    def test_published_report_matches_actual_receipts_and_links_resolve(self):
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.anchors = set()
                self.links = []

            def handle_starttag(self, tag, attrs):
                values = dict(attrs)
                if "id" in values:
                    self.anchors.add(values["id"])
                if tag == "a":
                    self.links.append(values["href"])

        published = report.ROOT / report.REPORT
        rendered = report.generate(report.ROOT, (published / "inputs.json").read_bytes())
        for name, data in rendered.items():
            self.assertEqual((published / name).read_bytes(), data, name)
        links = Links()
        links.feed(rendered["index.html"].decode())
        self.assertTrue(links.links)
        for link in links.links:
            if link.startswith("#"):
                self.assertIn(link[1:], links.anchors)
            else:
                target = (published / unquote(link)).resolve()
                self.assertTrue(target.is_relative_to(report.ROOT))
                self.assertTrue(target.is_file(), link)


if __name__ == "__main__":
    unittest.main()
