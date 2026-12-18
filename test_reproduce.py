import gzip
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import reproduce


class ReproductionTests(unittest.TestCase):
    def test_gzip_metadata_ignored_but_data_changes_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / name for name in ("a.gz", "b.gz"))
            a.write_bytes(gzip.compress(b"one\n", mtime=1))
            b.write_bytes(gzip.compress(b"one\n", mtime=2))
            matches = {}
            reproduce.compare(a, b, "trials", matches)
            self.assertIn("trials", matches)
            b.write_bytes(gzip.compress(b"two\n", mtime=1))
            with self.assertRaisesRegex(ValueError, "trials differs"):
                reproduce.compare(a, b, "trials", {})

    def test_existing_output_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "report.json"
            old.write_text("original")
            run = subprocess.run([sys.executable, str(reproduce.ROOT/"reproduce.py"), "--out", tmp],
                                 capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("Output exists", run.stderr)
            self.assertEqual(old.read_text(), "original")

    def test_stage_error_reports_failure(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(reproduce, "revision", return_value={}), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1)), \
                patch("sys.stdout"), patch("sys.stderr"):
            self.assertEqual(reproduce.execute(Path(tmp), False), 1)
            report = json.loads((Path(tmp)/"report.json").read_text())
            self.assertEqual(report["status"], "fail")
            self.assertEqual(report["regenerated_grids"], [])
