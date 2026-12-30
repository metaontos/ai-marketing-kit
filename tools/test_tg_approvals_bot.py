#!/usr/bin/env python3
"""Unit tests for tools/tg_approvals_bot.py (stdlib unittest)."""

import tempfile
import unittest
from pathlib import Path

import tg_approvals_bot as bot


SAMPLE_LOW_CARD = """---
id: 2026-12-16-post-repair-story
type: post
product: repair
author: content
created: 2026-12-16
due: 2026-12-16 18:00
status: pending        # pending | approved | rejected | done
risk: low              # low | medium | high
cost: 0
---

## Что сейчас
В канале давно не было примеров выполненного ремонта.

## Что предлагаю
Опубликовать пост о ремонте с согласия клиента и предложить предварительную оценку по фото.

## Почему (данные и источники)
Истории дают x2.1 вовлечённости по итогам прошлого месяца.

## Ожидаемый эффект (в цифрах)
3–5 переходов на страницу оценки ремонта.

## Риск
Низкий, отзыв обезличен и согласован.

## Как откатить
Удалить или отредактировать пост в Telegram.

## Проверки
- brand-voice: 4.7
- compliance-check: ПРОПУСТИТЬ

## Решение владельца
(комментарий)
"""

SAMPLE_HIGH_CARD = """---
id: 2026-12-16-ads-direct-test
type: ads
product: repair
author: ads
created: 2026-12-16
due: 2026-12-17 12:00
status: pending
risk: high
cost: 15000
---

## Что сейчас
Кампания крутится только на поиск (CPA 2400 руб).

## Что предлагаю
Запустить тестовую группу в РСЯ на 7 дней с лимитом 15000 руб.

## Почему (данные и источники)
Поисковый трафик ограничен.

## Ожидаемый эффект (в цифрах)
10-15 заявок по 1000-1500 руб.

## Риск
Слив тестового бюджета при неверном таргетинге.

## Как откатить
Остановить группу при CPA > 2000 руб после 5000 руб открутки.

## Проверки
- brand-voice: 4.5
- compliance-check: ПРОЙДЕН (ERID готов)

## Решение владельца
(комментарий)
"""


