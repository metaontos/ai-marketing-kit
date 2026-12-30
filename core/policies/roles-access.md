# Матрица доступа ролей

| Роль | Реклама (кабинеты) | Аналитика | Спрос (Вордстат и аналоги) | Запись в файлы | Модель |
|---|---|---|---|---|---|
| Директор | чтение | чтение | чтение | output/, inbox/ | strong |
| Исследователь | нет | нет | чтение | research/, output/proposals | cheap + strong для выводов |
| Стратег | нет | чтение | чтение | products/, output/, inbox/ | strong |
| Контент-продюсер | нет | нет | нет | output/drafts, inbox/ | medium + strong для финала |
| Рекламщик | чтение (запись только L3) | чтение | чтение | products/*/campaigns, output/proposals, inbox/ | strong |
| Аналитик | чтение | чтение | нет | output/reports, products/*/metrics.md | cheap + strong |
| Комплаенс | нет | нет | нет | output/reports | strong |
| Наставник | нет | нет | нет | output/reports | strong |

Списки MCP для каждой роли — в поле `mcp` шапки `core/agents/<role>.md`. Имена серверов (`direct-ro`, `metrica-ro`, `wordstat`, `vk-ads-ro`, `umami-ro`, `scrapling`) сопоставляются с реальными серверами в пакете рынка. Если рантайм не умеет ограничивать MCP по агенту, первый месяц подключайте только серверы для чтения.
