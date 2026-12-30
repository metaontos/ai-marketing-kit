# ADR-004. Activepieces вместо n8n

Статус: принято.

Контекст. Kit планируется использовать для клиентов. Лицензия n8n (Sustainable Use License) ограничивает использование в коммерческих услугах ([n8n License FAQ](https://docs.n8n.io/n8n-community-license/community-license/license-faq)).

Решение. Основной инструмент связок — Activepieces с ядром под MIT ([Activepieces](https://www.activepieces.com/solutions/open-source-developers)). n8n допустим только во внутреннем инстансе владельца.

Последствия. У Activepieces меньше готовых интеграций с российскими сервисами; недостающие связки пишутся как небольшие скрипты в TRAE.
