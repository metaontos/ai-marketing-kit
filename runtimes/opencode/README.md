# Рантайм opencode

Нужен для профиля M (фоновые агенты в Paperclip) и как запасной вариант к TRAE. `./mkit sync opencode` создаёт `.opencode/agents/<role>.md` с шапкой `description`, `mode: subagent`, `model`; навыки opencode читает из `.agents/skills/` ([opencode Skills](https://opencode.ai/docs/skills/)).

Два варианта конфигурации: `opencode.json.example` — напрямую через polza.ai ([polza.ai и opencode](https://polza.ai/docs/integracii/opencode)); `opencode.litellm.json.example` — через шлюз kit, тогда модели называются `mkit/strong`, `mkit/cheap` и так далее. Скопируйте выбранный файл в корень инстанса как `opencode.json`. MCP подключайте по `packs/market-ru/mcp.md`.
