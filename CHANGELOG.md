## [0.8.0] — 2026-11-30

### Breaking

- Удалена зависимость от внешнего скилла `arbitrum-docx`. Контракт 3.2 больше не диспатчит Sonnet-subagent: `.docx` собирает main через встроенный скрипт.

### Added

- `scripts/md_to_docx.py` — детерминированная сборка `.docx` из markdown (python-docx): шапка суда и сторон из `case.yaml`, типы `processual` / `analytical` / `letter`, таблицы, списки, нумерация страниц, блок подписи представителя.
- `tests/unit/test_md_to_docx.py`.
- Агенты плагина `agents/vassal-analyst.md` (Opus, effort `high`) и `agents/vassal-clerk.md` (Haiku, effort `low`), оба только на чтение. Скиллы вызывают их как `vassal-litigator:vassal-analyst` / `vassal-litigator:vassal-clerk`; `general-purpose` с параметром `model` остался запасным вариантом.

### Changed

- `legal-review`, `build-position`, `prepare-hearing`, `draft-judgment`, `appeal`, `cassation` вызывают `scripts/md_to_docx.py` с явным заголовком документа.
- Секция THINKING («think hard» / «think harder» / «ultrathink») убрана из промптов субагентов: в актуальном Claude Code эти слова не управляют глубиной рассуждений. Вместо неё — параметр `effort` (дефолты по скиллам и override от пользователя — в `shared/subagent-dispatch.md`).
- Убрано допущение, что основная модель чата — Sonnet: «main-Sonnet» → «main» во всех скиллах и документации.

### Fixed

- Ссылки на `shared/` в SKILL.md были абсолютными путями машины автора — заменены на относительные.
- Префикс команд `/vassal-litigator-cc:` → `/vassal-litigator:`.
- Ошибки в справочниках `legal-review/references` (сроки по ТК и ГК, кассация в ВС, претензионный порядок).

---

## [0.7.0] — 2026-04-24

### Added

- `scripts/classify_ocr_quality.py` — единый классификатор OCR quality (вынесен из скиллов).
- `scripts/validate_opus_output.py` — валидатор OUTPUT-контрактов скиллов.
- `scripts/scan_case_state.py` — сканер файловой системы vs `index.yaml`.
- `scripts/prepare_intake_workdir.py` — распаковка входящих архивов + preview-OCR.
- `scripts/apply_intake_plan.py` — детерминированный apply для `intake` / `add-evidence` / `add-opponent`.

### Changed

- Детерминированная логика (парсинг, файловые операции, валидация) вынесена из SKILL.md в Python-скрипты; агенту оставлено только LLM-суждение.

### Fixed

- Восстановлено поле `name=vassal-litigator` в `.claude-plugin/plugin.json` (было сброшено при зачистке v0.6.0).
- Упрощён README: убраны устаревшие разделы про Codex.

---

## [0.6.0] — 2026-04-23

### Breaking

- Удалена зависимость на openai-codex / Codex CLI / `$CODEX_COMPANION`.
- Удалён скилл `visualize` — заменён inline Mermaid-блоками в `legal-review` / `build-position` / `timeline`.
- Удалён скилл `codex-invocation`.
- Контрольное xhigh-ревью аналитики больше не проводится (компенсация: `ultrathink` ключевое слово от пользователя).

### Added

- Новый скилл `reocr` — перепрогон OCR через Haiku vision.
- Команда `/vassal-litigator-cc:reocr [--force] [doc-NNN ...]`.
- Поле `ocr_quality` / `ocr_quality_reason` / `ocr_reattempted` в записях `index.yaml`.
- `shared/subagent-dispatch.md` — единый справочник Task-контрактов.
- `scripts/render_pages.py` — PDF/image → PNG для vision-OCR.

### Changed

- Все файловые скиллы (`intake` / `add-evidence` / `add-opponent` / `update-index`) — Sonnet-main + Haiku-subagent.
- Все аналитические скиллы с `.docx` (`legal-review` / `build-position` / `prepare-hearing` / `draft-judgment` / `appeal` / `cassation`) — Opus-subagent + Sonnet-subagent → `arbitrum-docx`.
- `timeline` / `analyze-hearing` — Opus-subagent.
- `catalog` — Sonnet-main + прямой вызов `scripts/generate_table.py`.

### Migration

- Существующие дела `v0.5.x` работают без миграционного скрипта. Поле `ocr_quality` отсутствует → трактуется как `ok`. Для простановки — прогнать `/vassal-litigator-cc:update-index`.