class TestApprovalCardParsingAndActions(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.approvals_dir = Path(self.tmpdir.name)
        (self.approvals_dir / "README.md").write_text("# Queue\n", encoding="utf-8")
        (self.approvals_dir / "log.md").write_text("", encoding="utf-8")
        (self.approvals_dir / "_template.md").write_text("---\nid: tpl\n---\n", encoding="utf-8")

        self.low_path = self.approvals_dir / "2026-12-16-post-repair-story.md"
        self.low_path.write_text(SAMPLE_LOW_CARD, encoding="utf-8")

        self.high_path = self.approvals_dir / "2026-12-16-ads-direct-test.md"
        self.high_path.write_text(SAMPLE_HIGH_CARD, encoding="utf-8")

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_list_pending_cards_ignores_system_files(self):
        cards = bot.load_pending_cards(self.approvals_dir)
        ids = [c.card_id for c in cards]
        self.assertEqual(ids, ["2026-12-16-ads-direct-test", "2026-12-16-post-repair-story"])

    def test_parse_card_fields_and_sections(self):
        card = bot.parse_card(self.low_path)
        self.assertEqual(card.card_id, "2026-12-16-post-repair-story")
        self.assertEqual(card.card_type, "post")
        self.assertEqual(card.product, "repair")
        self.assertEqual(card.status, "pending")
        self.assertEqual(card.risk, "low")
        self.assertEqual(card.cost, 0.0)
        self.assertIn("Опубликовать пост", card.sections["Что предлагаю"])
        self.assertIn("brand-voice: 4.7", card.sections["Проверки"])

    def test_requires_comment_for_high_risk_or_over_limit(self):
        low = bot.parse_card(self.low_path)
        high = bot.parse_card(self.high_path)
        self.assertFalse(bot.requires_comment(low, spend_limit=10000))
        self.assertTrue(bot.requires_comment(high, spend_limit=50000))

        # Cost over limit triggers comment requirement even for low risk
        low.cost = 12000
        self.assertTrue(bot.requires_comment(low, spend_limit=10000))

    def test_apply_decision_updates_file_and_writes_log(self):
        card = bot.parse_card(self.low_path)
        bot.apply_decision(
            card=card,
            new_status="approved",
            comment="Одобрено через Telegram",
            approvals_dir=self.approvals_dir,
            actor="owner:123",
        )

        updated = bot.parse_card(self.low_path)
        self.assertEqual(updated.status, "approved")
        self.assertIn("Одобрено через Telegram", updated.sections["Решение владельца"])

        log_text = (self.approvals_dir / "log.md").read_text(encoding="utf-8")
        self.assertIn("2026-12-16-post-repair-story", log_text)
        self.assertIn("approved", log_text)
        self.assertIn("Одобрено через Telegram", log_text)

    def test_rejected_card_is_not_deleted_and_records_reason(self):
        card = bot.parse_card(self.high_path)
        bot.apply_decision(
            card=card,
            new_status="rejected",
            comment="Не вовремя / дорого",
            approvals_dir=self.approvals_dir,
            actor="owner:123",
        )
        self.assertTrue(self.high_path.exists())
        updated = bot.parse_card(self.high_path)
        self.assertEqual(updated.status, "rejected")
        self.assertIn("Не вовремя / дорого", updated.sections["Решение владельца"])

    def test_format_digest_and_card_views(self):
        cards = bot.load_pending_cards(self.approvals_dir)
        digest = bot.format_digest(cards, project_name="Мастерская")
        self.assertIn("Мастерская", digest)
        self.assertIn("Ожидают решения: 2", digest)

        low = bot.parse_card(self.low_path)
        short_view = bot.format_card_short(low, spend_limit=10000)
        self.assertIn("2026-12-16-post-repair-story", short_view)
        self.assertIn("Опубликовать пост", short_view)

        full_view = bot.format_card_full(low)
        self.assertIn("Как откатить", full_view)
        self.assertIn("Ожидаемый эффект", full_view)


class FakeTelegramAPI:
    def __init__(self):
        self.sent = []
        self.edited = []
        self.answered = []

    def send_message(self, chat_id, text, reply_markup=None):
        self.sent.append({"chat_id": chat_id, "text": text, "reply_markup": reply_markup})
        return {"message_id": len(self.sent)}

    def edit_message_text(self, chat_id, message_id, text, reply_markup=None):
        self.edited.append(
            {"chat_id": chat_id, "message_id": message_id, "text": text, "reply_markup": reply_markup}
        )
        return {"ok": True}

    def answer_callback_query(self, callback_query_id, text=""):
        self.answered.append({"callback_query_id": callback_query_id, "text": text})
        return {"ok": True}


class TestBotHandlerFlow(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.approvals_dir = Path(self.tmpdir.name)
        (self.approvals_dir / "log.md").write_text("", encoding="utf-8")
        (self.approvals_dir / "2026-12-16-post-repair-story.md").write_text(
            SAMPLE_LOW_CARD, encoding="utf-8"
        )
        (self.approvals_dir / "2026-12-16-ads-direct-test.md").write_text(
            SAMPLE_HIGH_CARD, encoding="utf-8"
        )
        self.api = FakeTelegramAPI()
        self.handler = bot.ApprovalsBotHandler(
            api=self.api,
            approvals_dir=self.approvals_dir,
            owner_chat_id=1001,
            operator_chat_id=2002,
            project_name="Мастерская",
            spend_limit=10000,
        )

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_unauthorized_chat_is_ignored(self):
        self.handler.handle_update(
            {"message": {"chat": {"id": 9999}, "text": "/queue"}}
        )
        self.assertEqual(self.api.sent, [])

    def test_approve_low_risk_card_via_callback(self):
        self.handler.handle_update(
            {
                "callback_query": {
                    "id": "cb1",
                    "message": {"chat": {"id": 1001}, "message_id": 10},
                    "data": "approve:2026-12-16-post-repair-story",
                }
            }
        )
        card = bot.parse_card(self.approvals_dir / "2026-12-16-post-repair-story.md")
        self.assertEqual(card.status, "approved")
        # Operator notified
        self.assertTrue(any(m["chat_id"] == 2002 for m in self.api.sent))

    def test_high_risk_card_requires_comment_before_approval(self):
        self.handler.handle_update(
            {
                "callback_query": {
                    "id": "cb2",
                    "message": {"chat": {"id": 1001}, "message_id": 11},
                    "data": "approve:2026-12-16-ads-direct-test",
                }
            }
        )
        # Still pending until comment is provided
        card = bot.parse_card(self.approvals_dir / "2026-12-16-ads-direct-test.md")
        self.assertEqual(card.status, "pending")

        # Owner sends confirmation comment
        self.handler.handle_update(
            {
                "message": {
                    "chat": {"id": 1001},
                    "text": "Согласовано, лимит 15к ок",
                }
            }
        )
        card = bot.parse_card(self.approvals_dir / "2026-12-16-ads-direct-test.md")
        self.assertEqual(card.status, "approved")
        self.assertIn("Согласовано, лимит 15к ок", card.sections["Решение владельца"])

    def test_reject_with_quick_reason(self):
        self.handler.handle_update(
            {
                "callback_query": {
                    "id": "cb3",
                    "message": {"chat": {"id": 1001}, "message_id": 12},
                    "data": "reject_reason:tone:2026-12-16-post-repair-story",
                }
            }
        )
        card = bot.parse_card(self.approvals_dir / "2026-12-16-post-repair-story.md")
        self.assertEqual(card.status, "rejected")
        self.assertIn("Не наш тон", card.sections["Решение владельца"])


if __name__ == "__main__":
    unittest.main()
