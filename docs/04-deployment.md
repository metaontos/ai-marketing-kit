# Развёртывание

В kit три профиля. Начинать стоит с S: он работает на одном ноутбуке, и сервер для него не нужен. К M переходят, когда понадобятся фоновые агенты по расписанию и аналитика сайта. L нужен, когда вы ведёте несколько клиентов.

## Профиль S: только ноутбук и TRAE

Нужны TRAE, Git и bash. Docker не обязателен. Команды:

```bash
cd ai-marketing-kit  # из родительской папки локальной копии
./mkit doctor
./mkit init ../workshop-marketing --authority standalone --market ru --mode single --name "Мастерская" &&
cd ../workshop-marketing &&
../ai-marketing-kit/mkit new-product repair --title "Оценка ремонта" &&
../ai-marketing-kit/mkit sync trae           # роли в .trae/agents, правила в .trae/rules
```

Откройте папку инстанса в TRAE. В настройках правил включите «Include AGENTS.md in the context» ([TRAE Rules](https://docs.trae.ai/ide/rules?_lang=en)). Навыки TRAE берёт из `.agents/skills/` ([TRAE Skills](https://docs.trae.ai/ide/skills)), а субагентов из `.trae/agents/` ([TRAE Subagents](https://docs.trae.ai/ide/subagents?_lang=en)). Первая задача в чате: «Используй навык product-intake для продукта repair».

Данные рекламных кабинетов в этом профиле подключаются как MCP в TRAE, и только серверы для чтения (см. `packs/market-ru/mcp.md`).

## Профиль M: ноутбук или домашний сервер с Docker

**Экспериментальный профиль.** При подготовке версии 0.2.0 его запуск не проверялся, версии образов не закреплены. Начните с профиля S.

Для фоновых задач можно добавить LiteLLM, Paperclip, Umami и listmonk. Проверьте доступные ресурсы перед запуском. Серверные компоненты не требуются для профиля S.

```bash
cd ../ai-marketing-kit/deploy  # из папки workshop-marketing
cp .env.example .env            # заполните ключи и сгенерируйте секреты: openssl rand -hex 32
docker compose --profile gateway up -d          # LiteLLM на :4000
docker compose --profile analytics up -d        # Umami на :3000
docker compose --profile email up -d            # listmonk на :9000
docker compose --profile agents up -d           # Paperclip на :3100
```

Paperclip можно поднимать и по официальной инструкции из его репозитория командой `docker compose -f docker/docker-compose.quickstart.yml up --build`. Ему нужны секреты `BETTER_AUTH_SECRET` и `PAPERCLIP_TOOL_ACTION_SIGNING_SECRET` ([Paperclip Docker](https://docs.paperclip.ing/reference/deploy/docker/)). Образ уже содержит CLI claude, codex, opencode и gemini. Postiz (публикации в соцсети, включая VK и Telegram) ставится по официальному compose-файлу ([Postiz Docker](https://docs.postiz.com/self-host/installation/docker)): у него несколько зависимостей, и держать его копию в kit нет смысла.

PostHog в домашнем контуре не ставим. Для self-hosted версии нужно не меньше 4 vCPU и 16 ГБ, и официально она не поддерживается ([PostHog self-host](https://posthog.com/docs/self-host)). Для сайта хватит Umami, а для продуктовой аналитики приложения — облачного PostHog или Метрики.

## Доступ из домашней сети

Сервисы слушают только `127.0.0.1`, пока вы явно не измените `BIND_ADDR` в `.env`. Для доступа с других устройств есть два безопасных варианта. Первый — локальная сеть: `BIND_ADDR=0.0.0.0` и правило файрвола роутера, которое не пробрасывает порты наружу. Второй — Tailscale: сервисы доступны только вашим устройствам, где бы они ни находились. Paperclip поддерживает оба режима флагами `--bind lan` и `--bind tailnet`. Публиковать сервисы в интернет напрямую не нужно ни для одного сценария kit.

## Windows и Linux

На Windows всё запускается в WSL2 с Docker Desktop, `mkit` работает в bash внутри WSL. На Linux никаких особенностей нет.

## Локальные модели

Ollama ставится на хост, не в Docker, чтобы использовать GPU Apple. На 16 ГБ разумный предел — модели около 8–9 млрд параметров в 4-битной квантизации ([modelfit.io](https://modelfit.io/blog/best-llm-macbook-air-m5-16gb/)). Локальная модель нужна для красной зоны данных: обезличивания, разбора выгрузок и ответов по базе клиентов. Тексты для публикации лучше писать облачной моделью уровня `strong`.

## Резервные копии

Знания уже в Git. Отдельно нужно копировать тома Docker (`docker compose down` и архив томов) и папку `data/` инстанса. Скрипт для этого появится в v0.3.
