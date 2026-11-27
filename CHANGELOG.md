## [0.8.0] — 2026-11-27

### Added

- Нативный `kimi.plugin.json` и интерфейсные метаданные для установки через Kimi Work Plugin Builder.
- Ролевые агенты `legal-analyst`, `document-classifier` и `vision-ocr`.
- Встроенный `scripts/render_docx.py`: метаданные дела, Markdown-разметка, таблицы, атомарная запись и проверка DOCX.
- Read-only `scripts/check_dependencies.py`, локальная установка через `.venv`, `requirements.txt` и `requirements-dev.txt`.
- Unit-тесты DOCX и проверка совместимости со старыми vision-записями.

### Changed

- Плагин переведён на Kimi-only: команды вызывают плагинные навыки, а маршрутизация не задаёт конкретные модели.
- Все абсолютные пути исходного автора заменены `${KIMI_SKILL_DIR}` и относительными ссылками.
- `validate_opus_output.py` переименован в `validate_agent_output.py`; контракты OUTPUT сохранены.
- Новые vision-результаты используют `kimi-vision`; `haiku-vision` поддерживается для чтения старых дел.
- Установка зависимостей требует подтверждения и не использует глобальный `pip`, `sudo` или системный пакетный менеджер.
- README, архитектура, графика и smoke-инструкции обновлены для Kimi Work.

### Fixed

- `image_to_pdf.py` обрабатывает повреждённые изображения без traceback, сохраняет валидные страницы смешанного пакета и атомарно заменяет PDF.
- Основная JPEG-фикстура intake заменена валидным изображением; повреждённый OCR-образец сохранён отдельно.

### Removed

- Манифест Claude и пустой `.mcp.json`.
- Внешняя зависимость от `arbitrum-docx` и обязательные вызовы `Task(model=opus|haiku|sonnet)`.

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
