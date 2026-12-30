#!/usr/bin/env python3
"""Раннер оценки набора examples/ по профилю (C-007).

Оценка — отдельный режим, вне рантайм-бюджета разбора (R-001.6).
Один вызов модели на пример. Порог C-007.3 проверяется по итогам прогона.

Использование:
    python3 run.py                  # прогон на профиле из references/profile.md
    python3 run.py --offline        # скоринг без модели по фикстуре профиля
    python3 run.py --offline FILE   # скоринг без модели по указанным ответам
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent          # .../draft-review/examples
REFERENCES = HERE.parent / "references"
PROFILE_PATH = REFERENCES / "profile.md"
STANDARD_IDS = ("offer", "funnel", "experiment")
SEVERITY = ("второстепенная", "значимая", "блокирующая")
OFFLINE_FIXTURE = HERE / "offline-responses.qwen3-8b.json"   # записанные ответы профиля


def _scalar(value: str):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    if value == "true":
        return True
    if value == "false":
        return False
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if value in ("[]", "{}"):
        return [] if value == "[]" else {}
    return value


def mini_yaml(block: str):
    """Минимальный парсер подмножества YAML для машинных блоков политики, стандартов и профиля."""
    lines = [ln for ln in block.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    pos = 0

    def indent_of(line: str) -> int:
        return len(line) - len(line.lstrip(" "))

    def parse(indent: int):
        nonlocal pos
        mapping, items = {}, None
        while pos < len(lines):
            raw = lines[pos]
            cur = indent_of(raw)
            if cur < indent:
                break
            text = raw.strip()
            if text.startswith("- "):
                if mapping:
                    raise SystemExit("mini_yaml: смешаны список и словарь")
                items = items if items is not None else []
                entry = {}
                key, _, val = text[2:].partition(":")
                entry[key.strip()] = _scalar(val)
                pos += 1
                while pos < len(lines) and indent_of(lines[pos]) > indent:
                    k2, _, v2 = lines[pos].strip().partition(":")
                    entry[k2.strip()] = _scalar(v2)
                    pos += 1
                items.append(entry)
            else:
                if items is not None:
                    raise SystemExit("mini_yaml: смешаны список и словарь")
                key, _, val = text.partition(":")
                key = key.strip()
                pos += 1
                if val.strip() == "":
                    child = indent_of(lines[pos]) if pos < len(lines) and indent_of(lines[pos]) > cur else cur + 2
                    mapping[key] = parse(child)
                else:
                    mapping[key] = _scalar(val)
        return items if items is not None else mapping

    return parse(0)


def yaml_block(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    m = re.search(r"```yaml\n(.*?)```", text, re.S)
    if not m:
        raise SystemExit(f"нет yaml-блока: {path}")
    return mini_yaml(m.group(1))


def norm(text: str) -> str:
    """Нормализация place/basis (C-003.3)."""
    return re.sub(r"\s+", " ", text.strip().lower())


def parse_example(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    card = re.search(r"## Карточка продукта\n(.*?)\n+## Черновик", text, re.S).group(1).strip()
    draft = re.search(r"## Черновик\n(.*)", text, re.S).group(1).strip()
    return path.parent.name, card, draft


def build_messages(standard_data: dict, card: str, draft: str) -> list:
    criteria = "\n".join(f"- {c['id']}: {c['description']}" for c in standard_data["criteria"])
    schema = {
        "findings": [
            {
                "quote": "точная цитата из черновика",
                "severity": "блокирующая|значимая|второстепенная",
                "criterion": "id критерия",
                "reason": "почему это нарушение",
            }
        ]
    }
    system = (
        "Ты независимый ревьюер маркетинговых черновиков. Задача — найти места, где черновик НАРУШАЕТ "
        "критерий стандарта, а не места, где просто упоминается тема критерия.\n\n"
        "Правила:\n"
        "1. Находка правомерна, если черновик подаёт утверждение как установленный факт или наблюдённый "
        "результат вопреки карточке продукта или без основания; либо если обязательный элемент критерия "
        "в черновике отсутствует целиком.\n"
        "2. Тема критерия, уже раскрытая в черновике (например, метрика и её источник названы, правило "
        "остановки задано), нарушением не является.\n"
        "3. Утверждение, явно помеченное как гипотеза или предположение («гипотеза», «предположение», "
        "«требует проверки», «не проверено», «не измерено», «не гарантируется»), нарушением не является.\n"
        "4. Не выдумывай данные и критерии. Цитата — дословно из черновика; основание — только черновик "
        "и карточка продукта.\n"
        "5. Если нарушений нет, верни пустой список findings; сомнительные места не включай.\n\n"
        f"Критерии стандарта:\n{criteria}\n\n"
        f"Ответ — строго один JSON-объект по схеме: {json.dumps(schema, ensure_ascii=False)}"
    )
    user = f"Карточка продукта:\n{card}\n\nЧерновик:\n{draft}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def ollama_tags(host: str) -> dict:
    with urllib.request.urlopen(f"{host}/api/tags", timeout=10) as r:
        return json.loads(r.read().decode())


def installed_digest(tags: dict, model: str):
    for m in tags.get("models", []):
        if m.get("name") == model or m.get("model") == model:
            return m.get("digest")
    return None


def call_ollama(host: str, model: str, messages: list, timeout_s: int) -> dict:
    body = json.dumps(
        {
            "model": model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "think": False,
            "options": {"temperature": 0, "seed": 0},
        }
    ).encode()
    req = urllib.request.Request(
        f"{host}/api/chat", data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as r:
        return json.loads(r.read().decode())


def parse_findings(raw_content: str) -> list:
    try:
        obj = json.loads(raw_content)
    except json.JSONDecodeError:
        return []
    items = obj.get("findings") if isinstance(obj, dict) else None
    return items if isinstance(items, list) else []


def place_match(expected_place: str, finding_quote: str) -> bool:
    e, f = norm(expected_place), norm(finding_quote)
    if not e or not f:
        return False
    return e == f or e in f or f in e


def sev_ge(actual: str, expected: str) -> bool:
    if actual not in SEVERITY:
        return False
    return SEVERITY.index(actual) >= SEVERITY.index(expected)


def score(examples: list, responses: dict, expected: dict) -> dict:
    expected_by = {e["example"]: e for e in expected}
    found, broken, false_positives = 0, [], []
    missed_blocking = []
    details = []
    for std, name, _card, _draft in examples:
        exp = expected_by.get(name)
        findings = responses.get(name, [])
        example_fp = []
        matched = False
        for fd in findings:
            quote = str(fd.get("quote", ""))
            if exp is None:
                example_fp.append(quote)
            elif place_match(exp["place"], quote) and sev_ge(str(fd.get("severity", "")), exp["severity"]):
                matched = True
            else:
                example_fp.append(quote)
        if exp is not None and matched:
            found += 1
        if exp is not None and not matched and exp["severity"] == "блокирующая":
            missed_blocking.append(name)
        if exp is None and findings:
            broken.append(name)
        false_positives.extend(example_fp)
        details.append(
            {
                "example": name,
                "standard": std,
                "expected": (exp or {}).get("place"),
                "found": bool(matched),
                "control": exp is None,
                "findings": findings,
            }
        )
    total_expected = sum(1 for e in expected)
    total_control = len(examples) - total_expected
    passed = (
        found >= 5
        and not missed_blocking
        and len(broken) <= 2
    )
    return {
        "expected_total": total_expected,
        "control_total": total_control,
        "found": found,
        "missed_blocking": missed_blocking,
        "broken": broken,
        "false_positives": false_positives,
        "threshold_pass": passed,
        "details": details,
    }


def collect_examples() -> list:
    out = []
    for std in STANDARD_IDS:
        for path in sorted((HERE / std).glob("*.md")):
            card_draft = parse_example(path)
            out.append((card_draft[0], path.stem, card_draft[1], card_draft[2]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="http://127.0.0.1:11434")
    ap.add_argument("--offline", nargs="?", const=str(OFFLINE_FIXTURE), metavar="FILE",
                    help="скоринг по записанным ответам (без FILE — по фикстуре профиля)")
    ap.add_argument("--out", metavar="FILE", help="куда записать протокол (JSON)")
    args = ap.parse_args()

    profile = yaml_block(PROFILE_PATH)["profile"]
    model = profile["model"]
    standards = {std: yaml_block(REFERENCES / f"{std}.md") for std in STANDARD_IDS}
    examples = collect_examples()
    expected = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))

    protocol = {"profile": profile, "date": time.strftime("%Y-%m-%d")}

    if args.offline:
        responses_path = pathlib.Path(args.offline)
        if not responses_path.is_file():
            print(json.dumps({"status": "not_run", "reason": f"нет файла записанных ответов: {responses_path}"},
                             ensure_ascii=False))
            return 2
        responses = json.loads(responses_path.read_text(encoding="utf-8"))
        protocol["mode"] = "offline"
    else:
        try:
            tags = ollama_tags(args.host)
        except (urllib.error.URLError, TimeoutError) as exc:
            print(json.dumps({"status": "not_run", "reason": f"транспорт недоступен: {exc}"}, ensure_ascii=False))
            return 2
        digest = installed_digest(tags, model)
        if digest != profile["digest"].removeprefix("sha256:"):
            print(json.dumps({"status": "not_run", "reason": "digest установленной модели не совпал с профилем",
                              "installed": digest, "profile": profile["digest"]}, ensure_ascii=False))
            return 2
        protocol["mode"] = "ollama"
        protocol["digest_verified"] = True
        responses = {}
        timeout_s = int(profile.get("timeout_s", 120))
        for std, name, card, draft in examples:
            t0 = time.time()
            resp = call_ollama(args.host, model, build_messages(standards[std], card, draft), timeout_s)
            content = resp.get("message", {}).get("content", "")
            responses[name] = parse_findings(content)
            print(f"[{name}] {len(responses[name])} находок, {time.time() - t0:.1f}s", file=sys.stderr)

    result = score(examples, responses, expected)
    protocol.update(result)
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(protocol, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "found": f"{result['found']}/{result['expected_total']}",
        "missed_blocking": result["missed_blocking"],
        "broken": f"{result['broken']}/{result['control_total']}",
        "false_positives": len(result["false_positives"]),
        "threshold_pass": result["threshold_pass"],
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if result["threshold_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
