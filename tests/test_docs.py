#!/usr/bin/env python3
"""Публичные документы: ссылки, команды быстрого старта, пути в созданном проекте."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FENCE = re.compile(r"^(```|~~~)(\w*)\n(.*?)^\1\s*$", re.S | re.M)


def files():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT,
                         check=True, capture_output=True, text=True).stdout
    return sorted({name for name in out.split("\0") if name and (ROOT / name).is_file()})


def anchors(path):
    found = set()
    for title in re.findall(r"^#+ (.+)$", FENCE.sub("", path.read_text()), re.M):
        title = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", title).strip().lower()
        found.add(re.sub(r"[^\w\- ]", "", title).replace(" ", "-"))
    return found


class Docs(unittest.TestCase):
    def test_links(self):
        for name in files():
            if not name.endswith(".md") or name.startswith(".archcore/"):
                continue
            path = ROOT / name
            for link in re.findall(r"\]\(([^)\s]+)\)", FENCE.sub("", path.read_text())):
                if re.match(r"[a-z]+:", link):
                    continue
                target, _, anchor = link.partition("#")
                target = (path.parent / target) if target else path
                with self.subTest(file=name, link=link):
                    self.assertTrue(target.exists())
                    if anchor:
                        self.assertIn(anchor, anchors(target))

    def test_quick_start(self):
        """На macOS дополнительно проверяется системный Bash 3.2."""
        for shell in dict.fromkeys((shutil.which("bash"), "/bin/bash")):
            if shell and Path(shell).exists():
                with self.subTest(shell=shell):
                    self.quick_start(shell)

    def quick_start(self, shell):
        section = (ROOT / "README.md").read_text().split("\n## Быстрый старт\n")[1].split("\n## Свой проект\n")
        start = [code for _, lang, code in FENCE.findall(section[0]) if lang == "sh"]
        self.assertEqual(3, len(start))
        self.assertIn("git clone", start[0])
        own = [code for _, lang, code in FENCE.findall(section[1]) if lang == "sh"][0]
        with tempfile.TemporaryDirectory() as tmp:
            kit = Path(tmp) / "ai-marketing-kit"
            for name in files():
                (kit / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / name, kit / name)
            env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "MKIT_"))}
            (Path(tmp) / "bin").mkdir()
            (Path(tmp) / "bin/bash").symlink_to(shell)
            env["PATH"] = f"{tmp}/bin{os.pathsep}{env['PATH']}"
            first = "\n".join(line for line in start[0].splitlines() if line.startswith("./mkit"))

            def run(code, cwd):
                r = subprocess.run([shell, "-ec", code], cwd=cwd, env=env, capture_output=True, text=True)
                self.assertEqual(0, r.returncode, r.stdout + r.stderr)
                return r.stdout

            out = run("\n".join([first, *start[1:]]), kit)
            self.assertIn("Очередь одобрений: ждут 1", out)
            project = Path(tmp) / "workshop-marketing"
            self.assertEqual(8, len(list((project / ".trae/agents").glob("*.md"))))
            card = next((project / "inbox/approvals").glob("2027-*.md"))
            card.write_text(card.read_text().replace("status: pending", "status: approved", 1))
            self.assertIn("ждут 0, одобрено 1", run("../ai-marketing-kit/mkit status", project))
            run(own, kit)
            self.assertTrue((Path(tmp) / "my-marketing/mkit.yaml").is_file())

    def test_project_paths(self):
        """Инструкции созданного проекта не ссылаются на папки, которые есть только в Kit."""
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ("standalone", "enterprise"):
                project = Path(tmp) / mode
                subprocess.run([str(ROOT / "mkit"), "init", str(project), "--authority", mode],
                               check=True, capture_output=True)
                for path in project.rglob("*.md"):
                    name = path.relative_to(project).as_posix()
                    if name.startswith((".git/", "docs/", ".agents/licenses/")) or name.endswith("CHANGELOG.md"):
                        continue
                    with self.subTest(mode=mode, file=name):
                        text = path.read_text()
                        self.assertNotRegex(text, r"\bcore/(agents|policies|playbooks|skills|templates)/")
                        if mode == "standalone":
                            self.assertNotIn("./mkit ", text)


if __name__ == "__main__":
    unittest.main()
