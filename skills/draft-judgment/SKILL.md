---
name: draft-judgment
description: >
  Проект судебного акта по single-document ветке Ф5d. основной агент оркестрирует,
  legal-analyst готовит markdown по контракту 3.1a, встроенный DOCX formatter оформляет
  .docx по контракту 3.2.
---

# draft-judgment — Проект судебного акта

Скилл следует контрактам из [shared/agent-dispatch.md](${KIMI_SKILL_DIR}/../../shared/agent-dispatch.md). Итог ветки Ф5d для этого скилла: `.docx` в корне дела с processual-типом.

## Python и зависимости

1. Выполни read-only проверку: `python3 "${KIMI_SKILL_DIR}/../../scripts/check_dependencies.py" --format json`.
2. Если `ready=true`, используй значение поля `python` как переменную `PYTHON` для всех скриптов навыка.
3. Если `ready=false`, покажи недостающие пакеты и попроси разрешения выполнить `bash "${KIMI_SKILL_DIR}/../../scripts/setup.sh"`. Не запускай установку без подтверждения. После установки повтори проверку.
4. Отсутствие необязательных системных утилит не блокирует весь навык: сообщи, какие форматы или операции будут недоступны.

## Предусловия

- Существует `.vassal/case.yaml`.
- Существует `.vassal/index.yaml`.
- Есть хотя бы одно зеркало в `.vassal/mirrors/doc-*.md`.
- Для отдельного контекста используй соответствующего Kimi-агента; при недоступном делегировании выполни тот же контракт в основном агенте.
- Доступны `${KIMI_SKILL_DIR}/../../scripts/render_docx.py` и Python-пакет `python-docx`.

## Переменные сессии

Определи в начале:

- `today` = текущая дата `YYYY-MM-DD`
- `docx_path` = `<case_root>/{{today}} draft-judgment.docx`

## Фаза 1 — Preview (основной агент)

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

## Фаза 2 — Apply (основной агент + legal-analyst + встроенный DOCX formatter)

1. Перед любым `Agent(...)` ещё раз проверь, что `.vassal/index.yaml` содержит документы и список доступных `.vassal/mirrors/doc-*.md` не пуст; если документов нет, верни `SKILL_UNAVAILABLE` с reason `no documents` и остановись без создания выходных файлов.
2. Собери prompt legal-analyst по контрактам 3.0 и 3.1a:
   - `ROLE`: `Ты юрист-аналитик в скилле draft-judgment.`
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
3. Вызови `Agent` с параметрами:
   - `subagent_type: "legal-analyst"`
   - `description`: 3-5 слов
4. Проверь OUTPUT через валидационный скрипт:
   - передай полный текст OUTPUT legal-analyst в
     `"$PYTHON" "${KIMI_SKILL_DIR}/../../scripts/validate_agent_output.py" --skill draft-judgment --contract 3.1a --stdin`;
   - скрипт должен вернуть `valid=true`.
5. Если `valid=false`, ровно один раз перезапусти legal-analyst с напоминанием о контракте 3.1a, допустимых секциях и обязательном `READY_FOR_DOCX: processual`, затем повтори валидацию тем же скриптом.
   Если и после retry `valid=false`, покажи `errors` и останови скилл.
6. Сохрани валидный OUTPUT во временный Markdown-файл внутри `.vassal/work/`.
7. Вызови встроенный DOCX formatter по контракту 3.2:
   ```bash
   "$PYTHON" "${KIMI_SKILL_DIR}/../../scripts/render_docx.py" --input "<markdown_path>" --output "{{docx_path}}" --doc-type processual --case "<case_root>/.vassal/case.yaml"
   ```
   После успешной проверки DOCX удали временный Markdown-файл.

## Фаза 3 — Verify (основной агент)

1. Проверь, что существует `{{docx_path}}`.
2. Проверь, что файл не пустой.
3. Если основной агент сохраняет промежуточный markdown-артефакт или лог subagent-output, проверь, что там есть `READY_FOR_DOCX: processual`.
4. Покажи Сюзерену короткое резюме:
   - путь к `.docx`;
   - какие секции сформированы;
   - успешно ли завершилась проверка DOCX.

## Дисциплина

- Не оформлять `.docx` вручную вне `встроенный DOCX formatter`.
- Не добавлять верхнеуровневые `## ` секции вне списка Ф5d.
- Не использовать другие processual-ветки для `draft-judgment`.

## Блокер

Если дважды получен невалидный OUTPUT или formatter вернул ошибку:

- покажи Сюзерену конкретную причину;
- не создавай частичные итоговые файлы;
- не ослабляй контракт и не пропускай валидацию.

При недоступном делегировании выполни тот же контракт в основном агенте.
