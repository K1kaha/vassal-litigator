---
name: legal-review
description: >
  Первичный правовой анализ дела с итогом в markdown и .docx. Используй, когда юрист
  просит «проанализировать дело», «сделать правовой анализ», «проверить сроки»,
  «оценить перспективы», «проверить досудебный порядок» или «дать правовую оценку».
  Ветка Ф5a: main оркестрирует, Opus-subagent делает анализ по контракту 3.1a,
  .docx собирается скриптом md_to_docx.py по контракту 3.2.
---

# legal-review — Первичный правовой анализ

Скилл работает по паттерну `main -> Opus-subagent -> scripts/md_to_docx.py` и следует контрактам из [shared/subagent-dispatch.md](../../shared/subagent-dispatch.md). Main не вставляет тексты документов inline: в субагентные вызовы передаются только абсолютные пути.

Итог Ф5a:
- markdown-оригинал: `.vassal/analysis/legal-review-YYYY-MM-DD.md`
- `.docx`: `.vassal/analysis/legal-review-YYYY-MM-DD.docx`

## Предусловия

- Существует `.vassal/case.yaml`.
- Существует `.vassal/index.yaml`.
- Есть хотя бы одно зеркало в `.vassal/mirrors/doc-*.md`.
- Доступен агент `vassal-litigator:vassal-analyst` (fallback — `Task` с `model: "opus"`).
- Доступен `python-docx` для `scripts/md_to_docx.py` (ставит `scripts/setup.sh`).

## Переменные сессии

Определи в начале:

- `today` = текущая дата `YYYY-MM-DD`
- `analysis_dir` = `<case_root>/.vassal/analysis`
- `md_path` = `{{analysis_dir}}/legal-review-{{today}}.md`
- `docx_path` = `{{analysis_dir}}/legal-review-{{today}}.docx`

## Фаза 1 — Preview (main)

1. Прочитай `.vassal/case.yaml` и `.vassal/index.yaml`.
2. Найди доступные источники:
   - `.vassal/mirrors/doc-*.md`
   - при наличии — предыдущие аналитические артефакты из `.vassal/analysis/*.md`
3. Если `.vassal/index.yaml` пуст, не содержит документов, или после сверки с `.vassal/mirrors/doc-*.md` не осталось ни одного доступного зеркала документа, верни `SKILL_UNAVAILABLE` с reason `no documents` и остановись без создания выходных файлов.
4. Покажи Сюзерену короткий preview:
   - какие файлы пойдут в контекст Opus-subagent;
   - что будет создано: `{{md_path}}` и `{{docx_path}}`;
   - что итог идёт по single-document ветке 3.1a с финальной строкой `READY_FOR_DOCX: analytical`.
5. Дождись подтверждения.

## Фаза 2 — Apply (main + Opus-subagent)

1. Перед любым `Task(...)` ещё раз проверь, что `.vassal/index.yaml` содержит документы и список доступных `.vassal/mirrors/doc-*.md` не пуст; если документов нет, верни `SKILL_UNAVAILABLE` с reason `no documents` и остановись без создания выходных файлов.
2. Собери prompt Opus-subagent строго по контрактам 3.0 и 3.1a:
   - `ROLE`: `Ты юрист-аналитик в скилле legal-review.`
   - `effort` (параметр вызова, не текст промпта): `high` по умолчанию или override из раздела «Effort» в [shared/subagent-dispatch.md](../../shared/subagent-dispatch.md).
   - `CONTEXT`:
     - `case_root`
     - абсолютные пути к `.vassal/case.yaml`, `.vassal/index.yaml`
     - абсолютные пути к `.vassal/mirrors/doc-*.md`
     - при наличии — абсолютные пути к `.vassal/analysis/*.md`
   - `TASK`:
     - выполнить первичный правовой анализ дела без галлюцинаций;
     - разобрать квалификацию, ключевые правовые вопросы, риски и итоговые выводы;
     - каждый юридический вывод оформлять в аудируемом формате из [shared/conventions.md](../../shared/conventions.md);
     - включить `## Схема сторон` с блоком ````mermaid```;
     - использовать только допустимые верхнеуровневые секции:
       - `## Квалификация`
       - `## Схема сторон`
       - `## Анализ`
       - `## Выводы`
   - `OUTPUT`: единый markdown; последняя строка строго `READY_FOR_DOCX: analytical`.
