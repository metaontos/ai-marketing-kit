# Рантайм TRAE (профиль S, основной)

`./mkit sync trae` в папке инстанса создаёт:

| Путь | Что | Источник |
|---|---|---|
| `.trae/agents/<role>.md` | Субагенты с шапкой `name`, `description`, `mcpServers` | `core/agents/*.md` |
| `.trae/rules/mkit.md` | Правило проекта со ссылкой на AGENTS.md и политики | генерируется |
| `.agents/skills/*` | Навыки ядра, пакетов и marketingskills | `core/skills`, `packs/*/skills`, `mkit install-skills` |
| `AGENTS.md` | Общие правила | `core/templates/project/AGENTS.md` |

TRAE читает навыки из `.trae/skills/` или `.agents/skills/` ([TRAE Skills](https://docs.trae.ai/ide/skills)), субагентов из `.trae/agents/{name}.md` с полями `name`, `description` и необязательными `model`, `tools`, `disallowedTools`, `mcpServers` ([TRAE Subagents](https://docs.trae.ai/ide/subagents?_lang=en)), правила из `.trae/rules/`. Чтобы AGENTS.md попадал в контекст, включите настройку «Include AGENTS.md in the context» ([TRAE Rules](https://docs.trae.ai/ide/rules?_lang=en)).

## Как работать
Откройте инстанс в TRAE, в чате вызывайте роль: «@cmo составь план недели» или «используй навык product-intake». Модель выбирайте по полю `model_tier` роли: `strong` — самая сильная доступная модель, `cheap` — самая быстрая.

## MCP
Пример конфигурации — `mcp.example.json`. Добавьте серверы в настройках MCP TRAE. Для ролей список серверов уже прописан в `mcpServers`, если имя сервера в TRAE совпадает с нейтральным именем kit (`direct-ro`, `metrica-ro`, `wordstat`, `vk-ads-ro`).

## Ограничения
TRAE не работает по расписанию в фоне: рутины (ежедневная проверка рекламы, недельный отчёт) запускаете вы командой в чате или переходите на профиль M с Paperclip.
