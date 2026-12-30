#!/usr/bin/env python3
"""Генератор каталога инструментов: catalog/tools.yaml и docs/03-tool-catalog.md.
Источник правды — список TOOLS ниже. Правите здесь, затем: python3 tools/gen_catalog.py
Проверка данных: 14.12.2026 (сайты продуктов, GitHub API: звёзды, лицензия, дата последнего коммита).
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# verdict: core | pack-ru | optional | learn | watch | competitor | reject
# stage: когда подключать (v0.1 ... v1.0) или "-"
# Поля: id, name, url, category, license, self_host, verdict, stage, role, reason
TOOLS = [
 # ---------- Оркестрация и среда агентов ----------
 ("paperclip","Paperclip","https://paperclip.ing/","orchestration","MIT (122k★)","да, Docker/npx","core","v0.3",
  "Офис агентов: роли, задачи, расписания, бюджеты, журнал, экспорт компании",
  "Нужен, когда агенты должны работать по расписанию без вас. Образ Docker уже содержит opencode. Для профиля S не обязателен: его заменяет TRAE."),
 ("openworker","OpenWorker","https://openworker.com/","orchestration","не указана","Kubernetes/встраивание","reject","-",
  "Рантайм для встраивания агентов в приложения","Инфраструктура для разработчиков SaaS, избыточна для соло-предпринимателя."),
 ("linger","Linger","https://heylinger.com/","orchestration","своя (на базе Apache-2.0, перепродажа платно)","да, Docker Compose","watch","-",
  "Локальное рабочее пространство с агентом и памятью","Дублирует связку TRAE + Paperclip; лицензия запрещает перепродажу хостинга, что мешает продуктовой модели kit."),
 ("heycube","HeyCube","https://heycube.ai/","orchestration","закрытый","нет","reject","-",
  "Лента находок для агентов","Узкая функция, закрытый сервис."),
 ("moss","Moss","https://www.moss.dev/","orchestration","не указана","нет","reject","-",
  "Инфраструктура инференса и памяти","Уровень платформы для разработчиков агентов, не маркетинг."),
 ("vapi-network","vAPI Network","https://vapinetwork.ai/","orchestration","частично","частично","reject","-",
  "Ончейн-маркетплейс API за USDC","Криптоплатежи, не решает задач маркетинга."),
 ("openresearch","OpenResearch","https://openresearch.sh/","research","не указана","да","watch","-",
  "Харнесс для исследовательских агентов","Ориентирован на научные эксперименты; для рынка достаточно Perplexity и Scrapling."),
 ("webmcp-sites","awesome-webmcp-sites","https://github.com/LF3551/awesome-webmcp-sites","orchestration","MIT","-","watch","-",
  "Список сайтов с WebMCP","Справочник; полезен, когда российские площадки начнут отдавать инструменты агентам через WebMCP."),
 # ---------- Навыки и знания ----------
 ("marketingskills","Marketing Skills (coreyhaines31)","https://marketing-skills.com/","skills","MIT (66k★)","локально","core","v0.1",
  "53 маркетинговых навыка: офферы, цены, копирайтинг, запуск, аналитика","Основная библиотека методик. Ставим выборочно скриптом, а не все 53: лишние навыки засоряют контекст."),
 ("agency-agents","agency-agents","https://github.com/msitarzewski/agency-agents","skills","MIT (175k★)","локально","core","v0.1",
  "230+ шаблонов ролей агентов","Основа 8 ролей kit: материал переведён, сокращён и переработан, рынок задают пакеты. Лицензия MIT и автор указаны в NOTICE."),
 ("ai-marketing-skills","ai-marketing-skills (BrianRWagner)","https://github.com/BrianRWagner/ai-marketing-skills","skills","MIT (475★)","локально","optional","v0.4",
  "20 маркетинговых навыков","Частично пересекается с marketingskills. Брать отдельные навыки после чтения кода."),
 ("seo-skills","seo-skills (Illyism)","https://github.com/Illyism/seo-skills","seo","MIT (2.5k★)","локально","optional","v0.5",
  "32 SEO- и GEO-навыка","Хорошая база для SEO-агента. Заточен под Google Search Console; для Яндекса нужна адаптация в пакете market-ru."),
 ("claude-seo","claude-seo (AgriciDaniel)","https://trendshift.io/repositories/21053","seo","MIT","локально","optional","v0.5",
  "26 SEO-поднавыков и 19 агентов","Альтернатива seo-skills. Выбрать один из двух, чтобы не дублировать."),
 ("seobuild-onpage","SEOBuild Onpage","https://github.com/gbessoni/seobuild-onpage","seo","MIT (268★)","локально","optional","v0.5",
  "Агент для написания посадочных страниц под SEO и цитирование LLM","Полезен для статей и лендингов; англоязычная методика."),
 ("hire-your-mck","hire-your-mck","https://github.com/brianlee0113/hire-your-mck","skills","MIT (1.4k★)","локально","optional","v0.6",
  "Навык консалтинговых презентаций с источниками","Для стратегических документов и питчей клиентам kit."),
 ("socratic-tutor","socratic-tutor (Jane Street)","https://github.com/janestreet/agent_skills/blob/master/socratic-tutor/SKILL.md","skills","MIT","локально","core","v0.1",
  "Навык обучения вопросами","Идея обучения вопросами для навыка marketing-tutor, текст свой: объясняет владельцу маркетинг на его же задачах."),
 ("marketing-for-founders","Marketing for Founders","https://github.com/EdoStra/Marketing-for-Founders","learn","CC-BY-SA-4.0","-","learn","v0.1",
  "База знаний по маркетингу для основателей","Для вашего обучения. В продукт не копировать: CC-BY-SA требует ту же лицензию для производных материалов."),
 ("diagramdesign","Diagram Design","https://diagramdesign.dev/","content","MIT","локально","optional","v0.6",
  "Навык диаграмм в HTML/SVG","Инфографика для постов и курсов."),
 ("numerologist","Numerologist_skills","https://github.com/FANzR-arch/Numerologist_skills","skills","MIT","локально","reject","-",
  "Навыки китайской астрологии","Для ниши медитации это прямой риск: «эзотерические» формулировки под угрозой запрета рекламы."),
 ("minicoursegenerator","Mini Course Generator","https://minicoursegenerator.com/","content","закрытый","нет","reject","-",
  "Генератор онлайн-курсов","SaaS; курсы удобнее собирать в своём контуре."),
 # ---------- Исследования и тренды ----------
 ("scrapling","Scrapling","https://github.com/D4Vinci/Scrapling","research","BSD-3 (109k★)","да, Python + MCP","core","v0.2",
  "Сбор данных с сайтов, есть MCP","Бесплатная основа для анализа конкурентов и цен. Работает с любыми сайтами, включая российские."),
 ("firecrawl","Firecrawl","https://www.firecrawl.dev/","research","AGPL-3.0 (220k★)","да, но тяжело","optional","v0.4",
  "Веб-страницы в Markdown для LLM","Облачный тариф удобен на старте (бесплатные кредиты). Self-host тяжелее Scrapling."),
 ("last30days","last30days-skill","https://github.com/mvanhorn/last30days-skill","research","MIT (84k★)","локально","core","v0.6",
  "Поиск обсуждений за 30 дней: Reddit, X, YouTube, TikTok, HN","Глобальные тренды и мемы для дайджеста. VK и Telegram не покрывает: для них в пакете market-ru свой сборщик."),
 ("horizon","Horizon","https://github.com/Thysrael/Horizon","research","MIT (16k★)","да","core","v0.6",
  "Свой AI-радар новостей с ежедневной сводкой","Готовая основа ежедневного дайджеста трендов. Сводки на английском и китайском: русский добавляется промптом."),
 ("trends-checker","trends-checker","https://github.com/akvise/trends-checker","research","MIT (406★)","локально","optional","v0.6",
  "Google Trends из командной строки","Для рынка РФ Wordstat показательнее; репозиторий не обновлялся с апреля 2026."),
 ("growthradar","Growth Radar Audit","https://growthradar.app/audit","seo","закрытый","нет","optional","v0.2",
  "Бесплатный аудит сайта для поисковиков и AI-краулеров","Разовая проверка лендинга без регистрации."),
 ("zgadka","Zgadka","https://zgadka.com/en","seo","закрытый","нет","optional","v0.5",
  "GEO/SEO-аудит и мониторинг видимости в AI","Бесплатная проверка, полный отчёт $15. Использовать разово."),
 ("openseo","OpenSEO","https://openseo.so/","seo","MIT","да","watch","v0.5",
  "SEO-платформа с MCP","Открытый код, но данные по ключевым словам платные (кредиты). Сравнить с Wordstat + Вебмастером."),
 ("wope","Wope","https://wope.com/","seo","закрытый","нет","optional","-",
  "AI-аналитика Google Search Console","Только для пакета market-global."),
 ("align","Align","https://www.alignagent.online/","seo","закрытый","нет","reject","-",
  "SEO-агент, который присылает pull request","Идею (правки сайта через PR) повторяем сами в TRAE."),
 ("trendshift-drama","Trendshift: обзор short-drama инструментов","https://trendshift.io/signal/posts/15-of-48-open-source-ai-short-drama-production-tools-shipped-new-features-since-nov-9","research","-","-","learn","-",
  "Обзор 48 open-source инструментов коротких драм","Источник для наблюдения за видеоинструментами, не инструмент."),
 # ---------- Публикация и контент ----------
 ("postiz","Postiz","https://postiz.com/","content","AGPL-3.0 (44k★)","да, Docker","core","v0.4",
  "Планировщик публикаций в 34 площадки, есть API и MCP","Публикует в VK и Telegram (подтверждено в документации), агенты ставят посты в очередь, вы одобряете в календаре."),
 ("trypost","TryPost","https://trypost.it/en","content","AGPL-3.0","да","watch","-",
  "Планировщик соцсетей с агентами","Резерв к Postiz. Поддержку VK и Telegram нужно проверить."),
 ("decap","Decap CMS","https://decapcms.org/","site","MIT","да, Git","core","v0.5",
  "CMS для статических сайтов через Git","Подходит философии kit: агент пишет статью в Git, вы одобряете в редакторе, сайт пересобирается."),
 ("hyperelements","Hyper Elements","https://www.hyperelements.dev/","content","MIT","npm","optional","v0.5",
  "Письма, страницы, PDF и картинки из JSX","Шаблоны писем для listmonk и карточек для соцсетей."),
 ("creatosaurus","Creatosaurus","https://www.creatosaurus.io/","content","закрытый","нет","competitor","-",
  "Комбайн контента и планировщик","Закрытый SaaS. Ориентир функций для вашего продукта."),
 ("speedy","Speedy","https://speedybrand.io/","seo","закрытый","нет","competitor","-",
  "AI SEO и контент","Закрытый SaaS. Ориентир функций."),
 # ---------- Видео и изображения ----------
 ("remotion","Remotion","https://www.remotion.dev/","video","своя: бесплатно до 3 человек","да","optional","v0.6",
  "Видео из кода на React","Шаблонные ролики (цитата дня, анонс практики). Для клиентов kit крупнее 3 человек нужна платная лицензия."),
 ("hyperframes","HyperFrames Studio","https://hyperframes.studio/","video","движок Apache-2.0","десктоп","optional","v0.6",
  "Видеоредактор с агентом (HeyGen)","Бесплатный тариф с локальным экспортом."),
 ("autoclip","AutoClip","https://github.com/zhouxiaoka/autoclip","video","MIT (24k★)","да, есть MCP","optional","v0.6",
  "Нарезка длинного видео на клипы","Эфиры и записи практик в Shorts/Клипы VK. Лицензия удобнее, чем у neonclipping."),
 ("neonclipping","neonclipping","https://github.com/iamajmeena/neonclipping","video","AGPL-3.0 (3.6k★)","да","watch","-",
  "Нарезка клипов 9:16 с субтитрами","Аналог AutoClip с более строгой лицензией."),
 ("stickman","stickman-video-director","https://github.com/doorlessai/stickman-video-director","video","MIT (12k★)","локально","optional","v0.6",
  "Навык: сценарий в анимированное видео","Ролики без лица для объяснений."),
 ("video-explainer","video-explainer","https://github.com/petergyang/video-explainer","video","MIT (850★)","локально","optional","v0.6",
  "Минутный объясняющий ролик из темы","Для коротких объяснений практик."),
 ("openfilm","OpenFilm","https://openfilm.dev/","video","MIT","да","watch","-",
  "Видеоредактор для кодовых агентов","Молодой проект, наблюдать."),
 ("openmotion","OpenMotion","https://open-design.ai/motion/","video","не указана","да","watch","-",
  "Моушн-видео через агентов","Лицензия не указана; наблюдать."),
 ("openmontage","OpenMontage Studio","https://www.openmontage.video/","video","не указана","десктоп","watch","-",
  "Студия видео с агентами","Пока лист ожидания."),
 ("freevideo","FreeVideo","https://github.com/FlashML-org/FreeVideo","video","Apache-2.0 (6.3k★)","да, нужен GPU","watch","-",
  "Локальная генерация видео","Требует 8 ГБ видеопамяти; на MacBook Air с 16 ГБ общей памяти — проверить. Кандидат для домашнего сервера с GPU."),
 ("talkinghead","Ampixa talkinghead","https://ampixa.com/talkinghead/","video","Apache-2.0","да","optional","v0.6",
  "Говорящее видео из фото и аудио","Озвученные анонсы от лица ведущего. Только со своим лицом и с пометкой о синтезе."),
 ("comfyui","ComfyUI (Comfy)","https://comfy.org/","image","GPL-3.0 (151k★)","да","optional","v0.6",
  "Локальные пайплайны изображений и видео","Свои обложки без подписки; на ноутбуке медленно, лучше на сервере с GPU."),
 ("excalideo","Excalideo","https://excalideo.com/","video","закрытый","браузер","optional","-",
  "Бесплатный браузерный видеоредактор","Ручной монтаж без водяного знака."),
 ("revoyse","Revoyse","https://revoyse.com/","video","закрытый","десктоп","optional","-",
  "Анимированные объясняющие видео","Бесплатная версия с одним проектом."),
 ("higgsfield","Higgsfield","https://higgsfield.ai/","video","закрытый","нет","optional","-",
  "Облачная генерация видео и рекламы","Платно, оплата из РФ затруднена."),
 ("scenelle","Scenelle","https://scenelle.io/","video","закрытый","нет","reject","-",
  "Мультсериалы для Reels","Не наш формат."),
 ("creatify","Creatify","https://creatify.ai/","ads","закрытый","нет","reject","-",
  "AI-видеореклама","Ориентирован на западные рекламные системы."),
 ("vidau","VidAU","https://www.vidau.ai/","video","закрытый","нет","reject","-",
  "Генерация видео","Дублирует бесплатные варианты."),
 ("clipzula","Clipzula","https://www.clipzula.ai/","video","закрытый","нет","reject","-",
  "Онлайн-студия контента","Дублирует бесплатные варианты."),
 ("arcade","Arcade","https://www.arcade.software/","video","закрытый","нет","reject","-",
  "Видео для B2B SaaS","Не для B2C."),
 ("floik","Floik","https://www.floik.com/","video","закрытый","нет","reject","-",
  "Инструкции и демо из записи экрана","Не маркетинговая задача соло-предпринимателя."),
 ("virtube","VirTube","https://virtube.app/","video","закрытый","нет","learn","-",
  "Каталог AI-фильмов с промптами","Источник вдохновения, не инструмент."),
 ("openreel","openreel.video","https://openreel.video/","video","-","-","reject","-",
  "-","Домен истёк, продукта нет."),
 # ---------- Аналитика ----------
 ("posthog","PostHog","https://github.com/PostHog/posthog","analytics","MIT + EE (42k★)","да, но 4 vCPU / 16 ГБ","watch","-",
  "Продуктовая аналитика","Self-host официально не поддерживается и требует 16 ГБ ОЗУ. Облако хранит данные за рубежом. Для v1 берём Umami и Метрику."),
 ("dex","Dex","https://trydex.ai/","analytics","Apache-2.0","да","reject","-",
  "Агентная аналитическая инженерия (dbt)","Нужен при хранилище данных, у соло-предпринимателя его нет."),
 ("spendbaker","Spendbaker","https://spendbaker.com/","analytics","закрытый","нет","reject","-",
  "Учёт маркетингового бюджета","Достаточно таблицы и лимитов шлюза моделей."),
 # ---------- CRM и продажи ----------
 ("twenty","Twenty CRM","https://twenty.com/","crm","AGPL-3.0 (62k★)","да, Docker","optional","v0.5",
  "Открытая CRM","Хранит лиды у вас дома, что закрывает 152-ФЗ. На старте хватает таблицы; Twenty подключать, когда заявок больше 30 в месяц."),
 ("attio","Attio","https://attio.com/","crm","закрытый","нет","reject","-",
  "Облачная CRM","Персональные данные за рубежом."),
 ("linedesk","Linedesk","https://linedesk.ai/","crm","MIT","да","watch","-",
  "AI-ресепшионист для звонков","Телефония ориентирована на США."),
 ("messaging-quest","Messaging.Quest","https://www.messaging.quest/","crm","закрытый","нет","reject","-",
  "Холодные письма для SaaS","B2B-аутрич, не B2C."),
 ("transformer","Transformer","https://transformer.gg/","ads","закрытый","нет","reject","-",
  "Маркетплейс инфлюенсеров X и LinkedIn","Не российские площадки."),
 ("ahacreator","AhaCreator","https://www.ahacreator.com/","ads","закрытый","нет","reject","-",
  "Поиск инфлюенсеров","Нет российских площадок."),
 ("feedbear","FeedBear","https://www.feedbear.com/","feedback","закрытый","нет","reject","-",
  "Сбор отзывов","Отзывы собираем ботом и формой в своём контуре."),
 # ---------- Реклама (Россия) ----------
 ("mcp-yandex-direct","mcp-yandex-direct (Ask Ads)","https://github.com/askads/mcp-yandex-direct","ads","MIT","локально + удалённый read-only","pack-ru","v0.5",
  "MCP Яндекс Директа","Удалённый сервер только читает; локальный пишет в кабинет, тестировать в песочнице. Мало звёзд: читать код перед установкой."),
 ("mcp-yandex-metrica","mcp-yandex-metrica (Ask Ads)","https://github.com/askads/mcp-yandex-metrica","analytics","MIT","локально","pack-ru","v0.5",
  "MCP Яндекс Метрики","Трафик и цели для недельного отчёта."),
 ("mcp-yandex-wordstat","mcp-yandex-wordstat (Ask Ads)","https://github.com/askads/mcp-yandex-wordstat","research","MIT","локально","pack-ru","v0.2",
  "MCP Вордстата","Спрос и ниши. Первым запросом проверить, отдаёт ли API данные за даты после 7 октября 2026."),
 ("mcp-vk-ads","mcp-vk-ads (Ask Ads)","https://github.com/askads/mcp-vk-ads","ads","MIT","локально","pack-ru","v0.5",
  "MCP VK Рекламы","Полный доступ на запись: подключать позже и только с лимитами в кабинете."),
 ("frevana","Frevana","https://www.frevana.com/","ads","закрытый","нет","reject","-",
  "No-code агенты для Meta и Google Ads","Meta в РФ запрещена."),
 ("meta-automation","meta-automation","https://github.com/sunmughan/meta-automation","ads","MIT","локально","reject","-",
  "Автоматизация Threads и Instagram","Реклама в Instagram в РФ запрещена; автоматизация аккаунтов грозит блокировкой."),
 # ---------- Конкуренты будущего продукта ----------
 ("marsell","Marsell","https://getmarsell.com/","orchestration","закрытый","нет","competitor","-",
  "AI-агент маркетинга и продаж, $49 в месяц","Прямой конкурент вашего kit. Полезен как эталон функций и цены."),
 ("founderpal","FounderPal","https://founderpal.ai/","orchestration","закрытый","нет","competitor","-",
  "AI-ассистент маркетинга для основателей","Конкурент; изучить, какие задачи он закрывает."),
]

# Дополнения, которых не было в списке, но без которых ядро неполное
ADDED = [
 ("trae","TRAE","https://docs.trae.ai/ide/skills","runtime","закрытый, есть Pro","десктоп","core","v0.1",
  "Рабочее место и рантайм профиля S","Читает SKILL.md из .trae/skills и .agents/skills, субагентов из .trae/agents, правила .trae/rules и AGENTS.md, подключает MCP."),
 ("opencode","opencode","https://opencode.ai/docs/skills/","runtime","MIT (233k★)","да","core","v0.3",
  "Исполнитель агентов для расписаний и Paperclip","Нужен там, где TRAE не запускается без вас: ночные задачи, сервер."),
 ("litellm","LiteLLM Proxy","https://docs.litellm.ai/docs/simple_proxy","models","MIT + EE (65k★)","да, Docker","core","v0.3",
  "Шлюз моделей с бюджетами и запасными маршрутами","Агенты обращаются к псевдонимам strong/medium/cheap/local; поставщика (polza.ai, OpenRouter, Ollama) меняете в одном файле."),
 ("polza","polza.ai","https://polza.ai/docs/integracii/opencode","models","коммерческий","нет","pack-ru","v0.1",
  "Модели с оплатой в рублях","Поставщик моделей для пакета market-ru."),
 ("ollama","Ollama","https://ollama.com/","models","MIT","да","optional","v0.3",
  "Локальные модели","Обработка персональных данных без отправки наружу. На M5 с 16 ГБ разумно модели около 8–9 млрд параметров."),
 ("listmonk","listmonk","https://listmonk.app/docs/","email","AGPL-3.0 (25k★)","да, один бинарник","core","v0.4",
  "Рассылки и списки подписчиков","База подписчиков у вас, что закрывает 152-ФЗ. Postiz умеет публиковать в listmonk."),
 ("umami","Umami","https://umami.is/","analytics","MIT (41k★)","да, Docker","core","v0.3",
  "Лёгкая веб-аналитика","Универсальная замена PostHog для сайта; в пакете market-ru работает рядом с Метрикой."),
 ("activepieces","Activepieces","https://www.activepieces.com/","automation","MIT core + EE (26k★)","да, Docker","optional","v0.5",
  "Автоматизации без кода, 770+ интеграций, MCP","Выбран вместо n8n: лицензия MIT разрешает разворачивать для клиентов."),
 ("copier","Copier","https://github.com/copier-org/copier","templating","MIT","локально","optional","v1.0",
  "Шаблонизатор проектов с обновлением","Кандидат на механизм `mkit upgrade` для клиентских инстансов."),
 ("perplexity-computer","Perplexity Computer","https://www.perplexity.ai/","research","коммерческий (Pro)","облако","core","v0.1",
  "Глубокие исследования, сайты, изображения, документы","Задачи без доступа к кабинетам и персональным данным."),
]

VERDICT_RU = {
 "core":"Ядро","pack-ru":"Пакет РФ","optional":"Опционально","learn":"Для обучения",
 "watch":"Наблюдать","competitor":"Конкурент (ориентир)","reject":"Не брать"}

def rec(t, source):
    k = ["id","name","url","category","license","self_host","verdict","stage","role","reason"]
    d = dict(zip(k, t)); d["source"] = source; return d

def main():
    items = [rec(t,"list") for t in TOOLS] + [rec(t,"added") for t in ADDED]
    # YAML (JSON является подмножеством YAML; так файл читается и людьми, и скриптами)
    with open(os.path.join(ROOT,"catalog","tools.yaml"),"w") as f:
        f.write("# Каталог инструментов ai-marketing-kit. Генерируется tools/gen_catalog.py, руками не править.\n")
        f.write("# Проверено: 2026-12-14\n")
        f.write("tools:\n")
        for d in items:
            f.write("  - " + json.dumps(d, ensure_ascii=False) + "\n")
    order = ["core","pack-ru","optional","learn","watch","competitor","reject"]
    lines = ["# Каталог инструментов","",
     "Каталог собран 14 декабря 2026 года по списку из файла «Инструменты для анализа» (78 ссылок) и дополнен компонентами, без которых ядро kit неполное. "
     "Для каждого сайта прочитана главная страница, для GitHub-репозиториев взяты лицензия, число звёзд и дата последнего коммита через GitHub API. "
     "Машиночитаемая версия лежит в `catalog/tools.yaml`, а источник правды — `tools/gen_catalog.py`.","",
     "Статусы означают следующее. «Ядро» входит в эталонную сборку kit. «Пакет РФ» подключается только в проектах для российского рынка. "
     "«Опционально» подключается под задачу конкретного проекта. «Для обучения» нужно вам, а не агентам. «Наблюдать» — интересно, но пока сыро или неудобно по лицензии. "
     "«Конкурент» — закрытый продукт, на который стоит смотреть как на ориентир для вашего собственного kit. «Не брать» — не подходит для задачи.","",
     f"Итого из списка: {len(TOOLS)} позиций; добавлено: {len(ADDED)}.",""]
    from collections import Counter
    c = Counter(d["verdict"] for d in items if d["source"]=="list")
    lines.append("| Статус | Из списка |"); lines.append("|---|---|")
    for v in order: lines.append(f"| {VERDICT_RU[v]} | {c.get(v,0)} |")
    lines.append("")
    for v in order:
        group = [d for d in items if d["verdict"]==v]
        if not group: continue
        lines += [f"## {VERDICT_RU[v]}","", "| Инструмент | Лицензия | Self-host | Этап | Роль в kit | Почему |","|---|---|---|---|---|---|"]
        for d in group:
            mark = " (добавлен)" if d["source"]=="added" else ""
            lines.append(f"| [{d['name']}]({d['url']}){mark} | {d['license']} | {d['self_host']} | {d['stage']} | {d['role']} | {d['reason']} |")
        lines.append("")
    lines += ["## Лицензии и продуктовая модель","",
     "Каталог содержит кандидатов, а не перечень установленных зависимостей. Статус «Ядро» не означает обязательную установку для standalone. Перед поставкой проверьте версию, редакцию и условия передачи каждого компонента. См. [реестр лицензий](08-license-audit.md).",""]
    with open(os.path.join(ROOT,"docs","03-tool-catalog.md"),"w") as f:
        f.write("\n".join(lines))
    print(f"ok: {len(items)} инструментов", dict(c))

if __name__ == "__main__":
    main()