3. Вызови субагента (`Task`) с параметрами:
   - `subagent_type: "vassal-litigator:vassal-analyst"` (fallback — `"general-purpose"` с `model: "opus"`, см. контракт 3.0)
   - `effort`: значение из шага выше
   - `description`: 3-5 слов
4. Проверь OUTPUT через валидационный скрипт:
   - передай полный текст OUTPUT Opus-subagent в
     `python3 "$PLUGIN_ROOT/scripts/validate_opus_output.py" --skill legal-review --contract 3.1a --stdin`;
   - скрипт должен вернуть `valid=true`.
5. Если `valid=false`, ровно один раз перезапусти Opus-subagent с напоминанием о контракте 3.1a, обязательной структуре и маркере `READY_FOR_DOCX: analytical`, затем повтори валидацию тем же скриптом.
   Если и после retry `valid=false`, покажи `errors` и останови скилл.
6. Сохрани валидный markdown-оригинал как есть в `{{md_path}}`.
7. Подготовь аргументы `scripts/md_to_docx.py` по контракту 3.2:
   - `--in` = markdown (файл или `-` для stdin); финальную строку `READY_FOR_DOCX: analytical` скрипт снимает сам
   - `--doc-type` = `analytical`
   - `--case-yaml` = `<case_root>/.vassal/case.yaml`
   - `out_dir` = `{{analysis_dir}}`
   - `doc_name` = `legal-review-{{today}}.docx`
8. Запусти `python3 "$PLUGIN_ROOT/scripts/md_to_docx.py" --in <markdown | -> --out <out_dir>/<doc_name> --doc-type analytical --case-yaml <case_root>/.vassal/case.yaml --title "Первичный правовой анализ"`. Stdout — абсолютный путь к `.docx`; при ненулевом коде возврата покажи stderr и останови скилл (контракт 3.2).
9. Ожидаемый итог контракта 3.2: абсолютный путь к созданному `.docx`.

## Фаза 3 — Verify (main)

1. Проверь, что существуют:
   - `{{md_path}}`
   - `{{docx_path}}`
2. Прочитай `{{md_path}}` и проверь:
   - есть `## Схема сторон`;
   - есть блок ````mermaid```;
   - последняя строка строго `READY_FOR_DOCX: analytical`;
   - нет верхнеуровневых `## ` секций вне разрешённого списка.
3. Проверь `{{docx_path}}`:
   - файл существует;
   - файл не пустой.
4. Покажи Сюзерену короткое резюме:
   - путь к markdown-оригиналу;
   - путь к `.docx`;
   - перечень верхнеуровневых секций.

## Дисциплина

- Не использовать sidecar-изображения и отдельные графические preview.
- Не использовать markdown-only ветку 3.1c и не пропускать сборку `.docx` по контракту 3.2.
- Не вставлять тексты зеркал inline в prompt main.
- Не добавлять верхнеуровневые `## ` секции вне списка Ф5a.
- Не собирать `.docx` вручную в обход `scripts/md_to_docx.py`.

## Блокер

Если агент `vassal-analyst` недоступен, дважды возвращает невалидный OUTPUT, или скрипт `md_to_docx.py` (контракт 3.2) не смогла создать `.docx` даже после main-fallback:

- сообщи Сюзерену, какая именно проверка не прошла;
- не подменяй Opus-анализ или formatter ручной генерацией;
- не записывай частичный `.docx`.
