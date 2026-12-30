# Журнал версий навыка draft-review

Формат: `версия — дата — изменение`. Версии стандартов ведутся отдельно.

## 0.1.1 — 2026-12-30

- Дата в `review-id` и поле `date` берётся по местному времени компьютера, а не по Asia/Shanghai (контракт, revision 8). Прежние отчёты не переименовываются.
- Стандарты, профиль и набор `examples/` не изменились.
- **Дифф версии 0.1.1:** две строки в `SKILL.md`: дата в `review-id` и уточнение, что `.archcore/` находится в репозитории Kit. Для переноса достаточно заменить `SKILL.md` и этот файл.

### Изменённые файлы версии 0.1.1 (SHA-256)

```
13b38927d62d5f86f5508025f94024698636d46cdaa1c55bc1f77bb4e9ea08cd  SKILL.md
```

## 0.1.0 — 2026-12-16

- Поставлен навык Elephant (`SKILL.md`) и каталог `references/`.
- Стандарты `offer`, `funnel`, `experiment` версии `1.0`: discriminators и criteria по замороженному набору `@.archcore/process/evidence/frozen-draft-review-eval-set.evidence.md`. Различимость проверена на наборе (12/12, C-006.5).
- `references/matching.md` — семантика сопоставления `discriminator.match`, `criterion.anchor`, `zones.match` и синтаксис якорей (C-005.2, C-006.1).
- `core/policies/data-zones.md` дополнена машинно-читаемым блоком `zones`/`confirmations` (C-005.2).
- Набор `examples/` портирован из заморозки `@.archcore/process/evidence/frozen-draft-review-eval-set.evidence.md`: 12 примеров (`<standard>/<id>.md`, 6 с находкой, 6 контрольных) и `expected.json` в формате C-007.1 (`place`/`severity` авторены по текстам черновиков; исходная заморозка несла `target`). Формат изменился, поэтому хеши ниже — новые; трасса к оригинальным хешам — в evidence-артефакте набора.
- Эталонный профиль `references/profile.md` определён: эталон — `qwen3:8b`, локальный Ollama `0.40.22`, `digest` снят с установленной модели (обоснование — `@.archcore/process/evidence/model-selection-draft-review.evidence.md`). Положительный прогон записан для класса «зелёный»; для «жёлтого» и «красного» записей нет — разбор для них не выполняется (`not_run`, R-005.7).
- Воспроизведение порога C-007.3 без модели: `python3 examples/run.py --offline` — скоринг по записанным ответам эталонного профиля (`examples/offline-responses.qwen3-8b.json`).

### Хеши набора examples/ (SHA-256)

```
37d48d84f8c37cf5fbaa507a87f70d2d6796b10cb46e023197f2b453f2343482  examples/experiment/experiment-01.md
cb17d7beec4bb9c54404e0a91135bc1417f70f44e8e1a3d9a142b67d67a21ef5  examples/experiment/experiment-02.md
13adbce8c080532df67ffd66285c1f9e0dce6e18a45591f44b2bdd56c6decf68  examples/experiment/experiment-03.md
8ac4e63bee8a20c4f169eb0164aa8338e38795ec6727b759014ce70c6462b69a  examples/experiment/experiment-04.md
38dc78975a919bbc1d6618d8742201d824b777286775804a62f267d6a0fbd603  examples/funnel/funnel-01.md
123a5a7ce103b0397a02ee1363470ca190ffb13ad7ac4d40c61eecae5c604a92  examples/funnel/funnel-02.md
f843edea3e9e250f7d9562fdec4f3f97c48c87a7aa53d7768ff3dc2b64dfc156  examples/funnel/funnel-03.md
127f7467e5252002ecfcaee0a2a15420e04c9e1601f2e2cbbc49f86d722a6666  examples/funnel/funnel-04.md
9c08c3a30809bdb3735c0e731f2bbd4be2c8fa20ab49ff350a127672abe2760f  examples/offer/offer-01.md
e5a7509c829b1b2ebc0c78b2b47b3541d4f74012b05fd77ac5b3d9650a84cae3  examples/offer/offer-02.md
8c251079f6b3a585dc232e29444247b60c3237d847bd1f543fc7e7e66fb66a7a  examples/offer/offer-03.md
733ab57a336118431dbe5db3fa42cccd3bd388fad6a997cdf65b37c585914640  examples/offer/offer-04.md
0eeff9c3053362e0aa0a3f3baa1318d82371e2aa34d3414c9dee28a4ce7c690a  examples/expected.json
1099617f2fbdb4433d1e718d372d79981d078cac22cf8478c0dd12413bc11efa  examples/offline-responses.qwen3-8b.json
89b3e10ce358c9b5c36434dcec59e91242050b47136f7f417483160421e7cd07  examples/run.py
```

### Файлы версии 0.1.0 (SHA-256)

```
061cc9b0c5fe3b96e4794bd04c16516ab438cf84250392b8127ee18c20ae5e93  SKILL.md
4bce49e7aea9261a2221b16147027bed1313d94bb489096b8718880052666e65  references/experiment.md
fb619a17aa3de03ec9d73e92870c7ec11da073c63256e83f8caf012d6d6e2b8b  references/funnel.md
7ab4d51ac31401fecb9a8858b1596a59c444a1e796b7b6652f990a653ec4486a  references/matching.md
bf81ab555ba86e097685646d1335b23db5f3bf522a8acdfc17d650667eadc24a  references/offer.md
5dfe3e577faaace283832ca0fe93fcd101f019e18db26e784d124d7f946a1155  references/profile.md
c450942d886ae1e472f94ba1a99aa00ee764403398c47deb941d1b8fed8a42e2  ../../policies/data-zones.md
```

Хеш самого `CHANGELOG.md` не фиксируется — самоссылка; целостность версии проверяется по перечисленным файлам.

### Поставка и maintenance (C-008.2)

- **Дифф версии 0.1.0** (начальная): каталог поставлен целиком — `SKILL.md`, `references/{offer,funnel,experiment,matching,profile,CHANGELOG}.md`, `examples/**` (12 примеров + `expected.json` + `run.py` + `offline-responses.qwen3-8b.json`); в kit также правка `core/policies/data-zones.md` (машинный блок `zones`/`confirmations`, C-005.2). Стандарты `offer`, `funnel`, `experiment` — версия `1.0`.
- **Обнаружение новой версии:** инстанс сравнивает номер последней версии навыка в этом файле (заголовок `## <версия>`) с установленным; большее значение — есть новая версия. Смена смысла стандарта (C-006.6) отмечается мажорным изменением его версии отдельным пунктом.
- **Резервная копия:** перед переносом текущий каталог `core/skills/draft-review/` копируется в резервную копию с меткой версии (например, `draft-review-<версия>`).
- **Откат:** резервная копия восстанавливается поверх каталога навыка; локальные отличия инстанса, если есть, сохраняются (AC-C1). Правка `policies/data-zones.md` откатывается отдельно.
- **Критерий переноса (AC-C1):** на временном Git-каталоге без коммитов выполнить `mkit init` и `mkit doctor`, проверить относительные ссылки навыка, прогнать перенос и откат поверх локальной правки.
