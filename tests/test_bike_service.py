#!/usr/bin/env python3
"""Вымышленный велосервис: Kit отдельно и, если рядом есть Enterprise Kit, обмен с ним."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MKIT = ROOT / "mkit"
SCENARIO = Path(os.environ.get("EKIT_HOME", ROOT.parent / "ai-enterprise-kit")) / "tests/bike_service.py"

STEP = "Следующий шаг: "

# Двойник протокола обмена: позволяет проверить шаг владельца без AI Enterprise Kit.
STUB = '''"""Двойник протокола обмена для проверки mkit status без AI Enterprise Kit."""
import json
from pathlib import Path


def channel(root, enterprise):
    return Path(root) / "integrations" / ("enterprise" if enterprise else "marketing")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def contract_key(body):
    return body.get("product_slug") or "business"
'''


def run(cwd, *args):
    env = {k: v for k, v in os.environ.items() if k != "MKIT_INSTANCE"}
    return subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True,
                          capture_output=True, text=True).stdout


def run_full(cwd, *args):
    env = {k: v for k, v in os.environ.items() if k != "MKIT_INSTANCE"}
    return subprocess.run([str(x) for x in args], cwd=cwd, env=env,
                          capture_output=True, text=True)


def step_of(out):
    """Строка шага одна и стоит последней; возвращает текст после префикса."""
    steps = [line for line in out.splitlines() if line.startswith(STEP)]
    assert len(steps) == 1, out
    last = [line for line in out.splitlines() if line.strip()][-1]
    assert last == steps[0], out
    return steps[0][len(STEP):]


def new_instance(tmp, authority="standalone"):
    project = Path(tmp) / "proj"
    args = [MKIT, "init", project, "--name", "Тест"]
    if authority != "standalone":
        args += ["--authority", authority]
    run(tmp, *args)
    return project


def fill_business(project):
    for path in (project / "business").rglob("*.md"):
        path.write_text("заполнено\n")


def task(project, tid, status="todo", **fields):
    body = "".join(f"{key}: {value}\n" for key, value in fields.items())
    (project / "tasks" / (tid + ".md")).write_text(f"---\nstatus: {status}\n{body}---\n")


def card(project, name, status=None, **fields):
    lines = "".join(f"{key}: {value}\n" for key, value in fields.items())
    head = "" if status is None else f"status: {status}\n"
    (project / "inbox/approvals" / (name + ".md")).write_text(
        f"---\ntype: post\n{lines}{head}---\n")


def connect_stub(tmp, project, source="$STUB"):
    kit = Path(tmp) / "stub-kit"
    (kit / "core").mkdir(parents=True)
    (kit / "core/exchange.py").write_text(STUB if source == "$STUB" else source)
    (project / "integrations/enterprise").mkdir(parents=True, exist_ok=True)
    (project / "integrations/enterprise/connection.local.json").write_text(
        json.dumps({"kit": str(kit)}))
    return kit


def snapshot(root):
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and ".git" not in path.parts:
            files[str(path.relative_to(root))] = path.read_bytes()
    return files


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
            step = step_of(status)                    # AC-1
            self.assertIn("inbox/approvals/", step)   # AC-2, правило 6
            self.assertIn("1", step)
            run(project, MKIT, "context")

    def test_voice_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            for niche, expected in (("none", False), ("wellness", True)):
                project = Path(tmp) / niche
                run(tmp, MKIT, "init", project, "--niche", niche)
                voice = (project / "business/brand/voice.md").read_text().lower()
                self.assertEqual("чакры" in voice or "осознанн" in voice, expected, niche)

    def test_step_is_single_last_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp)
            out = run(project, MKIT, "status")
            self.assertEqual(1, sum(line.startswith(STEP) for line in out.splitlines()))
            self.assertTrue(out.strip().splitlines()[-1].startswith(STEP))
            self.assertIn("Файлов business/ с незаполненными полями", out)
            self.assertIn("Очередь одобрений:", out)

    def test_first_matching_rule_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp)
            fill_business(project)
            card(project, "2026-12-30-post", status="pending")
            task(project, "2026-12-01-review", status="review")
            step = step_of(run(project, MKIT, "status"))
            self.assertIn("inbox/approvals/", step)          # AC-3, правило 6 раньше 7
            self.assertNotIn("проверке", step)

    def test_card_without_status_is_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp)
            card(project, "2026-12-30-post")                 # AC-4: поля status нет
            out = run(project, MKIT, "status")
            self.assertIn("ждут 1", out)
            step = step_of(out)
            self.assertIn("inbox/approvals/", step)
            self.assertIn("1", step)

    def test_work_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp)
            fill_business(project)
            # правило 11: первая открытая задача в напечатанном порядке
            task(project, "2026-12-01-alpha", status="todo", due="2099-12-31", priority="1")
            task(project, "2026-12-02-beta", status="todo", due="2099-12-31", priority="1")
            self.assertIn("2026-12-01-alpha", step_of(run(project, MKIT, "status")))
            # правило 10: просроченный due
            task(project, "2026-12-01-alpha", status="todo", due="2000-01-01", priority="1")
            self.assertIn("просроченные", step_of(run(project, MKIT, "status")))
            # правило 9: заблокированная задача
            task(project, "2026-12-01-alpha", status="blocked", due="2099-12-31", priority="1")
            self.assertIn("блокировку", step_of(run(project, MKIT, "status")))
            # правило 7: задача на проверке раньше заблокированной (AC-3)
            task(project, "2026-12-03-gamma", status="review", due="2099-12-31", priority="1")
            self.assertIn("проверке", step_of(run(project, MKIT, "status")))
            (project / "tasks/2026-12-03-gamma.md").unlink()
            # правило 8: одобренная карточка раньше заблокированной задачи (AC-3)
            card(project, "2026-12-30-post", status="approved")
            self.assertIn("done", step_of(run(project, MKIT, "status")))
            (project / "inbox/approvals/2026-12-30-post.md").unlink()
            self.assertIn("блокировку", step_of(run(project, MKIT, "status")))

    def test_preparation_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp)
            self.assertIn("product-intake", step_of(run(project, MKIT, "status")))  # 12
            fill_business(project)
            self.assertIn("new-product", step_of(run(project, MKIT, "status")))     # 13
            run(project, MKIT, "new-product", "tune-up", "--title", "Сезонное обслуживание")
            self.assertIn("weekly-report", step_of(run(project, MKIT, "status")))   # 14
            (project / "output/reports/2026-12-01-2026-12-14.md").write_text("# отчёт\n")
            self.assertEqual("обязательных дел нет", step_of(run(project, MKIT, "status")))  # 15

    def test_optional_fields_do_not_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp)
            (project / "business/BUSINESS.md").write_text("Миссия готова\n")
            (project / "business/channels/mcp.md").write_text("токен: <...>\n")
            task(project, "2026-12-01-alpha", status="todo", due="2099-12-31")
            step = step_of(run(project, MKIT, "status"))
            self.assertIn("2026-12-01-alpha", step)          # AC-5: правило 11, не 12

    def test_status_is_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp)
            card(project, "2026-12-30-post", status="pending")
            task(project, "2026-12-01-alpha", status="todo", due="2099-12-31")
            before = snapshot(project)
            run(project, MKIT, "status")
            self.assertEqual(before, snapshot(project))      # AC-7

    def test_enterprise_without_connection(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp, authority="enterprise")
            self.assertIn("ekit connect", step_of(run(project, MKIT, "status")))  # правило 1

    def test_enterprise_package_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp, authority="enterprise")
            connect_stub(tmp, project, source="raise SystemExit('нет связи')\n")
            res = run_full(project, MKIT, "status")
            self.assertEqual(0, res.returncode)                                   # AC-6
            self.assertIn("Не удалось проверить пакеты Enterprise Kit", res.stderr)
            self.assertIn("Очередь одобрений:", res.stdout)
            self.assertIn("Enterprise Kit", step_of(res.stdout))                  # правило 2

    def test_enterprise_delivered_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp, authority="enterprise")
            connect_stub(tmp, project)
            inbox = project / "integrations/marketing/inbox"
            inbox.mkdir(parents=True)
            (inbox / "P-test.json").write_text(json.dumps({"body": {"revision": 1}}))
            step = step_of(run(project, MKIT, "status"))
            self.assertIn("./mkit import enterprise --review", step)              # правило 3

    def test_enterprise_no_business_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp, authority="enterprise")
            connect_stub(tmp, project)
            step = step_of(run(project, MKIT, "status"))
            self.assertIn("./ekit export marketing --business", step)             # правило 4

    def test_enterprise_stale_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = new_instance(tmp, authority="enterprise")
            connect_stub(tmp, project)
            (project / "enterprise-context/business.json").write_text(
                json.dumps({"body": {"revision": 1}}))
            (project / "enterprise-context/tune-up.json").write_text(
                json.dumps({"body": {"product_slug": "tune-up", "revision": 2}}))
            card(project, "2026-12-30-stale", status="pending",
                 product="tune-up", context_package="P-old")
            step = step_of(run(project, MKIT, "status"))
            self.assertIn("перепроверьте", step)                                  # правило 5
            self.assertIn("1", step)

    @unittest.skipUnless(SCENARIO.is_file(), "Рядом нет AI Enterprise Kit со сценарием велосервиса")
    def test_exchange(self):
        result = subprocess.run([sys.executable, "-B", str(SCENARIO), str(MKIT)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
