"""Exercise deterministic report custody and no-clobber publication."""

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO, TextIOWrapper
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from .__main__ import compare, main, publish
from .evidence import REFERENCE, digest, local_name, parse_json, read, verify_group
from .render import budget_table, plot, table


class PublicationTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.work = Path(area.name).resolve()
        self.report = self.work / "report.html"
        self.payload = b"<!doctype html>\n"

    def test_exact_bytes_and_read_only_verification(self):
        publish(self.report, self.payload)
        before = self.report.stat()
        compare(self.report, self.payload)
        with self.assertRaises(ValueError):
            compare(self.report, b"other")
        self.assertEqual(self.report.read_bytes(), self.payload)
        self.assertEqual(self.report.stat().st_mtime_ns, before.st_mtime_ns)
        self.assertEqual(list(self.work.iterdir()), [self.report])

    def test_no_clobber_existing_file_or_directory(self):
        self.report.write_bytes(b"prior report")
        with self.assertRaises(FileExistsError):
            publish(self.report, self.payload)
        self.assertEqual(self.report.read_bytes(), b"prior report")
        destination = self.work / "directory"
        destination.mkdir()
        marker = destination / "marker.txt"
        marker.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            publish(destination, self.payload)
        self.assertEqual(list(destination.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"keep")

    def test_competing_publication_preserves_winner(self):
        def competitor(source, destination):
            self.assertEqual(Path(source).read_bytes(), self.payload)
            Path(destination).write_bytes(b"other publisher")
            raise FileExistsError(destination)

        with patch("os.link", side_effect=competitor), self.assertRaises(FileExistsError):
            publish(self.report, self.payload)
        self.assertEqual(self.report.read_bytes(), b"other publisher")
        self.assertEqual(list(self.work.iterdir()), [self.report])

    def test_publication_error_cleans_staging_and_keeps_destination_absent(self):
        with patch("os.link", side_effect=PermissionError("injected")), self.assertRaises(PermissionError):
            publish(self.report, self.payload)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_release_requires_frozen_evidence_before_publishing(self):
        error = StringIO()
        with patch("research.wave4.derived_fruit.report.__main__.load_release",
                   side_effect=ValueError("native acceptance is pending")), redirect_stderr(error):
            self.assertEqual(main(["--output", str(self.report)]), 2)
        self.assertIn("native acceptance is pending", error.getvalue())
        self.assertEqual(list(self.work.iterdir()), [])

    def test_unicode_paths_under_strict_legacy_console_encoding(self):
        root = self.work / "gyümölcs-ő"
        root.mkdir()
        report = root / "report.html"
        module = "research.wave4.derived_fruit.report.__main__"
        with (
            TextIOWrapper(BytesIO(), encoding="cp1252", errors="strict", write_through=True) as out,
            TextIOWrapper(BytesIO(), encoding="cp1252", errors="strict", write_through=True) as error,
            redirect_stdout(out),
            redirect_stderr(error),
            patch(module + ".load_reference", return_value=(None, None, None)),
            patch(module + ".render", return_value=self.payload),
        ):
            self.assertEqual(main(["--reference-preview", str(report)]), 0)
            self.assertEqual(main(["--check-reference-preview", str(report)]), 0)
            self.assertEqual(main(["--reference-preview", str(report)]), 2)
            self.assertIn(b"Published ", out.buffer.getvalue())
            self.assertIn(b"Verified ", out.buffer.getvalue())
            self.assertIn(b"\\u0151", out.buffer.getvalue())
            self.assertIn(b"Destination already exists:", error.buffer.getvalue())
            self.assertIn(b"\\u0151", error.buffer.getvalue())
        self.assertEqual(report.read_bytes(), self.payload)

    def test_requires_existing_parent_and_forbids_parent_traversal(self):
        child = self.work / "absent"
        with self.assertRaises(FileNotFoundError):
            publish(child / "report.html", self.payload)
        child.mkdir()
        with self.assertRaises(ValueError):
            publish(child / ".." / self.report.name, self.payload)
        self.assertEqual(list(self.work.iterdir()), [child])

    def test_symlink_ancestor_and_dangling_destination_are_preserved(self):
        actual = self.work / "actual"
        actual.mkdir()
        alias = self.work / "alias"
        try:
            alias.symlink_to(actual, target_is_directory=True)
            self.report.symlink_to(actual / "absent.html")
        except OSError as error:
            self.skipTest(f"Local symlink creation unavailable: {error}")
        with self.assertRaises(OSError):
            publish(alias / self.report.name, self.payload)
        with self.assertRaises(FileExistsError):
            publish(self.report, self.payload)
        self.assertTrue(alias.is_symlink())
        self.assertTrue(self.report.is_symlink())
        self.assertEqual(list(actual.iterdir()), [])

    def test_windows_reparse_ancestor_is_rejected(self):
        from types import SimpleNamespace

        actual = self.work / "actual"
        actual.mkdir()
        original = Path.lstat

        def lstat(path):
            if path == actual:
                return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return original(path)

        with patch.object(Path, "lstat", lstat), self.assertRaisesRegex(OSError, "reparse point"):
            publish(actual / "report.html", self.payload)
        self.assertEqual(list(actual.iterdir()), [])

    @unittest.skipUnless(os.name == "nt", "Windows junction semantics")
    def test_windows_junction_preserves_target_and_link(self):
        actual = self.work / "actual"
        actual.mkdir()
        alias = self.work / "junction"
        env = dict(os.environ, DERIVED_FRUIT_TEST_ALIAS=str(alias), DERIVED_FRUIT_TEST_TARGET=str(actual))
        subprocess.run(
            ("powershell", "-NoProfile", "-NonInteractive", "-Command",
             "New-Item -ItemType Junction -Path $env:DERIVED_FRUIT_TEST_ALIAS -Target "
             "$env:DERIVED_FRUIT_TEST_TARGET -ErrorAction Stop | Out-Null"),
            env=env, check=True, capture_output=True,
        )
        self.addCleanup(alias.rmdir)
        with self.assertRaisesRegex(OSError, "reparse point"):
            publish(alias / self.report.name, self.payload)
        self.assertTrue(alias.exists())
        self.assertEqual(list(actual.iterdir()), [])

    @unittest.skipUnless(os.name == "nt", "Windows path aliases")
    def test_windows_aliases_are_rejected_before_publication(self):
        for name in ("report.html.", "report.html ", "report.html:preview", "NUL"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "alias or reserved"):
                publish(self.work / name, self.payload)
        self.assertEqual(list(self.work.iterdir()), [])


class EvidenceTests(unittest.TestCase):
    def test_paths_stay_repository_relative(self):
        for path in ("../manifest.json", "sub/../manifest.json", "/manifest.json", "C:/manifest.json",
                     "sub//manifest.json", "sub/./manifest.json", ".", "file:stream", "sub\\manifest.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                local_name(path)

    def test_json_duplicate_keys_and_invalid_constants_are_rejected(self):
        for payload in (b'{"key":1,"key":2}', b'{"value":NaN}', b'{"value":Infinity}', b'{"value":1e309}'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                parse_json(payload)

    def test_hash_cannot_substitute_for_exact_git_bytes(self):
        blob = b"reviewed artifact"
        name = "evidence.json"
        group = {"revision": "a" * 40, "sha256": {name: digest(blob)}}
        module = "research.wave4.derived_fruit.report.evidence"
        with patch(module + ".git", return_value=blob), patch(module + ".read", return_value=blob):
            verify_group(group)
        changed = b"another artifact"
        group["sha256"][name] = digest(changed)
        with patch(module + ".git", return_value=blob), patch(module + ".read", return_value=changed):
            with self.assertRaisesRegex(ValueError, "differ from the frozen pin"):
                verify_group(group)

    def test_historical_shared_build_pin_uses_git_blob(self):
        blob = b"tested CMake registration"
        path = "tests/CMakeLists.txt"
        group = {"revision": "a" * 40, "sha256": {path: digest(blob)}}
        module = "research.wave4.derived_fruit.report.evidence"
        with patch(module + ".git", return_value=blob), patch(module + ".read") as read:
            verify_group(group, historical=(path,))
            read.assert_not_called()
            group["sha256"][path] = digest(b"changed")
            with self.assertRaisesRegex(ValueError, "differ from the frozen pin"):
                verify_group(group, historical=(path,))

    def test_short_revision_and_missing_required_path_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "full Git commit"):
            verify_group({"revision": "abc123", "sha256": {"evidence.json": "digest"}})
        with patch("research.wave4.derived_fruit.report.evidence.git"):
            with self.assertRaisesRegex(ValueError, "Incomplete evidence"):
                verify_group({"revision": "a" * 40, "sha256": {"evidence.json": "digest"}}, ("other.json",))

    def test_html_escapes_payload_and_plot_retains_points_with_shared_times(self):
        self.assertIn("&lt;script&gt;", table(("Name",), [("<script>",)]))
        rows = [{"time_min": 1, "stock": 0.1}, {"time_min": 1, "stock": 0.2}]
        svg = plot(rows, "<stock>", ("Stock",), ("stock",))
        self.assertIn("&lt;stock&gt;", svg)
        self.assertEqual(svg.count("<circle"), 2)

    def test_budget_table_presents_frozen_dry_and_fresh_mass_separately(self):
        cases = parse_json(read(f"{REFERENCE}/verification.json"))["cases"]
        html = budget_table({"sealed_hydrolysis": cases["sealed_hydrolysis"]})
        self.assertIn("<td>Modeled dry mass (g)</td>", html)
        self.assertIn("<td>Total modeled fruit mass (g)</td>", html)
        self.assertIn("<td>Retained carbon (µmol C)</td>", html)
        self.assertIn("<td>Free water (g)</td>", html)


if __name__ == "__main__":
    unittest.main()
