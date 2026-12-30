#!/usr/bin/env python3
"""Minimal Telegram approval bot over inbox/approvals/*.md (zero external deps).

Works strictly with Markdown approval cards defined in core/policies/approvals.md.
Never reads data/ (PII red zone). Uses only Python 3 standard library.

Environment variables:
  TG_BOT_TOKEN        Telegram bot token from @BotFather (required except --dry-run)
  TG_OWNER_CHAT_ID    Numeric Telegram chat_id of the business owner (strict allowlist)
  TG_OPERATOR_CHAT_ID Optional numeric chat_id of the operator for notifications
  APPROVALS_DIR       Path to inbox/approvals directory (default: ./inbox/approvals)
  PROJECT_NAME        Display name of the project (default: Marketing Kit)
  TG_SPEND_LIMIT      Cost threshold requiring mandatory owner comment (default: 10000)
  POLL_INTERVAL       Seconds between queue checks (default: 15)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


IGNORED_FILES = {"readme.md", "log.md"}

TYPE_LABELS = {
    "post": "📝 ПОСТ",
    "email": "✉️ РАССЫЛКА",
    "ads": "📣 РЕКЛАМА",
    "spend": "💳 ТРАТА",
    "price": "🏷 ЦЕНА / УСЛОВИЯ",
    "knowledge": "📚 БАЗА ЗНАНИЙ",
    "tool": "🛠 ИНСТРУМЕНТ",
}

RISK_LABELS = {
    "low": "🟢 Низкий",
    "medium": "🟡 Средний",
    "high": "🔴 Высокий",
}

QUICK_REJECT_REASONS = {
    "tone": "Не наш тон / голос бренда",
    "fact": "Неточный факт или обещание",
    "timing": "Не вовремя / дорого",
}


@dataclass
class ApprovalCard:
    path: Path
    card_id: str
    card_type: str
    product: str
    author: str
    created: str
    due: str
    status: str
    risk: str
    cost: float
    sections: Dict[str, str] = field(default_factory=dict)
    raw_frontmatter: str = ""
    raw_body: str = ""


def _strip_yaml_comment(value: str) -> str:
    # Remove inline YAML comments like: "pending        # pending | approved"
    if "#" in value:
        value = value.split("#", 1)[0]
    return value.strip().strip('"').strip("'")


def _parse_cost(raw: str) -> float:
    cleaned = _strip_yaml_comment(raw).replace(" ", "").replace(",", ".")
    match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    return float(match.group(0)) if match else 0.0


def parse_card(path: Path) -> ApprovalCard:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?(.*)$", text, re.DOTALL)
    if not match:
        raise ValueError(f"Card {path} is missing YAML frontmatter")

    raw_fm, raw_body = match.group(1), match.group(2)
    meta: Dict[str, str] = {}
    for line in raw_fm.splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, val = line.split(":", 1)
        meta[key.strip()] = _strip_yaml_comment(val)

    sections: Dict[str, str] = {}
    current_heading: Optional[str] = None
    buffer: List[str] = []
    for line in raw_body.splitlines():
        if line.startswith("## "):
            if current_heading is not None:
                sections[current_heading] = "\n".join(buffer).strip()
            current_heading = line[3:].strip()
            buffer = []
        elif current_heading is not None:
            buffer.append(line)
    if current_heading is not None:
        sections[current_heading] = "\n".join(buffer).strip()

    return ApprovalCard(
        path=path,
        card_id=meta.get("id") or path.stem,
        card_type=meta.get("type", "post").lower(),
        product=meta.get("product", "-"),
        author=meta.get("author", "-"),
        created=meta.get("created", "-"),
        due=meta.get("due", "-"),
        status=meta.get("status", "pending").lower(),
        risk=meta.get("risk", "low").lower(),
        cost=_parse_cost(meta.get("cost", "0")),
        sections=sections,
        raw_frontmatter=raw_fm,
        raw_body=raw_body,
    )


def load_pending_cards(approvals_dir: Path) -> List[ApprovalCard]:
    if not approvals_dir.exists():
        return []
    cards: List[ApprovalCard] = []
    for file_path in sorted(approvals_dir.glob("*.md")):
        name_lower = file_path.name.lower()
        if name_lower in IGNORED_FILES or file_path.name.startswith("_"):
            continue
        try:
            card = parse_card(file_path)
        except ValueError:
            continue
        if card.status == "pending":
            cards.append(card)
    return cards


def find_card_by_id(approvals_dir: Path, card_id: str) -> Optional[ApprovalCard]:
    for file_path in sorted(approvals_dir.glob("*.md")):
        name_lower = file_path.name.lower()
        if name_lower in IGNORED_FILES or file_path.name.startswith("_"):
            continue
        try:
            card = parse_card(file_path)
        except ValueError:
            continue
        if card.card_id == card_id:
            return card
    return None


def requires_comment(card: ApprovalCard, spend_limit: float) -> bool:
    return card.risk == "high" or card.cost > spend_limit


def _replace_status_in_frontmatter(raw_fm: str, new_status: str) -> str:
    lines = raw_fm.splitlines()
    replaced = False
    out: List[str] = []
    for line in lines:
        if re.match(r"^\s*status\s*:", line):
            comment_part = ""
            if "#" in line:
                comment_part = "  #" + line.split("#", 1)[1]
            out.append(f"status: {new_status}{comment_part}")
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.append(f"status: {new_status}")
    return "\n".join(out)


def _replace_owner_decision_section(raw_body: str, decision_line: str) -> str:
    heading = "## Решение владельца"
    lines = raw_body.splitlines()
    out: List[str] = []
    in_section = False
    found = False
    for line in lines:
        if line.strip() == heading:
            found = True
            in_section = True
            out.append(line)
            out.append(decision_line)
            continue
        if in_section and line.startswith("## "):
            in_section = False
            out.append("")
            out.append(line)
            continue
        if not in_section:
            out.append(line)

    if not found:
        if out and out[-1].strip():
            out.append("")
        out.append(heading)
        out.append(decision_line)
    return "\n".join(out).rstrip() + "\n"


def apply_decision(
    card: ApprovalCard,
    new_status: str,
    comment: str,
    approvals_dir: Path,
    actor: str = "owner",
) -> None:
    if new_status not in {"approved", "rejected"}:
        raise ValueError(f"Unsupported decision status: {new_status}")

    timestamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    clean_comment = comment.strip() or ("Одобрено без комментария" if new_status == "approved" else "Отклонено")
    decision_text = f"[{timestamp}] ({actor}) {new_status}: {clean_comment}"

    new_fm = _replace_status_in_frontmatter(card.raw_frontmatter, new_status)
    new_body = _replace_owner_decision_section(card.raw_body, decision_text)
    card.path.write_text(f"---\n{new_fm}\n---\n\n{new_body}", encoding="utf-8")

    log_path = approvals_dir / "log.md"
    log_entry = f"- `{timestamp}` | `{card.card_id}` | **{new_status}** | {actor} | {clean_comment}\n"
    existing = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    if not existing.strip():
        existing = "# Журнал решений\n\n"
    log_path.write_text(existing + log_entry, encoding="utf-8")


def _truncate(text: str, limit: int = 500) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def format_digest(cards: List[ApprovalCard], project_name: str) -> str:
    if not cards:
        return f"📋 Очередь решений — «{project_name}»\n\nВсе карточки разобраны. Ожидающих решений нет."

    by_type: Dict[str, int] = {}
    high_risk = 0
    for card in cards:
        by_type[card.card_type] = by_type.get(card.card_type, 0) + 1
        if card.risk == "high":
            high_risk += 1

    lines = [
        f"📋 Очередь решений — «{project_name}»",
        "",
        f"Ожидают решения: {len(cards)}" + (f" (⚠️ высокого риска: {high_risk})" if high_risk else ""),
    ]
    for ctype, count in sorted(by_type.items()):
        label = TYPE_LABELS.get(ctype, ctype)
        lines.append(f"• {label}: {count}")

    dues = [c.due for c in cards if c.due and c.due != "-"]
    if dues:
        lines.append(f"\nБлижайший дедлайн: {min(dues)}")
    lines.append(f"Ориентировочное время: ~{max(3, len(cards) * 2)} мин")
    return "\n".join(lines)


def format_card_short(card: ApprovalCard, spend_limit: float) -> str:
    type_label = TYPE_LABELS.get(card.card_type, card.card_type.upper())
    risk_label = RISK_LABELS.get(card.risk, card.risk)
    cost_str = f"{int(card.cost):,} ₽".replace(",", " ") if card.cost else "0 ₽"

    proposal = _truncate(card.sections.get("Что предлагаю", "(не заполнено)"), 600)
    checks = _truncate(card.sections.get("Проверки", "(нет проверок)"), 300)

    lines = [
        f"{type_label} • Продукт: {card.product}",
        f"ID: {card.card_id}",
        f"Риск: {risk_label} | Бюджет: {cost_str} | Дедлайн: {card.due}",
        "",
        "📌 Что предлагаю:",
        proposal,
        "",
        "✅ Проверки:",
        checks,
    ]
    if requires_comment(card, spend_limit):
        lines.append("\n❗️ Требуется комментарий владельца (высокий риск или бюджет выше лимита).")
    return "\n".join(lines)


def format_card_full(card: ApprovalCard) -> str:
    lines = [
        f"📄 Полная карточка: {card.card_id}",
        f"Тип: {card.card_type} | Продукт: {card.product} | Автор: {card.author}",
        "",
    ]
    ordered = [
        "Что сейчас",
        "Что предлагаю",
        "Почему (данные и источники)",
        "Ожидаемый эффект (в цифрах)",
        "Риск",
        "Как откатить",
        "Проверки",
    ]
    for title in ordered:
        body = card.sections.get(title)
        if body:
            lines.append(f"▸ {title}:")
            lines.append(_truncate(body, 700))
            lines.append("")
    return "\n".join(lines).strip()


def card_keyboard(card: ApprovalCard, spend_limit: float) -> Dict[str, Any]:
    approve_label = "✅ Подтвердить (с коммент.)" if requires_comment(card, spend_limit) else "✅ Одобрить"
    return {
        "inline_keyboard": [
            [
                {"text": approve_label, "callback_data": f"approve:{card.card_id}"},
                {"text": "❌ Отклонить", "callback_data": f"reject:{card.card_id}"},
            ],
            [
                {"text": "✏️ Одобрить с правкой", "callback_data": f"approve_edit:{card.card_id}"},
                {"text": "📄 Подробнее", "callback_data": f"details:{card.card_id}"},
            ],
        ]
    }


def reject_reasons_keyboard(card_id: str) -> Dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "🎭 Не наш тон", "callback_data": f"reject_reason:tone:{card_id}"},
                {"text": "⚠️ Неточный факт", "callback_data": f"reject_reason:fact:{card_id}"},
            ],
            [
                {"text": "⏱ Не вовремя / дорого", "callback_data": f"reject_reason:timing:{card_id}"},
                {"text": "✍️ Своя причина", "callback_data": f"reject_custom:{card_id}"},
            ],
        ]
    }


class TelegramHTTPAPI:
    def __init__(self, token: str, timeout: int = 35):
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.timeout = timeout

    def _call(self, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/{method}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def get_updates(self, offset: Optional[int] = None, timeout: int = 25) -> List[Dict[str, Any]]:
        payload: Dict[str, Any] = {"timeout": timeout}
        if offset is not None:
            payload["offset"] = offset
        res = self._call("getUpdates", payload)
        return res.get("result", [])

    def send_message(self, chat_id: int, text: str, reply_markup: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"chat_id": chat_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        return self._call("sendMessage", payload).get("result", {})

    def edit_message_text(
        self, chat_id: int, message_id: int, text: str, reply_markup: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"chat_id": chat_id, "message_id": message_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        return self._call("editMessageText", payload)

    def answer_callback_query(self, callback_query_id: str, text: str = "") -> Dict[str, Any]:
        return self._call("answerCallbackQuery", {"callback_query_id": callback_query_id, "text": text})


class ApprovalsBotHandler:
    def __init__(
        self,
        api: Any,
        approvals_dir: Path,
        owner_chat_id: int,
        operator_chat_id: Optional[int] = None,
        project_name: str = "Marketing Kit",
        spend_limit: float = 10000.0,
    ):
        self.api = api
        self.approvals_dir = approvals_dir
        self.owner_chat_id = owner_chat_id
        self.operator_chat_id = operator_chat_id
        self.project_name = project_name
        self.spend_limit = spend_limit
        # Pending free-text comment state: (action_status, card_id, message_id)
        self.awaiting_comment: Optional[Tuple[str, str, Optional[int]]] = None
        self.announced_ids: set[str] = set()

    def _is_owner(self, chat_id: Optional[int]) -> bool:
        return chat_id is not None and int(chat_id) == int(self.owner_chat_id)

    def _notify_operator(self, card: ApprovalCard, status: str, comment: str) -> None:
        if not self.operator_chat_id:
            return
        icon = "✅" if status == "approved" else "❌"
        msg = (
            f"{icon} Решение владельца по «{self.project_name}»\n"
            f"Карточка: {card.card_id}\n"
            f"Статус: {status}\n"
            f"Комментарий: {comment}"
        )
        self.api.send_message(self.operator_chat_id, msg)

    def send_digest(self) -> None:
        cards = load_pending_cards(self.approvals_dir)
        kb = None
        if cards:
            kb = {"inline_keyboard": [[{"text": "▶️ Показать первую карточку", "callback_data": "next"}]]}
        self.api.send_message(self.owner_chat_id, format_digest(cards, self.project_name), reply_markup=kb)

    def send_next_card(self) -> None:
        cards = load_pending_cards(self.approvals_dir)
        if not cards:
            self.api.send_message(self.owner_chat_id, "✅ Очередь пуста — все карточки разобраны.")
            return
        card = cards[0]
        self.announced_ids.add(card.card_id)
        self.api.send_message(
            self.owner_chat_id,
            format_card_short(card, self.spend_limit),
            reply_markup=card_keyboard(card, self.spend_limit),
        )

    def announce_new_cards(self) -> int:
        sent_count = 0
        for card in load_pending_cards(self.approvals_dir):
            if card.card_id in self.announced_ids:
                continue
            self.announced_ids.add(card.card_id)
            self.api.send_message(
                self.owner_chat_id,
                format_card_short(card, self.spend_limit),
                reply_markup=card_keyboard(card, self.spend_limit),
            )
            sent_count += 1
        return sent_count

    def _finalize(self, card: ApprovalCard, status: str, comment: str, message_id: Optional[int] = None) -> None:
        apply_decision(
            card=card,
            new_status=status,
            comment=comment,
            approvals_dir=self.approvals_dir,
            actor=f"owner:{self.owner_chat_id}",
        )
        icon = "✅ Одобрено" if status == "approved" else "❌ Отклонено"
        summary = f"{icon}: {card.card_id}\nКомментарий: {comment}"
        if message_id is not None:
            self.api.edit_message_text(self.owner_chat_id, message_id, summary)
        else:
            self.api.send_message(self.owner_chat_id, summary)
        self._notify_operator(card, status, comment)

    def handle_update(self, update: Dict[str, Any]) -> None:
        if "callback_query" in update:
            self._handle_callback(update["callback_query"])
        elif "message" in update:
            self._handle_message(update["message"])

    def _handle_message(self, message: Dict[str, Any]) -> None:
        chat_id = message.get("chat", {}).get("id")
        if not self._is_owner(chat_id):
            return
        text = (message.get("text") or "").strip()
        if not text:
            return

        if text in {"/start", "/queue", "/status"}:
            self.awaiting_comment = None
            self.send_digest()
            return
        if text == "/next":
            self.awaiting_comment = None
            self.send_next_card()
            return
        if text == "/cancel":
            self.awaiting_comment = None
            self.api.send_message(self.owner_chat_id, "Ввод комментария отменён.")
            return

        if self.awaiting_comment is not None:
            status, card_id, msg_id = self.awaiting_comment
            self.awaiting_comment = None
            card = find_card_by_id(self.approvals_dir, card_id)
            if not card or card.status != "pending":
                self.api.send_message(self.owner_chat_id, f"Карточка {card_id} уже обработана или не найдена.")
                return
            self._finalize(card, status, text, message_id=msg_id)

    def _handle_callback(self, cb: Dict[str, Any]) -> None:
        cb_id = cb.get("id", "")
        msg = cb.get("message", {})
        chat_id = msg.get("chat", {}).get("id")
        msg_id = msg.get("message_id")
        if not self._is_owner(chat_id):
            return

        data = cb.get("data", "")
        self.api.answer_callback_query(cb_id)

        if data == "next":
            self.send_next_card()
            return

        if data.startswith("reject_reason:"):
            _, reason_key, card_id = data.split(":", 2)
            card = find_card_by_id(self.approvals_dir, card_id)
            if not card or card.status != "pending":
                return
            reason = QUICK_REJECT_REASONS.get(reason_key, reason_key)
            self._finalize(card, "rejected", reason, message_id=msg_id)
            return

        if ":" not in data:
            return
        action, card_id = data.split(":", 1)
        card = find_card_by_id(self.approvals_dir, card_id)
        if not card:
            self.api.send_message(self.owner_chat_id, f"Карточка {card_id} не найдена.")
            return

        if action == "details":
            self.api.send_message(self.owner_chat_id, format_card_full(card))
            return

        if card.status != "pending":
            self.api.send_message(self.owner_chat_id, f"Карточка {card_id} уже имеет статус {card.status}.")
            return

        if action == "approve":
            if requires_comment(card, self.spend_limit):
                self.awaiting_comment = ("approved", card_id, msg_id)
                self.api.send_message(
                    self.owner_chat_id,
                    f"❗️ Карточка {card_id} требует комментария (высокий риск или бюджет > лимита).\n"
                    f"Отправьте комментарий одним сообщением для подтверждения (или /cancel).",
                )
            else:
                self._finalize(card, "approved", "Одобрено в Telegram", message_id=msg_id)
        elif action == "approve_edit":
            self.awaiting_comment = ("approved", card_id, msg_id)
            self.api.send_message(
                self.owner_chat_id,
                f"✏️ Напишите правку/комментарий для одобрения {card_id} одним сообщением (или /cancel):",
            )
        elif action == "reject":
            self.api.send_message(
                self.owner_chat_id,
                f"Почему отклоняем {card_id}?\n(Причина сохранится в карточке для обучения агентов)",
                reply_markup=reject_reasons_keyboard(card_id),
            )
        elif action == "reject_custom":
            self.awaiting_comment = ("rejected", card_id, msg_id)
            self.api.send_message(
                self.owner_chat_id,
                f"✍️ Напишите причину отклонения {card_id} одним сообщением (или /cancel):",
            )


def run_dry_run(approvals_dir: Path, project_name: str, spend_limit: float) -> int:
    cards = load_pending_cards(approvals_dir)
    print(format_digest(cards, project_name))
    print("\n" + "=" * 60)
    for card in cards:
        print(format_card_short(card, spend_limit))
        print("-" * 60)
    return 0


def run_polling() -> int:
    token = os.environ.get("TG_BOT_TOKEN", "").strip()
    owner_raw = os.environ.get("TG_OWNER_CHAT_ID", "").strip()
    if not token or not owner_raw:
        print("Error: TG_BOT_TOKEN and TG_OWNER_CHAT_ID must be set (or use --dry-run).", file=sys.stderr)
        return 2

    approvals_dir = Path(os.environ.get("APPROVALS_DIR", "./inbox/approvals")).resolve()
    project_name = os.environ.get("PROJECT_NAME", "Marketing Kit")
    spend_limit = float(os.environ.get("TG_SPEND_LIMIT", "10000"))
    poll_interval = int(os.environ.get("POLL_INTERVAL", "15"))
    op_raw = os.environ.get("TG_OPERATOR_CHAT_ID", "").strip()
    operator_chat_id = int(op_raw) if op_raw else None

    api = TelegramHTTPAPI(token)
    handler = ApprovalsBotHandler(
        api=api,
        approvals_dir=approvals_dir,
        owner_chat_id=int(owner_raw),
        operator_chat_id=operator_chat_id,
        project_name=project_name,
        spend_limit=spend_limit,
    )

    print(f"[tg_approvals_bot] Started for '{project_name}' watching {approvals_dir}")
    offset: Optional[int] = None
    last_scan = 0.0

    while True:
        try:
            now = time.time()
            if now - last_scan >= poll_interval:
                handler.announce_new_cards()
                last_scan = now

            updates = api.get_updates(offset=offset, timeout=20)
            for upd in updates:
                offset = upd["update_id"] + 1
                handler.handle_update(upd)
        except KeyboardInterrupt:
            print("\n[tg_approvals_bot] Stopped.")
            return 0
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"[tg_approvals_bot] Network warning: {exc}", file=sys.stderr)
            time.sleep(5)


def main() -> int:
    parser = argparse.ArgumentParser(description="Minimal Telegram approval bot for ai-marketing-kit")
    parser.add_argument("--dry-run", action="store_true", help="Print digest and pending cards without Telegram API")
    parser.add_argument("--approvals-dir", default=os.environ.get("APPROVALS_DIR", "./inbox/approvals"))
    parser.add_argument("--project-name", default=os.environ.get("PROJECT_NAME", "Marketing Kit"))
    parser.add_argument("--spend-limit", type=float, default=float(os.environ.get("TG_SPEND_LIMIT", "10000")))
    args = parser.parse_args()

    if args.dry_run:
        return run_dry_run(Path(args.approvals_dir), args.project_name, args.spend_limit)
    return run_polling()


if __name__ == "__main__":
    raise SystemExit(main())
