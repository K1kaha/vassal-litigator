from pathlib import Path

import pytest
from docx import Document

from md_to_docx import build, main

CASE = {
    "number": "А40-1/2026",
    "court": "Арбитражный суд города Москвы",
    "judge": "Иванова И. И.",
    "parties": [
        {"role": "Истец", "name": "ООО «Ромашка»", "inn": "7701234567"},
        {"role": "Ответчик", "name": "ООО «Лютик»"},
    ],
    "representative": {"name": "Петров П. П.", "short_name": "П. П. Петров"},
}


def _text(path: Path) -> str:
    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.extend(c.text for c in row.cells)
    return "\n".join(parts)


def test_processual_has_header_title_and_signature(tmp_path):
    md = "## Ходатайство об отложении\n\nПрошу **отложить** заседание.\n\nREADY_FOR_DOCX: processual\n"
    out = build(md, tmp_path / "m.docx", None, CASE, None)
    text = _text(out)
    assert "В Арбитражный суд города Москвы" in text
    assert "Дело № А40-1/2026" in text
    assert "Истец: ООО «Ромашка»" in text
    assert "Ходатайство об отложении" in text
    assert "Прошу отложить заседание." in text
    assert "П. П. Петров" in text
    assert "READY_FOR_DOCX" not in text


def test_analytical_keeps_sections_when_title_given(tmp_path):
    md = "## Квалификация\nТекст.\n\n## Схема сторон\n```mermaid\ngraph TD\n A-->B\n```\n\nREADY_FOR_DOCX: analytical"
    out = build(md, tmp_path / "a.docx", None, CASE, "Первичный правовой анализ")
    text = _text(out)
    assert text.count("Квалификация") == 1
    assert "Первичный правовой анализ" in text
    assert "graph TD" not in text
    assert "В Арбитражный суд" not in text  # у аналитики нет шапки суда


def test_tables_and_lists(tmp_path):
    md = "## T\n\n1. первый\n- второй\n\n| A | B |\n|---|---|\n| x | y |\n"
    out = build(md, tmp_path / "t.docx", "letter", {}, None)
    text = _text(out)
    assert "1. первый" in text
    assert "— второй" in text
    assert "x" in text and "y" in text


def test_unknown_doc_type_rejected(tmp_path):
    with pytest.raises(ValueError):
        build("текст\nREADY_FOR_DOCX: memo", tmp_path / "x.docx", None, {}, None)


def test_cli_requires_docx_extension(tmp_path, capsys):
    src = tmp_path / "in.md"
    src.write_text("## T\nтекст", encoding="utf-8")
    assert main(["--in", str(src), "--out", str(tmp_path / "x.txt")]) == 1
    assert main(["--in", str(src), "--out", str(tmp_path / "x.docx")]) == 0
    assert capsys.readouterr().out.strip().endswith("x.docx")
