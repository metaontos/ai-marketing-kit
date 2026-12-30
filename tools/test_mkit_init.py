"""Black-box tests of mkit init. All project files live in temporary folders."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "mkit"


def snapshot(root):
    result = {}
    for p in root.rglob("*"):
        value = (os.readlink(p) if p.is_symlink() else
                 hashlib.sha256(p.read_bytes()).digest() if p.is_file() else None)
        result[p.relative_to(root)] = (p.lstat().st_mode, value)
    return result


class InitTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("GIT_", "MKIT_"))}
        self.env.update(HOME=tmp.name, GIT_CONFIG_NOSYSTEM="1")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True)

    def run_init(self, path, *args):
        return subprocess.run([str(CLI), "init", path, *args], cwd=self.root,
                              env=self.env, capture_output=True, text=True)

    def refuse(self, path, *args):
        before = snapshot(self.root)
        result = self.run_init(path, *args)
        self.assertNotEqual(result.returncode, 0, "unexpected success")
        self.assertTrue(result.stderr)
        self.assertEqual(before, snapshot(self.root))

    def test_user_files(self):
        for mode in ("standalone", "enterprise"):
            for name in ("agents/cmo.md", ".env", "notes", ".git", ".mkit-init.lock"):
                with self.subTest(mode=mode, name=name):
                    folder = self.root / (mode + name.replace("/", "-"))
                    f = folder / name
                    f.parent.mkdir(parents=True)
                    f.write_text("keep me")
                    self.refuse(folder, "--authority", mode)

    def test_default_hidden_and_empty_subfolder(self):
        (self.root / "hidden").mkdir()
        (self.root / "hidden/.local").touch()
        (self.root / "nested/empty").mkdir(parents=True)
        self.refuse("hidden")
        self.refuse("nested")

    def test_index_without_working_files(self):
        self.git("init", "-q", "repo")
        staged = self.root / "repo/AGENTS.md"
        staged.write_text("staged")
        self.git("-C", "repo", "add", "AGENTS.md")
        staged.unlink()
        self.refuse("repo")

    def test_paths(self):
        (self.root / "empty").mkdir()
        (self.root / "alias").symlink_to("empty")
        (self.root / "broken").symlink_to("absent")
        (self.root / "file").touch()
        for path in ("alias", "alias/", "broken", "file", ""):
            with self.subTest(path=path):
                self.refuse(path)

    def test_git_history_without_files(self):
        self.git("init", "-q", "history")
        self.git("-C", "history", "-c", "user.name=test", "-c", "user.email=test@localhost",
                 "commit", "-qm", "empty fixture", "--allow-empty")
        self.refuse("history", "--authority", "enterprise")

    def test_parallel_init(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(self.run_init, ["shared", "shared"]))
        self.assertEqual(sum(r.returncode == 0 for r in results), 1)
        self.assertTrue((self.root / "shared/mkit.yaml").is_file())
        self.assertFalse((self.root / "shared/.mkit-init.lock").exists())

    def test_external_index(self):
        self.env["GIT_INDEX_FILE"] = str(self.root / "another-index")
        self.refuse("new")

    def test_valid_and_repeat(self):
        for mode in ("standalone", "enterprise"):
            for case in ("new", "empty", "git"):
                with self.subTest(mode=mode, case=case):
                    d = self.root / (mode + " " + case)
                    if case == "git":
                        self.git("init", "-q", str(d))
                        before = snapshot(d / ".git")
                    if case == "empty":
                        d.mkdir()
                    result = self.run_init(d, "--authority", mode)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("authority: " + mode, (d / "mkit.yaml").read_text())
                    self.assertTrue((d / "agents/cmo.md").is_file())
                    self.assertFalse((d / ".mkit-init.lock").exists())
                    if case == "git":
                        self.assertEqual(before, snapshot(d / ".git"))
                    self.refuse(d, "--authority", mode)

    def test_license_notices(self):
        folder = ".agents/licenses/ai-marketing-kit"
        for mode in ("standalone", "enterprise"):
            with self.subTest(mode=mode):
                d = self.root / mode
                r = self.run_init(d, "--authority", mode, "--market", "ru", "--niche", "wellness")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(folder, r.stdout)
                self.assertEqual((CLI.parent / "LICENSE").read_bytes(), (d / folder / "LICENSE").read_bytes())
                source = (CLI.parent / "NOTICE").read_text()
                notice = (d / folder / "NOTICE").read_text()
                self.assertTrue(notice.startswith(source))
                self.assertIn("Copyright (c) 2025 Michael Sitarzewski", notice)
                self.assertIn("Permission is hereby granted, free of charge", notice)
                version = re.search(r'^KIT_VERSION="(.+)"$', CLI.read_text(), re.M)[1]
                self.assertRegex(notice[len(source):],
                                 r"\A\nLICENSE and this NOTICE were copied from AI Marketing Kit "
                                 + re.escape(version) + r" by mkit init on \d{4}-\d\d-\d\d"
                                 r" and apply to Kit materials only\.\n\Z")
                self.assertNotIn("{{", (d / folder / "README.md").read_text())
                self.assertFalse((d / "LICENSE").exists(), "business content must not look licensed")
                tracked = subprocess.run(["git", "-C", str(d), "ls-files", folder], env=self.env,
                                         check=True, capture_output=True, text=True).stdout.split()
                self.assertEqual(3, len(tracked))
                before = snapshot(d / folder)
                for runtime in ("trae", "opencode", "claude"):
                    subprocess.run([str(CLI), "sync", runtime], cwd=d, env=self.env,
                                   check=True, capture_output=True)
                self.assertEqual(before, snapshot(d / folder))

    def test_incomplete_kit(self):
        kit = self.root / "kit"
        for name in ("core", "packs", "docs"):
            shutil.copytree(CLI.parent / name, kit / name)
        for name in ("mkit", "METHODOLOGY.md", "LICENSE", "NOTICE"):
            shutil.copy2(CLI.parent / name, kit / name)
        for name in ("LICENSE", "NOTICE"):
            with self.subTest(name=name):
                text = (kit / name).read_bytes()
                (kit / name).unlink()
                before = snapshot(self.root)
                r = subprocess.run([str(kit / "mkit"), "init", "new"], cwd=self.root,
                                   env=self.env, capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(name, r.stderr)
                self.assertEqual(before, snapshot(self.root))
                (kit / name).write_bytes(text)


if __name__ == "__main__":
    unittest.main()
