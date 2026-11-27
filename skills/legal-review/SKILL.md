---
name: legal-review
description: >
  Первичный правовой анализ дела с итогом в markdown и .docx. Используй, когда юрист
  просит «проанализировать дело», «сделать правовой анализ», «проверить сроки»,
  «оценить перспективы», «проверить досудебный порядок» или «дать правовую оценку».
  Ветка Ф5a: основной агент оркестрирует, legal-analyst делает анализ по контракту 3.1a,
  встроенный DOCX formatter оформляет .docx по контракту 3.2.
---

# legal-review — Первичный правовой анализ

Скилл работает по паттерну `основной агент -> legal-analyst -> встроенный DOCX formatter` и следует контрактам из [shared/agent-dispatch.md](${KIMI_SKILL_DIR}/../../shared/agent-dispatch.md). Основной агент не вставляет тексты документов inline: в субагентные вызовы передаются только абсолютные пути.

Итог Ф5a:
- markdown-оригинал: `.vassal/analysis/legal-review-YYYY-MM-DD.md`
- `.docx`: `.vassal/analysis/legal-review-YYYY-MM-DD.docx`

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
- `analysis_dir` = `<case_root>/.vassal/analysis`
- `md_path` = `{{analysis_dir}}/legal-review-{{today}}.md`
- `docx_path` = `{{analysis_dir}}/legal-review-{{today}}.docx`

## Фаза 1 — Preview (основной агент)

1. Прочитай `.vassal/case.yaml` и `.vassal/index.yaml`.
2. Найди доступные источники:
   - `.vassal/mirrors/doc-*.md`
   - при наличии — предыдущие аналитические артефакты из `.vassal/analysis/*.md`
3. Если `.vassal/index.yaml` пуст, не содержит документов, или после сверки с `.vassal/mirrors/doc-*.md` не осталось ни одного доступного зеркала документа, верни `SKILL_UNAVAILABLE` с reason `no documents` и остановись без создания выходных файлов.
4. Покажи Сюзерену короткий preview:
   - какие файлы пойдут в контекст legal-analyst;
   - что будет создано: `{{md_path}}` и `{{docx_path}}`;
   - что итог идёт по single-document ветке 3.1a с финальной строкой `READY_FOR_DOCX: analytical`.
5. Дождись подтверждения.

## Фаза 2 — Apply (основной агент + legal-analyst + встроенный DOCX formatter)

1. Перед любым `Agent(...)` ещё раз проверь, что `.vassal/index.yaml` содержит документы и список доступных `.vassal/mirrors/doc-*.md` не пуст; если документов нет, верни `SKILL_UNAVAILABLE` с reason `no documents` и остановись без создания выходных файлов.
2. Собери prompt legal-analyst строго по контрактам 3.0 и 3.1a:
   - `ROLE`: `Ты юрист-аналитик в скилле legal-review.`
   - `CONTEXT`:
     - `case_root`
     - абсолютные пути к `.vassal/case.yaml`, `.vassal/index.yaml`
     - абсолютные пути к `.vassal/mirrors/doc-*.md`
     - при наличии — абсолютные пути к `.vassal/analysis/*.md`
   - `TASK`:
     - выполнить первичный правовой анализ дела без галлюцинаций;
     - разобрать квалификацию, ключевые правовые вопросы, риски и итоговые выводы;
     - каждый юридический вывод оформлять в аудируемом формате из [shared/conventions.md](${KIMI_SKILL_DIR}/../../shared/conventions.md);
     - включить `## Схема сторон` с блоком ````mermaid```;
     - использовать только допустимые верхнеуровневые секции:
       - `## Квалификация`
       - `## Схема сторон`
       - `## Анализ`
       - `## Выводы`
   - `OUTPUT`: единый markdown; последняя строка строго `READY_FOR_DOCX: analytical`.
3. Вызови `Agent` с параметрами:
   - `subagent_type: "legal-analyst"`
   - `description`: 3-5 слов
4. Проверь OUTPUT через валидационный скрипт:
   - передай полный текст OUTPUT legal-analyst в
     `"$PYTHON" "${KIMI_SKILL_DIR}/../../scripts/validate_agent_output.py" --skill legal-review --contract 3.1a --stdin`;
   - скрипт должен вернуть `valid=true`.
5. Если `valid=false`, ровно один раз перезапусти legal-analyst с напоминанием о контракте 3.1a, обязательной структуре и маркере `READY_FOR_DOCX: analytical`, затем повтори валидацию тем же скриптом.
   Если и после retry `valid=false`, покажи `errors` и останови скилл.
6. Сохрани валидный markdown-оригинал как есть в `{{md_path}}`.
7. Вызови встроенный DOCX formatter по контракту 3.2:
   ```bash
   "$PYTHON" "${KIMI_SKILL_DIR}/../../scripts/render_docx.py" --input "{{md_path}}" --output "{{docx_path}}" --doc-type analytical --case "<case_root>/.vassal/case.yaml"
   ```
8. Ожидаемый итог: скрипт возвращает абсолютный путь к созданному `.docx`.

## Фаза 3 — Verify (основной агент)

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
- Не использовать markdown-only ветку 3.1c и не пропускать встроенный DOCX formatter.
- Не вставлять тексты зеркал inline в prompt основной агент.
- Не добавлять верхнеуровневые `## ` секции вне списка Ф5a.
- Не заменять `встроенный DOCX formatter` ручной сборкой `.docx`.

## Блокер

Если дважды получен невалидный OUTPUT или formatter вернул ошибку:

- покажи Сюзерену конкретную причину;
- не создавай частичные итоговые файлы;
- не ослабляй контракт и не пропускай валидацию.

При недоступном делегировании выполни тот же контракт в основном агенте.
