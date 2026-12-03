"""Report replay and rejection tests with temporary fixture evidence."""

import csv
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import unittest
from urllib.parse import unquote

from .report import OUTPUTS, build_report


class ReportTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "repo"
        self.archive = self.root / "archive"
        self.output = self.repo / "example" / "report"
        self.input = self.repo / "report-input.json"
        self.repo.mkdir()
        self.archive.mkdir()
        artifacts = []
        for role in ("contract", "exposure", "calibration", "input", "result", "review", "native"):
            external = role == "input"
            root = self.archive if external else self.repo
            path = root / f"{role} & file.json"
            payload = role.encode("utf-8")
            path.write_bytes(payload)
            artifacts.append({"id": role, "role": role, "root": "archive" if external else "repo",
                              "path": path.name, "sha256": hashlib.sha256(payload).hexdigest(),
                              "size_bytes": len(payload)})
        self._git("init", "--quiet")
        self._git("add", ".")
        self._commit("Fixture evidence")
        revision = self._git("rev-parse", "HEAD")
        for artifact in artifacts:
            if artifact["root"] == "repo":
                artifact["revision"] = revision
        self.data = {
            "schema_version": 1,
            "artifacts": artifacts,
            "candidates": [
                {"id": "candidate", "endpoint": "Fixture & endpoint", "source": "Fixture crop",
                 "revision": revision, "disposition": "selected", "decision": "Fixture decision",
                 "evidence": ["result"]},
                {"id": "discarded", "endpoint": "Fixture & endpoint", "source": "Fixture crop",
                 "revision": revision, "disposition": "rejected", "decision": "Rejected fixture",
                 "evidence": ["result"]},
            ],
            "assessments": [
                {"id": "retro", "kind": "retrospective_transfer", "status": "reported",
                 "candidate": "candidate", "endpoint": "Fixture & endpoint", "cohort": "Same trial",
                 "grouping": "Sampling date", "selection": "Selection runs inside each training fold",
                 "selection_within_training": True, "prior_exposure": True,
                 "scope": "Fixture observations", "finding": "Fixture exceeded the bound",
                 "evidence": ["result"],
                 "metrics": [{"metric": "MAE", "group": "Date1", "value": 2.0, "unit": "g", "n": 2,
                              "criterion": "≤ 1 g", "met": False}],
                 "residuals": [
                     {"sample": "r1", "group": "Date1", "unit": "g", "observed": 1, "predicted": 3,
                      "source_ref": "Sheet A, row 1", "in_support": True},
                     {"sample": "r2", "group": "Date1", "unit": "g", "observed": 4, "predicted": 2,
                      "source_ref": "Sheet A, row 2", "in_support": True},
                     {"sample": "r3", "group": "Date1", "unit": "g", "observed": 99, "predicted": None,
                      "source_ref": "Sheet A, row 3", "in_support": False,
                      "reason": "Outside fixture domain"},
                 ]},
                {"id": "hold", "kind": "unsupported_endpoint", "status": "unsupported",
                 "candidate": None, "endpoint": "Other endpoint", "cohort": "Other trial",
                 "grouping": "Sampling date", "selection": "None", "prior_exposure": None,
                 "scope": "Missing matched observations", "finding": "Held",
                 "evidence": ["contract", "review"], "metrics": [], "residuals": []},
            ],
            "reproduction": ["python -m research.wave4.model_correction.report --help <fixture>"],
        }

    def _git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args], check=True, capture_output=True, text=True,
        ).stdout.strip()

    def _commit(self, message):
        self._git("-c", "user.name=Report Test", "-c", "user.email=report-test@localhost",
                  "commit", "--quiet", "--allow-empty", "-m", message)

    def _run(self, **kwargs):
        self.input.write_text(json.dumps(self.data), encoding="utf-8")
        build_report(self.input, kwargs.pop("output", self.output),
                     repo=self.repo, evidence_roots={"archive": self.archive}, **kwargs)

    def test_exact_replay_relative_links_and_artifact_manifest(self):
        self._run()
        before = {name: (self.output / name).read_bytes() for name in OUTPUTS}
        self._run(check=True)
        self._run(output=self.root / "replay", link_dir=self.output)
        self.assertEqual(before, {name: (self.root / "replay" / name).read_bytes() for name in OUTPUTS})
        report = before["index.html"].decode("utf-8")
        for title in ("Fitted adequacy", "Retrospective transfer", "Prospective validation",
                      "Numerical parity", "Unsupported endpoints"):
            self.assertIn(title, report)
        self.assertIn("Fixture &amp; endpoint", report)
        self.assertIn("&lt;fixture&gt;", report)
        links = re.findall(r'href="([^"]+)"', report)
        files = [href for href in links if not href.startswith("#")]
        fragments = {href[1:] for href in links if href.startswith("#")}
        self.assertTrue(all((self.output / unquote(href)).is_file() for href in files))
        self.assertTrue(fragments.issubset(set(re.findall(r'id="([^"]+)"', report))))
        self.assertTrue(all(not Path(unquote(href)).is_absolute() for href in links))
        self.assertNotIn("input%20%26%20file.json", report)
        self.assertIn("Rejected fixture", report)
        manifest = json.loads(before["custody.json"])
        self.assertNotIn(str(self.root), json.dumps(manifest))
        self.assertEqual(len(manifest["artifacts"]), 7)
        for artifact in manifest["outputs"]:
            self.assertEqual(hashlib.sha256(before[artifact["path"]]).hexdigest(), artifact["sha256"])
        rows = list(csv.DictReader(before["residuals.csv"].decode("utf-8").splitlines()))
        self.assertEqual([row["residual"] for row in rows], ["2", "-2", ""])
        self.assertEqual(rows[2]["reason"], "Outside fixture domain")

    def test_check_detects_stale_output_without_rewriting(self):
        self._run()
        scores = self.output / "scores.json"
        scores.write_text("stale", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "report output differs"):
            self._run(check=True)
        self.assertEqual(scores.read_text(encoding="utf-8"), "stale")

    def test_corrupt_evidence_fails_before_output(self):
        (self.archive / "input & file.json").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
            self._run()
        self.assertFalse(self.output.exists())

    def test_artifact_must_match_optional_pinned_git_blob(self):
        artifact = self.data["artifacts"][0]
        alternative = b"changed contract"
        (self.repo / artifact["path"]).write_bytes(alternative)
        artifact.update(sha256=hashlib.sha256(alternative).hexdigest(), size_bytes=len(alternative))
        with self.assertRaisesRegex(ValueError, "Git blob identity mismatch"):
            self._run()

    def test_candidate_requires_existing_commit_and_evidence_at_that_revision(self):
        candidate = self.data["candidates"][0]
        original = candidate["revision"]
        blob = self._git("rev-parse", f'{original}:{self.data["artifacts"][0]["path"]}')
        for invalid in ("0" * 40, blob):
            candidate["revision"] = invalid
            with self.subTest(revision=invalid), self.assertRaisesRegex(ValueError, "available Git commit"):
                self._run()
        self._commit("Same artifacts at independent snapshot")
        candidate["revision"] = self._git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "requires an implementation, calibration or result pin at"):
            self._run()
        self.assertFalse(self.output.exists())

    def test_reported_assessment_requires_candidate_evidence_reference(self):
        candidate = self.data["candidates"][0]
        candidate["evidence"] = ["calibration"]
        with self.assertRaisesRegex(ValueError, "must reference evidence pinned to its candidate"):
            self._run()
        self.data["assessments"][0]["evidence"].append("calibration")
        self._run()

    def test_candidate_implementation_and_assessed_results_can_have_distinct_commits(self):
        artifacts = {row["id"]: row for row in self.data["artifacts"]}
        artifacts["native"].update(id="implementation", role="implementation")
        for candidate in self.data["candidates"]:
            candidate["evidence"] = ["implementation"]
        self._commit("Assessment snapshot after the candidate freeze")
        artifacts["result"]["revision"] = self._git("rev-parse", "HEAD")
        self.data["assessments"][0]["evidence"].append("implementation")
        self._run()
        self._run(check=True)

    def test_output_cannot_replace_evidence_or_envelope(self):
        self.output.mkdir(parents=True)
        self.input = self.output / "index.html"
        with self.assertRaisesRegex(ValueError, "output directory already exists"):
            self._run()
        self.assertEqual(json.loads(self.input.read_bytes()), self.data)
        self.assertFalse((self.output / "custody.json").exists())

    def test_build_rejects_existing_output_and_preserves_every_file(self):
        unrelated = self.root / "historical-report"
        unrelated.mkdir()
        marker = unrelated / "index.html"
        marker.write_bytes(b"pre-existing unrelated index")
        with self.assertRaisesRegex(ValueError, "output directory already exists"):
            self._run(output=unrelated)
        self.assertEqual(list(unrelated.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"pre-existing unrelated index")

        self._run()
        original = {name: (self.output / name).read_bytes() for name in OUTPUTS}
        with self.assertRaisesRegex(ValueError, "output directory already exists"):
            self._run()
        self.assertEqual({name: (self.output / name).read_bytes() for name in OUTPUTS}, original)

    def test_rejects_redirected_output_and_missing_child_under_redirect(self):
        target = self.root / "junction-target"
        target.mkdir()
        marker = target / "index.html"
        marker.write_bytes(b"protected index")
        link = self.root / "redirect"
        if os.name == "nt":
            link_quoted = str(link).replace("'", "''")
            target_quoted = str(target).replace("'", "''")
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 f"New-Item -ItemType Junction -Path '{link_quoted}' -Target '{target_quoted}' | Out-Null"],
                check=True, capture_output=True,
            )
            self.assertTrue(link.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
            self.addCleanup(link.rmdir)
        else:
            link.symlink_to(target, target_is_directory=True)
            self.addCleanup(link.unlink)
        for output in (link, link / "new-child"):
            with self.subTest(output=output), self.assertRaisesRegex(ValueError, "redirected report output"):
                self._run(output=output)
        with self.assertRaisesRegex(ValueError, "redirected report output"):
            self._run(output=link, check=True)
        self.assertEqual(list(target.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"protected index")

    def test_unsafe_artifact_path_and_duplicate_json_key(self):
        self.data["artifacts"][0]["path"] = "../contract & file.json"
        with self.assertRaisesRegex(ValueError, "invalid relative evidence path"):
            self._run()
        self.input.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            build_report(self.input, self.output, repo=self.repo)

    def test_nonnumeric_nonfinite_and_duplicate_residuals_are_rejected(self):
        row = self.data["assessments"][0]["residuals"][0]
        for value in (True, "1.0", float("inf")):
            row["observed"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "finite|invalid JSON"):
                self._run()
        row["observed"] = 1
        self.data["assessments"][0]["residuals"].append(row.copy())
        with self.assertRaisesRegex(ValueError, "duplicate residual"):
            self._run()

    def test_retrospective_selection_must_be_inside_training_folds(self):
        self.data["assessments"][0]["selection_within_training"] = False
        with self.assertRaisesRegex(ValueError, "selection within training folds"):
            self._run()

    def test_prospective_rejects_relabelled_exposure_and_requires_review(self):
        future = {
            **self.data["assessments"][0], "id": "prospective", "kind": "prospective_validation",
            "candidate_frozen_before_assessment": True,
            "independence": "New plants in a separate trial", "evidence": ["result", "review"],
        }
        self.data["assessments"].append(future)
        with self.assertRaisesRegex(ValueError, "fresh data"):
            self._run()
        future["prior_exposure"] = False
        with self.assertRaisesRegex(ValueError, "cohort is also declared exposed"):
            self._run()
        future["cohort"] = "New trial"
        future["evidence"] = ["result"]
        with self.assertRaisesRegex(ValueError, "requires a review"):
            self._run()
        future["evidence"] = ["result", "review"]
        self._run()

    def test_pending_or_unsupported_assessments_cannot_carry_scores(self):
        self.data["assessments"][1]["metrics"].append(self.data["assessments"][0]["metrics"][0])
        with self.assertRaisesRegex(ValueError, "cannot carry results"):
            self._run()

    def test_numerical_parity_requires_separate_native_evidence(self):
        assessment = self.data["assessments"][0]
        assessment.update(kind="numerical_parity", prior_exposure=None, residuals=[])
        with self.assertRaisesRegex(ValueError, "requires a native witness"):
            self._run()
        assessment["evidence"] = ["result", "native"]
        self._run()


if __name__ == "__main__":
    unittest.main()
