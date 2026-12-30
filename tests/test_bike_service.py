#!/usr/bin/env python3
"""Вымышленный велосервис: Kit отдельно и, если рядом есть Enterprise Kit, обмен с ним."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MKIT = ROOT / "mkit"
SCENARIO = Path(os.environ.get("EKIT_HOME", ROOT.parent / "ai-enterprise-kit")) / "tests/bike_service.py"


def run(cwd, *args):
    env = {k: v for k, v in os.environ.items() if k != "MKIT_INSTANCE"}
    return subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True,
                          capture_output=True, text=True).stdout


class BikeService(unittest.TestCase):
    def test_standalone(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "Вело сервис"
            self.assertIn("product-intake", run(tmp, MKIT, "init", project, "--name", "Велосервис"))
            run(project, MKIT, "new-product", "tune-up", "--title", "Сезонное обслуживание")
            for path in (project / "products/tune-up").rglob("*.md"):
                self.assertNotIn("<slug>", path.read_text(), path.name)
            (project / "inbox/approvals/2026-12-30-post-tune-up.md").write_text(
                "---\ntype: post\nproduct: tune-up\nstatus: pending\n---\n")
            status = run(project, MKIT, "status")
            self.assertIn("ждут 1", status)
            self.assertNotIn("перепроверить", status)
            run(project, MKIT, "context")

    def test_voice_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            for niche, expected in (("none", False), ("wellness", True)):
                project = Path(tmp) / niche
                run(tmp, MKIT, "init", project, "--niche", niche)
                voice = (project / "business/brand/voice.md").read_text().lower()
                self.assertEqual("чакры" in voice or "осознанн" in voice, expected, niche)

    @unittest.skipUnless(SCENARIO.is_file(), "Рядом нет AI Enterprise Kit со сценарием велосервиса")
    def test_exchange(self):
        result = subprocess.run([sys.executable, "-B", str(SCENARIO), str(MKIT)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
