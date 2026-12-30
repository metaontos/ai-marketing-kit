"""Local release checks. Never emit file contents, names or Git identities."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import unicodedata
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
PROFILE = "private/privacy.local.json"
ARCH = ".archcore/"
RULES = {
    "email": r"[\w.+%-]+@[\w.-]+\.[a-z]{2,}",
    "phone": r"(?<![\w.])(?:\+\d{1,3}|8)[ (.-]*\d{3}[ ).-]*\d{3}[ .-]*\d{2}[ .-]*\d{2}(?!\w)",
    "home": r"(?:/(?:Users|home|private/var/folders)/|[a-z]:[\\/]+Users[\\/])[^\s/\\]+",
    "personal-link": r"https?://(?:www\.)?(?:t\.me|vk\.com|vk\.ru|max\.ru|perplexity\.ai/(?:projects|computer))/",
    "key": r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|sk-)[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}",
    "url-auth": r"https?://[^\s/<>:@]+:[^\s/<>@]+@",
    # AI-SDLC is a local development tool with its own terms, not part of the Kit.
    "dev-tooling": r"(?:<!--|#)\s*ai-sdlc-toolkit:(?:start|end)",
}
DEV_PATHS = re.compile(r"(?:^|/)(?:ai-sdlc/|rules/(?:sdlc-(?:core|gates)|ai-sdlc\.local)\.md$|skills/egm-review/)", re.I)
PATTERNS = {label: re.compile(pattern, re.I) for label, pattern in RULES.items()}


def norm(s):
    return unicodedata.normalize("NFKC", html.unescape(unquote(s))).casefold()


def git(*args, data=None):
    return sp.check_output(["git", *args], cwd=ROOT, input=data, stderr=sp.DEVNULL, timeout=60)


def names(*args):
    return {os.fsdecode(b) for b in git("ls-files", "-z", *args).split(b"\0") if b}


def local_markers(required):
    path = ROOT / PROFILE
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError
    if not path.exists():
        if required:
            raise ValueError
        return set()
    if git("ls-files", "--", PROFILE) or not git("check-ignore", "--", PROFILE):
        raise ValueError
    values = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(values, list) or not values or not all(
            isinstance(v, str) and len(v.strip()) >= 3 for v in values):
        raise ValueError
    return {norm(v.strip()) for v in values}


class Audit:
    def __init__(self, words):
        self.words = words
        self.errors = 0

    def issue(self, scope, code, line=0):
        self.errors += 1
        print(f"{scope}: {code}" + (f", строка {line}" if line else ""))

    def scan(self, scope, text):
        for number, line in enumerate(text.splitlines(), 1):
            s = norm(line)
            for label, pattern in PATTERNS.items():
                if pattern.search(s):
                    self.issue(scope, label, number)
            if any(word in s for word in self.words):
                self.issue(scope, "local-marker", number)

    def file(self, scope, path):
        if path.is_symlink() or not path.is_file():
            self.issue(scope, "unsafe-file")
            return
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeError:
            self.issue(scope, "binary")
            return
        if "\0" in text:
            self.issue(scope, "binary")
        else:
            self.scan(scope, text)

    def identity(self):
        # A temporary environment override can hide a private address in Git config.
        for key in ("user.email", "user.name"):
            try:
                value = git("config", "--get", key).decode().strip()
            except sp.CalledProcessError:
                value = ""
            if key == "user.email":
                if not re.fullmatch(r"[^@\s]+@users\.noreply\.github\.com", value, re.I):
                    self.issue(key, "требуется GitHub noreply")
            elif value:
                self.scan(key, value)
            else:
                self.issue(key, "не задано")
        for role in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
            try:
                ident = git("var", role).decode()
            except sp.CalledProcessError:
                ident = ""
            match = re.match(r"(.+) <([^<>]+)>", ident)
            if not match or not re.fullmatch(r"[^@\s]+@users\.noreply\.github\.com", match[2], re.I):
                self.issue(role, "требуется GitHub noreply")
            if match:
                self.scan(role, match[1])


def archcore(root, documents, audit, env):
    """Use only MCP get_document for contents, including the two service JSON files."""
    with sp.Popen(["archcore", "mcp", "--project", str(root)], cwd=root, env=env,
                  stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL, text=True,
                  encoding="utf-8") as proc:
        from threading import Timer
        timer = Timer(60, proc.kill)
        timer.start()
        counter = 0

        def rpc(method, params):
            nonlocal counter
            counter += 1
            req = dict(jsonrpc="2.0", method=method, params=params)
            if not method.startswith("notifications/"):
                req["id"] = counter
            print(json.dumps(req), file=proc.stdin, flush=True)
            if "id" not in req:
                return
            for line in proc.stdout:
                res = json.loads(line)
                if res.get("id") == counter:
                    return res["result"]
            raise ValueError

        def call(name, **kwargs):
            res = rpc("tools/call", dict(name=name, arguments=kwargs))
            if res.get("isError"):
                raise ValueError
            return json.loads(res["content"][0]["text"])

        try:
            rpc("initialize", dict(protocolVersion="2025-03-26", capabilities={},
                                   clientInfo=dict(name="mkit-privacy", version="1")))
            rpc("notifications/initialized", {})
            listed = call("list_documents", source="local", limit=500)
            known = {item["path"] for item in listed["documents"]}
            if listed.get("truncated") or not known.issubset(documents):
                raise ValueError
            for name, scope in documents.items():
                doc = call("get_document", path=name)
                if doc["path"] != name or not isinstance(doc["content"], str):
                    raise ValueError
                audit.scan(scope, doc["content"])
                for field in ("title", "tags"):
                    if field in doc:
                        audit.scan(scope + ":" + field, str(doc[field]))
        finally:
            proc.terminate()
            timer.cancel()
            proc.wait(timeout=5)


def instances(base, kit, audit, env):
    for mode in ("standalone", "enterprise"):
        dest = base / mode
        def run(cwd, *cmd):
            sp.run(cmd, cwd=cwd, env=env, timeout=90, check=True,
                   stdout=sp.DEVNULL, stderr=sp.DEVNULL, stdin=sp.DEVNULL)
        run(base, "git", "init", "-q", dest)
        run(base, kit / "mkit", "init", dest, "--authority", mode, "--market", "ru")
        run(dest, kit / "mkit", "sync", "trae")
        files = sorted(p for p in dest.rglob("*") if p.relative_to(dest).parts[0] != ".git"
                       and (p.is_symlink() or not p.is_dir()))
        if not (dest / "mkit.yaml").is_file() or not any((dest / ".trae/agents").glob("*.md")):
            raise ValueError
        for i, path in enumerate(files, 1):
            scope = f"{mode} #{i}"
            audit.scan(scope + ":path", path.relative_to(dest).as_posix())
            audit.file(scope, path)
        print(f"{mode}: {len(files)} файлов")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", help="Check the full index, not the working tree")
    parser.add_argument("--identity", action="store_true", help="Check author and committer")
    parser.add_argument("--require-local", action="store_true", help="Require the private marker list")
    parser.add_argument("--instances", action="store_true", help="Run trusted mkit init and sync in temporary folders")
    args = parser.parse_args()
    phase = "профиль или Git"
    try:
        if git("rev-parse", "--show-prefix").strip():
            raise ValueError
        words = local_markers(args.require_local)
        print("Локальный профиль:", "включён" if words else "отсутствует")
        home = norm(Path.home().name)
        if len(home) >= 6 and home not in ("runner", "ubuntu", "docker", "developer"):
            words.add(home)
        audit = Audit(words)
        if args.identity:
            audit.identity()
        staged = names("--cached")
        files = staged if args.staged else (staged - names("--deleted")) | names("--others", "--exclude-standard")
        if not files or git("ls-files", "-u"):
            raise ValueError
        unsafe = names("--cached", "--ignored", "--exclude-standard")
        objects = {}
        for row in git("ls-files", "-s", "-z").split(b"\0"):
            if row:
                meta, rawname = row.split(b"\t", 1)
                name = os.fsdecode(rawname)
                objects[name] = meta.split()[1]
                if not meta.startswith((b"100644 ", b"100755 ")):
                    unsafe.add(name)
        label = "индекс" if args.staged else "дерево"
        print(f"{label}: {len(files)} файлов")
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("GIT_", "MKIT_", "ARCHCORE_", "EKIT_"))}
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            kit = base / "ai-marketing-kit"
            kit.mkdir()
            phase = "состав поставки"
            docs = {}
            accepted = {}
            for i, name in enumerate(sorted(files), 1):
                scope = f"{label} #{i}"
                audit.scan(scope + ":path", name)
                if DEV_PATHS.search(name):
                    audit.issue(scope, "dev-tooling")
                source = ROOT / name
                if (name in unsafe or name in (".trae/mcp.json", "mkit.yaml", "ekit.yaml")
                        or name.startswith(("private/", "instances/", "data/", "output/", "inbox/", "outbox/"))
                        or (Path(name).name.startswith(".env") and Path(name).name != ".env.example")
                        or (not args.staged and (source.is_symlink() or not source.is_file()
                                                or source.resolve() != source))):
                    audit.issue(scope, "unsafe-file")
                    continue
                accepted[name] = scope
                if name.startswith(ARCH):
                    docs[name] = scope
            if args.staged and accepted:
                git("checkout-index", "--prefix=" + str(kit) + "/", "-z", "--stdin",
                    data=b"".join(os.fsencode(n) + b"\0" for n in accepted))
                # Fail closed if checkout filters, line-ending conversion or a concurrent
                # index edit made the snapshot differ from the original staged blobs.
                for start in range(0, len(accepted), 100):
                    batch = list(accepted)[start:start+100]
                    hashes = git("hash-object", "--no-filters", "--",
                                 *(str(kit / n) for n in batch)).splitlines()
                    if hashes != [objects[n] for n in batch]:
                        raise ValueError
            for name, scope in accepted.items():
                if name in docs:
                    continue
                if args.staged:
                    audit.file(scope, kit / name)
                else:
                    audit.file(scope, ROOT / name)
                    if args.instances:
                        (kit / name).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(ROOT / name, kit / name)
            if docs:
                phase = "Archcore MCP"
                archcore(kit if args.staged else ROOT, docs, audit, env)
                print(f"Archcore MCP: {len(docs)} файлов")
            if args.instances:
                phase = "проверка экземпляров"
                if unsafe.intersection(files) or len(accepted) != len(files):
                    raise ValueError
                instances(base, kit, audit, env)
        print(f"Замечаний: {audit.errors}")
        return int(bool(audit.errors))
    except Exception:
        print(f"Проверка не завершена: {phase}.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
