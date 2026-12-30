"""Privacy checker regression tests: no real identities or external services."""
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import unittest


class Privacy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=tmp.name, GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture" + "@users.noreply.github.com")
        (self.root / ".gitignore").write_text("/private/\n.env\n")
        (self.root / "tests").mkdir()
        self.script = self.root / "tests/public_files.py"
        shutil.copyfile(Path(__file__).with_name("public_files.py"), self.script)
        self.marker = "Sample-Private-Unit"
        self.profile = self.root / "private/privacy.local.json"
        self.profile.parent.mkdir()
        self.profile.write_text(json.dumps([self.marker]))

    def git(self, *cmd):
        sp.run(["git", *cmd], cwd=self.root, env=self.env, check=True)

    def check(self, expected, *args):
        r = sp.run([sys.executable, "-B", self.script, *args], cwd=self.root,
                   env=self.env, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
        self.assertNotIn(self.marker.lower(), r.stdout.lower())
        self.assertNotIn(str(self.root), r.stdout)
        self.assertEqual(expected, r.returncode, r.stdout)
        return r.stdout

    def test_index_and_worktree_are_independent(self):
        self.check(2, "--staged")
        f = self.root / "example.md"
        f.write_text(self.marker)
        self.git("add", "example.md")
        f.write_text("clean")
        self.check(0, "--identity", "--require-local")
        self.check(1, "--staged")
        self.git("add", "example.md")
        f.write_text(self.marker.lower())
        self.check(0, "--staged")
        self.check(1)
        f.unlink()
        self.check(0)

    def test_hidden_filename_and_encoded_marker(self):
        f = self.root / ("." + self.marker)
        f.touch()
        self.check(1)
        f.unlink()
        (self.root / "note").write_text(self.marker.replace("-", "%2D"))
        self.check(1)

    def test_contact_not_logged(self):
        mail = "sample" + "@example.invalid"
        (self.root / "note").write_text(mail)
        self.assertNotIn(mail, self.check(1))

    def test_profile_and_identity(self):
        self.profile.unlink()
        self.check(0)
        self.check(2, "--require-local")
        self.profile.write_text("not json")
        self.check(2)
        self.profile.write_text(json.dumps([self.marker]))
        self.git("config", "user.email", "fixture" + "@example.invalid")
        self.check(1, "--identity")

    def test_ignored_and_unsafe(self):
        (self.root / ".env").write_text(self.marker)
        self.check(0)
        self.git("add", "-f", ".env")
        self.check(1, "--staged")
        self.check(1)

    def test_dev_tooling_stays_out(self):
        rule = self.root / ".trae/rules/sdlc-core.md"
        rule.parent.mkdir(parents=True)
        rule.write_text("rule")
        self.assertIn("dev-tooling", self.check(1))
        (self.root / ".gitignore").write_text("/private/\n/.trae/rules/sdlc-core.md\n")
        self.check(0)
        self.git("add", "-f", ".trae/rules/sdlc-core.md")
        self.assertIn("dev-tooling", self.check(1, "--staged"))
        self.git("rm", "-q", "--cached", ".trae/rules/sdlc-core.md")
        self.check(0)
        (self.root / "AGENTS.md").write_text("<!-- ai-sdlc-" + "toolkit:start -->\n")
        self.assertIn("dev-tooling", self.check(1))

    def test_identity_override(self):
        self.git("config", "user.email", "fixture" + "@example.invalid")
        self.env["GIT_AUTHOR_EMAIL"] = self.env["GIT_COMMITTER_EMAIL"] = (
            "sample" + "@users.noreply.github.com")
        self.assertIn("user.email", self.check(1, "--identity"))

    def test_forced_profile_not_printed(self):
        self.git("add", "-f", "private/privacy.local.json")
        self.check(2, "--staged")

    def test_index_checkout_must_match_blob(self):
        (self.root / ".gitattributes").write_text("sample text eol=crlf\n")
        (self.root / "sample").write_bytes(b"line\n")
        self.git("add", ".gitattributes", "sample")
        self.check(2, "--staged")

    def test_binary_and_symlink(self):
        f = self.root / "note"
        f.write_bytes(b"a\0b")
        self.check(1)
        f.unlink()
        f.symlink_to(self.profile)
        self.check(1)
        self.git("add", "note")
        self.check(1, "--staged")

    def test_missing_mcp_is_not_success(self):
        (self.root / ".archcore").mkdir()
        (self.root / ".archcore/settings.json").write_text("{}")
        bindir = self.root / "private/bin"
        bindir.mkdir()
        (bindir / "git").symlink_to(shutil.which("git"))
        self.env["PATH"] = str(bindir)
        self.check(2)

    def test_generated_files(self):
        cli = self.root / "mkit"
        cli.write_text("#!/bin/sh\nif [ \"$1\" = init ]; then echo \"authority: $4\" > \"$2/mkit.yaml\"; "
                       "else mkdir -p .trae/agents; echo " + self.marker +
                       " > .trae/agents/role.md; fi\n")
        cli.chmod(0o755)
        self.git("add", "mkit")
        cli.write_text("#!/bin/sh\nexit 9\n")
        self.check(2, "--instances")
        report = self.check(1, "--staged", "--instances")
        for mode in ("standalone", "enterprise"):
            self.assertIn(mode + " #", report)


if __name__ == "__main__":
    unittest.main()
