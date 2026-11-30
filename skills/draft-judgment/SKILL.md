---
name: draft-judgment
description: >
  Проект судебного акта по single-document ветке Ф5d. main оркестрирует,
  Opus-subagent готовит markdown по контракту 3.1a, .docx собирается
  скриптом md_to_docx.py по контракту 3.2.
---

# draft-judgment — Проект судебного акта

Скилл следует контрактам из [shared/subagent-dispatch.md](../../shared/subagent-dispatch.md). Итог ветки Ф5d для этого скилла: `.docx` в корне дела с processual-типом.

## Предусловия

- Существует `.vassal/case.yaml`.
- Существует `.vassal/index.yaml`.
- Есть хотя бы одно зеркало в `.vassal/mirrors/doc-*.md`.
- Доступен агент `vassal-litigator:vassal-analyst` (fallback — `Task` с `model: "opus"`).
- Доступен `python-docx` для `scripts/md_to_docx.py` (ставит `scripts/setup.sh`).

## Переменные сессии

Определи в начале:

- `today` = текущая дата `YYYY-MM-DD`
- `docx_path` = `<case_root>/{{today}} draft-judgment.docx`

## Фаза 1 — Preview (main)

1. Прочитай `.vassal/case.yaml` и `.vassal/index.yaml`.
2. Найди источники:
   - `.vassal/mirrors/doc-*.md`
   - при наличии — `.vassal/analysis/*.md`
   - при наличии — `hearings/*/analysis.md`
3. Если `.vassal/index.yaml` пуст, не содержит документов, или после сверки с `.vassal/mirrors/doc-*.md` не осталось ни одного доступного зеркала документа, верни `SKILL_UNAVAILABLE` с reason `no documents` и остановись без создания выходных файлов.
4. Покажи Сюзерену preview:
   - какие источники попадут в контекст;
   - что итог идёт по single-document ветке 3.1a;
   - что файл будет создан по пути `{{docx_path}}`.
5. Дождись подтверждения.

## Фаза 2 — Apply (main + Opus-subagent)

1. Перед любым `Task(...)` ещё раз проверь, что `.vassal/index.yaml` содержит документы и список доступных `.vassal/mirrors/doc-*.md` не пуст; если документов нет, верни `SKILL_UNAVAILABLE` с reason `no documents` и остановись без создания выходных файлов.
2. Собери prompt Opus-subagent по контрактам 3.0 и 3.1a:
   - `ROLE`: `Ты юрист-аналитик в скилле draft-judgment.`
   - `effort` (параметр вызова, не текст промпта): `high` по умолчанию или override из раздела «Effort» в [shared/subagent-dispatch.md](../../shared/subagent-dispatch.md).
   - `CONTEXT`:
     - `case_root`
     - абсолютные пути к `.vassal/case.yaml`, `.vassal/index.yaml`
     - абсолютные пути к `.vassal/mirrors/doc-*.md`
     - при наличии — абсолютные пути к `.vassal/analysis/*.md`
     - при наличии — абсолютные пути к `hearings/*/analysis.md`
   - `TASK`:
     - подготовить проект решения с учётом материалов дела и, если доступны, артефактов о стиле судьи;
     - использовать только допустимые верхнеуровневые секции:
       - `## Установил`
       - `## Оценка доказательств`
       - `## Правовая квалификация`
       - `## Постановил`
   - `OUTPUT`: единый markdown; последняя строка строго `READY_FOR_DOCX: processual`.
3. Вызови субагента (`Task`) с параметрами:
   - `subagent_type: "vassal-litigator:vassal-analyst"` (fallback — `"general-purpose"` с `model: "opus"`, см. контракт 3.0)
   - `effort`: значение из шага выше
   - `description`: 3-5 слов
4. Проверь OUTPUT через валидационный скрипт:
   - передай полный текст OUTPUT Opus-subagent в
     `python3 "$PLUGIN_ROOT/scripts/validate_opus_output.py" --skill draft-judgment --contract 3.1a --stdin`;
   - скрипт должен вернуть `valid=true`.
5. Если `valid=false`, ровно один раз перезапусти Opus-subagent с напоминанием о контракте 3.1a, допустимых секциях и обязательном `READY_FOR_DOCX: processual`, затем повтори валидацию тем же скриптом.
   Если и после retry `valid=false`, покажи `errors` и останови скилл.
6. Подготовь аргументы `scripts/md_to_docx.py` по контракту 3.2:
   - `--in` = markdown (файл или `-` для stdin); финальную строку `READY_FOR_DOCX: processual` скрипт снимает сам
   - `--doc-type` = `processual`
   - `--case-yaml` = `<case_root>/.vassal/case.yaml`
   - `out_dir` = `<case_root>`
   - `doc_name` = `{{today}} draft-judgment.docx`
7. Запусти `python3 "$PLUGIN_ROOT/scripts/md_to_docx.py" --in <markdown | -> --out <out_dir>/<doc_name> --doc-type processual --case-yaml <case_root>/.vassal/case.yaml --title "Проект решения"`. Stdout — абсолютный путь к `.docx`; при ненулевом коде возврата покажи stderr и останови скилл (контракт 3.2).

## Фаза 3 — Verify (main)

1. Проверь, что существует `{{docx_path}}`.
2. Проверь, что файл не пустой.
3. Если main сохраняет промежуточный markdown-артефакт или лог subagent-output, проверь, что там есть `READY_FOR_DOCX: processual`.
4. Покажи Сюзерену короткое резюме:
   - путь к `.docx`;
   - какие секции сформированы;
   - был ли использован fallback formatter-ветки.

## Дисциплина

- Не собирать `.docx` вручную в обход `scripts/md_to_docx.py`.
- Не добавлять верхнеуровневые `## ` секции вне списка Ф5d.
- Не использовать другие processual-ветки для `draft-judgment`.

## Блокер

Если агент `vassal-analyst` недоступен, дважды возвращает невалидный OUTPUT, или скрипт `md_to_docx.py` (контракт 3.2) не создаёт `.docx`:

- покажи Сюзерену конкретную ошибку;
- не подменяй проект решения ручной генерацией main;
- не записывай пустой или частичный `.docx`.
