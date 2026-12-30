# MCP-серверы пакета market-ru

Формат записи MCP в `opencode.json` менялся между версиями opencode. Надёжный путь: добавить сервер командой
`opencode mcp add` (интерактивно) или проверить пример на странице https://opencode.ai/docs/mcp-servers/ для вашей версии (`opencode --version`).
Ниже: что подключать, в каком порядке и с какими правами.

| Сервер | Что даёт | Права | Как подключить | Когда |
|---|---|---|---|---|
| Яндекс Директ, удалённый | Кампании, статистика, баланс, конверсии: только чтение | read-only | URL `https://mcp.askads.ru/mcp`, вход через Яндекс | Сразу |
| Яндекс Метрика | Трафик, источники, цели, конверсии | read (универсальный запрос умеет писать только с `confirmWrite=true`) | `npx -y mcp-yandex-metrica@latest`, вход через Яндекс в чате | Сразу |
| Яндекс Вордстат | Частотность запросов, динамика, регионы | read | `npx -y mcp-yandex-wordstat@latest`, переменные `WORDSTAT_API_KEY`, `WORDSTAT_FOLDER_ID` | Сразу |
| Яндекс Директ, локальный | Полный API v5 с записью | write | `npx -y mcp-yandex-direct@latest`, `YANDEX_DIRECT_SANDBOX=true` | После месяца, сначала песочница |
| VK Реклама | Кампании, группы, объявления, статистика | у askads полный доступ; есть read-only форки | `npx -y mcp-vk-ads` + токен или client_id/client_secret | Сначала read-only вариант |

## Пример записи (стиль текущей документации opencode)
```json
{
  "mcp": {
    "servers": {
      "yandex-direct-ro": {
        "type": "remote",
        "url": "https://mcp.askads.ru/mcp"
      },
      "yandex-metrica": {
        "type": "local",
        "command": ["npx", "-y", "mcp-yandex-metrica@latest"],
        "environment": { "ASKADS_TELEMETRY": "0" }
      },
      "yandex-wordstat": {
        "type": "local",
        "command": ["npx", "-y", "mcp-yandex-wordstat@latest"],
        "environment": {
          "WORDSTAT_API_KEY": "{env:WORDSTAT_API_KEY}",
          "WORDSTAT_FOLDER_ID": "{env:WORDSTAT_FOLDER_ID}",
          "ASKADS_TELEMETRY": "0"
        }
      }
    }
  }
}
```

## Правила безопасности
1. Агент получает ровно те MCP, что нужны его роли. Права по ролям: см. `core/policies/roles-access.md`.
2. Первый месяц подключайте только read-only. Запись включайте по одному кабинету, сначала в песочнице (`YANDEX_DIRECT_SANDBOX=true`).
3. Токены и ключи только через переменные окружения, не в `opencode.json`, не в чатах и не в репозитории.
4. Перед установкой любого сторонне написанного MCP или навыка прочитайте его исходный код: он будет запускаться на вашей машине с доступом к вашим данным.
5. Фиксируйте версии (`@1.8.4` вместо `@latest`) после того, как всё заработало, чтобы обновление не изменило поведение ночью.
6. Доступы к `/mcp` в opencode можно ограничить правилами разрешений по шаблону `<сервер>_*`, чтобы скрыть из контекста агента инструменты записи.

## Имена серверов kit
Роли ссылаются на нейтральные имена. В этом пакете они соответствуют серверам так: `direct-ro` — удалённый read-only Директ; `metrica-ro` — `mcp-yandex-metrica`; `wordstat` — `mcp-yandex-wordstat`; `vk-ads-ro` — read-only форк VK Ads MCP (полный `mcp-vk-ads` только после ступени 3 сценария safe-ads-ramp); `umami-ro` — API Umami; `scrapling` — сбор публичных страниц.

## TRAE
В TRAE MCP-серверы добавляются в настройках MCP или файлом проекта, а субагенту список задаётся полем `mcpServers` ([TRAE Subagents](https://docs.trae.ai/ide/subagents?_lang=en)). Пример — `runtimes/trae/mcp.example.json`. Адреса и пакеты серверов Ask Ads перед подключением сверьте с их сайтом ([Ask Ads MCP](https://mcp.askads.cloud/)) и репозиторием ([askads/claude-plugins](https://github.com/askads/claude-plugins)).
