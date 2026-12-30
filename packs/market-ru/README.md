# Пакет рынка: Россия (market-ru)

Что даёт пакет: чек-лист закона о рекламе, маркировки (ОРД, erid) и 152-ФЗ; каналы Яндекс Директ, VK Реклама, Telegram, Дзен, MAX; MCP-серверы Директа, Метрики, Вордстата и VK Рекламы; навыки `ru-ad-compliance` и `ru-channels`; заметку о моделях через polza.ai.

| Путь | Куда попадает при `mkit init` |
|---|---|
| `template/business/legal/compliance-checklist.md` | `business/legal/` |
| `template/business/channels/channels.md` | `business/channels/` |
| `skills/*` | `.agents/skills/` |
| `env.example` | дописывается в `.env.example` инстанса |
| `mcp.md` | `business/channels/mcp.md` |

## Модели
polza.ai даёт OpenAI-совместимый адрес `https://polza.ai/api/v1` и оплату в рублях; подключение к opencode описано в их документации ([polza.ai и opencode](https://polza.ai/docs/integracii/opencode)). В LiteLLM модель указывается как `openai/<модель>` с этим `api_base`. Для красной зоны данных используйте локальную модель: передача персональных данных зарубежным поставщикам моделей требует отдельной правовой оценки.

## Ограничения
Это памятка для первичного отсева, не юридическое заключение. Требования к маркировке и закон о рекламе меняются; дата последней ревизии пакета: 2026-12-14.
