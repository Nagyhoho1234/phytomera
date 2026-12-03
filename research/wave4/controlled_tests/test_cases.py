"""Independent contract checks for every generated case and its input identity."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

WAVE4 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WAVE4))
from controlled_cases import generate_cases, verify_native_identity, verify_native_scenario_digest  # noqa: E402

BASE = WAVE4.parents[1] / "examples/research/w4_plant_v1.json"
PINNED_SHA256 = "4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083"
REF_ID = "CTRLPLANT-REF-D1S1"
SELECTORS = (
    ("D0S0", "absolute-headroom", "linear-beer-quantum-slope"),
    ("D0S1", "absolute-headroom", "patch-leaf-response"),
    ("D1S0", "daily-increment", "linear-beer-quantum-slope"),
    ("D1S1", "daily-increment", "patch-leaf-response"),
)
OVERRIDES = ("/case_id", "/demand_rule", "/source_rule", "/initial/subdivision_depth", "/days")


def _encoded(value):
    # Compare independently constructed JSON trees, including int/float types.
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class ControlledCasesTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def test_complete_matrix_matches_contract_and_pinned_ancestry(self):
        original = BASE.read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(), PINNED_SHA256)
        base = json.loads(original)
        output = self.root / "all"
        manifest = generate_cases(BASE, output)
        self.assertEqual(BASE.read_bytes(), original)
        self.assertEqual(manifest, json.loads((output / "manifest.json").read_bytes()))
        self.assertEqual(set(manifest), {"schema_version", "base_file_sha256", "base_revision", "synthetic", "cases"})
        self.assertEqual(manifest["schema_version"], "controlled-cases-1")
        self.assertEqual(manifest["base_revision"], "b8fa660")
        self.assertEqual(manifest["base_file_sha256"], PINNED_SHA256)
        self.assertIs(manifest["synthetic"], False)
        intended = [
            (f"CTRLPLANT-{treatment}-{suffix}", depth, demand, source, beam, thinning)
            for treatment, beam, thinning in (("REF", 230.0, False), ("SHA", 115.0, False), ("LOD", 230.0, True))
            for suffix, demand, source in SELECTORS
            for depth in (1, 4, 5)
        ]
        self.assertEqual(len(manifest["cases"]), 36)
        self.assertEqual(
            {(item["case_id"], item["depth"]) for item in manifest["cases"]},
            {(case_id, depth) for case_id, depth, *_ in intended},
        )
        self.assertEqual(len(list(output.rglob("*.json"))), 37)
        actual = {(item["case_id"], item["depth"]): item for item in manifest["cases"]}
        for case_id, depth, demand, source, beam, thinning in intended:
            with self.subTest(case_id=case_id, depth=depth):
                item = actual[case_id, depth]
                relative_path = f"{case_id}/depth-{depth}.json"
                raw = (output / relative_path).read_bytes()
                self.assertEqual(item, {
                    "case_id": case_id,
                    "depth": depth,
                    "input_path": relative_path,
                    "input_raw_sha256": hashlib.sha256(raw).hexdigest(),
                    "demand_rule": demand,
                    "source_rule": source,
                })
                self.assertIs(type(item["depth"]), int)
                expected_provenance = {
                    key: base["provenance"][key]
                    for key in ("/initial", "/parameter_set")
                }
                expected_provenance.update({
                    pointer: {
                        "confidence": "D",
                        "origin": "W4_CONTROLLED_COMPARISON_CONTRACT.md v1",
                        "units": "see resolved parameters",
                        "description": pointer,
                    }
                    for pointer in OVERRIDES
                })
                expected = {
                    "format": "cropsim-w4-controlled-scenario-1",
                    "model_profile": {"id": "twiggy-red-controlled-comparison", "version": 1},
                    "parameter_set": "twiggy35-inventory-v1",
                    "case_id": case_id,
                    "demand_rule": demand,
                    "source_rule": source,
                    "initial": {
                        "reserve_ch2o_mg": 0.0,
                        "relative_growth_rates_per_day": [0.0] * 5,
                        "light_mode": "geometry-resolved-direct",
                        "subdivision_depth": depth,
                        "par_absorptance": 1.0,
                    },
                    "provenance": expected_provenance,
                    "days": [
                        {
                            "day": day,
                            "mean_temperature_c": 21.0,
                            "events": [{"kind": "thin_fruit", "organ_id": 34}] if thinning and day == 28 else [],
                            "intervals": [{
                                "start_hour": 0.0,
                                "end_hour": 16.0,
                                "beams": [{"toward_light": [0.0, 0.0, 1.0], "normal_par_umol_photons_m2_s": beam}],
                            }],
                        }
                        for day in range(1, 81)
                    ],
                }
                document = json.loads(raw)
                self.assertEqual(_encoded(document), _encoded(expected))
                for position, day in enumerate(document["days"]):
                    recovered = json.loads(_encoded(day))
                    if beam == 115.0:
                        recovered["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"] = 230.0
                    if thinning and position == 27:
                        recovered["events"] = []
                    self.assertEqual(_encoded(recovered), _encoded(base["days"][position]))

    def test_generation_is_byte_deterministic_for_same_selection(self):
        first = self.root / "first"
        second = self.root / "second"
        ids = ["CTRLPLANT-LOD-D0S1", REF_ID]
        generate_cases(BASE, first, ids, (5, 1))
        generate_cases(BASE, second, reversed(ids), (1, 5))
        for folder in (first, second):
            self.assertEqual(len(list(folder.rglob("*.json"))), 5)
        self.assertEqual(
            {path.relative_to(first): path.read_bytes() for path in first.rglob("*.json")},
            {path.relative_to(second): path.read_bytes() for path in second.rglob("*.json")},
        )

    def test_rejected_selections_leave_output_uncreated(self):
        bad_ids = ([], ["CTRLPLANT-REF-D2S0"], ["CTRLPLANT-FOG-D1S1"], [REF_ID.lower()],
                   [REF_ID + " "], ["../" + REF_ID], [REF_ID, REF_ID], [None])
        bad_depths = ((), (0,), (2,), (6,), (4.0,), ("4",), (True,), (1, 1))
        output = self.root / "rejected"
        for ids in bad_ids:
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, "case ID"):
                generate_cases(BASE, output, ids)
        for depths in bad_depths:
            with self.subTest(depths=depths), self.assertRaisesRegex(ValueError, "depth"):
                generate_cases(BASE, output, depths=depths)
        self.assertFalse(output.exists())

    def test_base_rejects_reformatted_and_changed_bytes(self):
        raw = BASE.read_bytes()
        for index, variant in enumerate((raw + b"\n", raw.replace(b"230.0", b"231.0", 1))):
            with self.subTest(index=index):
                impostor = self.root / f"tampered-{index}.json"
                impostor.write_bytes(variant)
                output = self.root / "rejected"
                with self.assertRaisesRegex(ValueError, "base SHA-256 mismatch"):
                    generate_cases(impostor, output)
                self.assertFalse(output.exists())
                self.assertEqual(impostor.read_bytes(), variant)

    def test_existing_directory_and_file_are_preserved(self):
        output = self.root / "existing"
        output.mkdir()
        with self.assertRaises(FileExistsError):
            generate_cases(BASE, output, [REF_ID], (1,))
        self.assertEqual(list(output.iterdir()), [])
        sentinel = output / "manifest.json"
        sentinel.write_bytes(b"prior manifest")
        with self.assertRaises(FileExistsError):
            generate_cases(BASE, output, [REF_ID], (1,))
        self.assertEqual(list(output.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_bytes(), b"prior manifest")
        with self.assertRaises(FileExistsError):
            generate_cases(BASE, sentinel, [REF_ID], (1,))
        self.assertEqual(sentinel.read_bytes(), b"prior manifest")

    def test_native_digest_fixture_preserves_numeric_tokens_and_string_whitespace(self):
        compact = br'{"a":"two  spaces \"quote\" \\ tab\t","b":[1,1.0,0.00000010,-0.0]}'
        native_fixture = br'''
          {
            "a": "two  spaces \"quote\" \\ tab\t",
            "b": [ 1, 1.0, 0.00000010, -0.0 ]
          }
        '''
        input_path = self.root / "variant.json"
        input_path.write_bytes(compact.replace(b"0.00000010", b"1e-7").replace(b'"a":', b'\n"a": '))
        digest = hashlib.sha256(compact).hexdigest()
        self.assertNotEqual(hashlib.sha256(input_path.read_bytes()).hexdigest(), digest)
        self.assertEqual(verify_native_scenario_digest(input_path, native_fixture, digest), digest)
        with self.assertRaisesRegex(ValueError, "case SHA-256 mismatch"):
            verify_native_scenario_digest(input_path, native_fixture, "0" * 64)
        for token, replacement in ((b"1, 1.0", b"1, 1"), (b"-0.0", b"0.0"), (b"two  spaces", b"two spaces")):
            with self.subTest(token=token), self.assertRaisesRegex(ValueError, "differs from the input"):
                verify_native_scenario_digest(input_path, native_fixture.replace(token, replacement), digest)
        with self.assertRaisesRegex(ValueError, "differs from the input"):
            verify_native_scenario_digest(input_path, native_fixture.replace(b"[ 1,", b"[ 1.0,"), digest)
        duplicate = native_fixture.replace(b'"b":', b'"b": [], "b":')
        with self.assertRaisesRegex(ValueError, "duplicate keys"):
            verify_native_scenario_digest(input_path, duplicate, digest)
        out_of_order = native_fixture.replace(b'"a":', b'"z": [], "a":')
        with self.assertRaisesRegex(ValueError, "default order"):
            verify_native_scenario_digest(input_path, out_of_order, digest)

    def test_synthetic_day_zero_bundle_identity_and_metadata_rejection(self):
        folder = self.root / "cases"
        manifest = generate_cases(BASE, folder, [REF_ID], (1,))
        scenario_path = folder / manifest["cases"][0]["input_path"]
        scenario = json.loads(scenario_path.read_bytes())
        digest = hashlib.sha256(_encoded(scenario)).hexdigest()
        fixture = {
            "case_id": REF_ID,
            "case_sha256": digest,
            "committed_day": 0,
            "demand_rule": "daily-increment",
            "forcing_horizon": 80,
            "format": "cropsim-w4-controlled-run-1",
            "implementation": {
                "base_file_sha256": PINNED_SHA256,
                "base_revision": "b8fa660",
                "build": {"nlohmann_json_version": "3.12.0"},
                "hash_policy": {
                    "case": "sha256-nlohmann-json-compact-utf8-v1",
                    "biology": "xxh3-128-nlohmann-json-compact-le-bytes-v1",
                },
                "scenario": "decoy key in another object",
            },
            "scenario": scenario,
            "source_rule": "patch-leaf-response",
            "subdivision_depth": 1,
        }
        bundle = self.root / "synthetic-day-zero.csrun"
        bundle.write_text(json.dumps(fixture, indent=2, sort_keys=True), encoding="utf-8")
        self.assertEqual(verify_native_identity(scenario_path, bundle), digest)
        for key, value, error in (
            ("committed_day", 1, "day zero"),
            ("committed_day", False, "day zero"),
            ("forcing_horizon", 79, "80-day"),
            ("case_id", "CTRLPLANT-SHA-D1S1", "case_id differs"),
            ("case_sha256", "0" * 64, "case SHA-256 mismatch"),
            ("subdivision_depth", 1.0, "subdivision_depth differs"),
            ("implementation", {}, "hash policy"),
            ("implementation", fixture["implementation"] | {"build": {}}, "serializer version"),
            ("implementation", fixture["implementation"] | {"base_revision": "a5ee0f5"}, "pinned base identity"),
        ):
            with self.subTest(key=key):
                bundle.write_bytes(_encoded(fixture | {key: value}))
                with self.assertRaisesRegex(ValueError, error):
                    verify_native_identity(scenario_path, bundle)


if __name__ == "__main__":
    unittest.main()
