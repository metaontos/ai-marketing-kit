"""Black-box tests of mkit install-skills. A local Git repository replaces the network source."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_mkit_init import CLI, snapshot

VERSION = ".agents/marketingskills.version"
LICENSE = ".agents/licenses/marketingskills/LICENSE"


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "MKIT_"))}
        self.env.update(HOME=str(self.root), GIT_CONFIG_NOSYSTEM="1")
        self.src = self.root / "source"
        self.git("init", "-q", str(self.src), cwd=self.root)
        self.write("LICENSE", "MIT fixture\n")
        for s in ("alpha", "beta", "gamma"):
            self.write(f"skills/{s}/SKILL.md", s + " v1\n")
        self.write("skills/alpha/run.sh", "#!/bin/sh\n")
        (self.src / "skills/alpha/run.sh").chmod(0o755)
        self.v1 = self.commit()
        self.app = self.root / "shop"
        (self.app / ".agents/skills/own").mkdir(parents=True)
        (self.app / ".agents/skills/own/SKILL.md").write_text("my skill")
        (self.app / "agents").mkdir()
        (self.app / "mkit.yaml").write_text("authority: standalone\n")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@localhost", *args],
                              cwd=cwd or self.src, env=self.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, name, text):
        p = self.src / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def release(self):
        self.write("skills/alpha/SKILL.md", "alpha v2\n")
        self.write("skills/beta/SKILL.md", "beta v2\n")
        self.write("LICENSE", "MIT fixture, new year\n")
        return self.commit()

    def run_cli(self, rev, *args, command="install-skills", skills="alpha beta gamma"):
        values = {"MS_REPO": self.src.as_uri(), "MS_REV": rev, "MS_TAG": "test", "MS_SKILLS": skills}
        lines = [next((f'{k}="{v}"' for k, v in values.items() if line.startswith(k + "=")), line)
                 for line in CLI.read_text().splitlines()]
        cli = self.root / "mkit"
        cli.write_text("\n".join(lines) + "\n")
        cli.chmod(0o755)
        return subprocess.run([str(cli), command, *args], cwd=self.app, env=self.env,
                              capture_output=True, text=True)

    def ok(self, *args, **kw):
        r = self.run_cli(*args, **kw)
        self.assertEqual(0, r.returncode, r.stdout + r.stderr)
        self.assertFalse((self.app / ".agents/.mkit-install-skills").exists())
        return r.stdout

    def refuse(self, *args, **kw):
        before = snapshot(self.app)
        r = self.run_cli(*args, **kw)
        self.assertNotEqual(0, r.returncode, r.stdout)
        self.assertEqual(before, snapshot(self.app))
        return r.stdout + r.stderr

    def text(self, name):
        return (self.app / name).read_text()

    def test_install_pinned_and_repeat(self):
        self.release()  # The newer branch head must not be installed.
        self.ok(self.v1)
        self.assertEqual("alpha v1\n", self.text(".agents/skills/alpha/SKILL.md"))
        self.assertTrue(os.access(self.app / ".agents/skills/alpha/run.sh", os.X_OK))
        self.assertEqual("my skill", self.text(".agents/skills/own/SKILL.md"))
        self.assertEqual("MIT fixture\n", self.text(LICENSE))
        self.assertIn("commit: " + self.v1, self.text(VERSION))
        (self.app / ".agents/skills/alpha/.DS_Store").write_bytes(b"\0")
        before = snapshot(self.app)
        self.ok(self.v1)
        self.assertEqual(before, snapshot(self.app))

    def test_update_from_legacy_record(self):
        self.ok(self.v1)
        (self.app / VERSION).write_text(f"repo: {self.src.as_uri()}\ncommit: {self.v1}\ninstalled: 2026-01-01\n")
        shutil.rmtree(self.app / ".agents/licenses")
        self.ok(self.release())
        self.assertEqual("beta v2\n", self.text(".agents/skills/beta/SKILL.md"))
        self.assertEqual("MIT fixture, new year\n", self.text(LICENSE))

    def test_local_changes(self):
        self.ok(self.v1)
        v2 = self.release()
        for change in ("edit", "add", "delete", "chmod"):
            with self.subTest(change=change):
                skill = self.app / ".agents/skills/alpha"
                saved = self.root / "saved"
                shutil.copytree(skill, saved)
                if change == "edit":
                    (skill / "SKILL.md").write_text("mine")
                elif change == "add":
                    (skill / "note.md").write_text("mine")
                elif change == "delete":
                    (skill / "run.sh").unlink()
                else:
                    (skill / "run.sh").chmod(0o644)
                self.assertIn("alpha", self.refuse(v2))
                shutil.rmtree(skill)
                saved.rename(skill)
        (self.app / ".agents/skills/alpha/SKILL.md").write_text("mine")
        self.ok(v2, "--keep-local")
        self.assertEqual("mine", self.text(".agents/skills/alpha/SKILL.md"))
        self.assertEqual("beta v2\n", self.text(".agents/skills/beta/SKILL.md"))
        self.assertIn("kept-local: alpha\n", self.text(VERSION))
        self.refuse(v2)

    def test_unknown_folder_file_and_link(self):
        skills = self.app / ".agents/skills"
        (skills / "alpha").mkdir()
        (skills / "alpha/SKILL.md").write_text("unrelated")
        self.refuse(self.v1)
        shutil.rmtree(skills / "alpha")
        (skills / "alpha").write_text("file")
        self.refuse(self.v1)
        (skills / "alpha").unlink()
        (skills / "alpha").symlink_to("own")
        self.refuse(self.v1)
        (skills / "alpha").unlink()
        skills.rename(self.root / "elsewhere")
        skills.symlink_to(self.root / "elsewhere")
        self.refuse(self.v1)

    def test_changed_license(self):
        self.ok(self.v1)
        (self.app / LICENSE).write_text("mine")
        self.refuse(self.v1, "--keep-local")

    def test_bad_source(self):
        self.refuse("0" * 40)
        self.refuse(self.v1, skills="alpha absent")
        (self.src / "skills/beta/link").symlink_to("/etc/hosts")
        self.refuse(self.commit())
        (self.src / "skills/beta/link").unlink()
        (self.src / "LICENSE").unlink()
        self.refuse(self.commit())

    def test_dry_run_and_arguments(self):
        before = snapshot(self.app)
        self.assertIn("Новых: 3", self.ok(self.v1, "--dry-run"))
        self.assertEqual(before, snapshot(self.app))
        self.refuse(self.v1, "--force")

    def test_active_or_interrupted_install(self):
        (self.app / ".agents/.mkit-install-skills/old").mkdir(parents=True)
        self.refuse(self.v1)

    def test_rollback(self):
        self.ok(self.v1)
        shutil.rmtree(self.app / ".agents/skills/gamma")
        v2 = self.release()
        real = shutil.which("mv")
        tools = self.root / "bin"
        tools.mkdir()
        shim = tools / "mv"
        self.env["PATH"] = str(tools) + os.pathsep + self.env["PATH"]
        # Fail once at each move that touches the project, then allow the rollback.
        for target in ("old/alpha", "skills/alpha", "old/beta", "skills/beta", "skills/gamma",
                       "marketingskills.version"):
            with self.subTest(target=target):
                flag = self.root / "failed"
                flag.unlink(missing_ok=True)
                shim.write_text(f'#!/bin/sh\ncase "$2" in *.agents*/{target}) '
                                f'if [ ! -e "{flag}" ]; then : > "{flag}"; exit 1; fi;; esac\n'
                                f'exec "{real}" "$@"\n')
                shim.chmod(0o755)
                self.refuse(v2)
                self.assertTrue(flag.exists())

    def test_sync_keeps_license(self):
        self.ok(self.v1)
        for runtime in ("trae", "opencode", "claude"):
            self.ok(self.v1, runtime, command="sync")
            self.assertEqual("MIT fixture\n", self.text(LICENSE))


if __name__ == "__main__":
    unittest.main()
