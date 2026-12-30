# ADR-001. Роли описываются независимо от рантайма

Статус: принято.

Контекст. В исходной методологии роли были написаны под Paperclip и opencode. Пользователь работает в TRAE, а для фоновой работы позже понадобятся opencode и Paperclip.

Решение. Роль хранится в `core/agents/<role>.md` с нейтральной YAML-шапкой (`name`, `title`, `description`, `autonomy`, `model_tier`, `mcp`, `skills`). Команда `mkit sync <runtime>` генерирует файлы для TRAE, opencode и Claude Code. Навыки кладутся в `.agents/skills/`, их читают и TRAE, и opencode ([opencode Skills](https://opencode.ai/docs/skills/)).

Последствия. Править роль нужно только в одном месте. Особые возможности рантайма (например, `disallowedTools` в TRAE) задаются в шапке необязательными полями, и генератор их пропускает, если рантайм их не поддерживает.
