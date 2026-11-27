import subprocess
import sys
import zipfile
from pathlib import Path

import yaml
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH


SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "render_docx.py"


def _run(markdown: Path, output: Path, case: Path, doc_type: str = "analytical"):
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--input",
            str(markdown),
            "--output",
            str(output),
            "--doc-type",
            doc_type,
            "--case",
            str(case),
        ],
        text=True,
        capture_output=True,
    )


def _case(tmp_path: Path, *, nested: bool = True) -> Path:
    case_data = {
        "number": "А41-1234/2025",
        "court": "Арбитражный суд Московской области",
        "judge": "Иванова А. А.",
        "parties": [
            {"role": "Истец", "name": "ООО Ромашка"},
            {"role": "Ответчик", "name": "ООО Лютик"},
        ],
    }
    payload = {"case": case_data} if nested else {
        "case_number": case_data["number"],
        "court": case_data["court"],
        "our_client": {"role": "истец", "name": "ООО Ромашка"},
        "opponent": {"role": "ответчик", "name": "ООО Лютик"},
    }
    path = tmp_path / "case.yaml"
    path.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")
    return path


def test_render_docx_preserves_legal_markdown_and_metadata(tmp_path: Path):
    markdown = tmp_path / "analysis.md"
    markdown.write_text(
        """## Правовой анализ

По делу имеются **доказательства** и *процессуальные риски*.

### Документы
- Договор поставки
- Акт сверки

| Дата | Документ |
| --- | --- |
| 01.06.2025 | Договор |

> Требуется проверка юристом.

```mermaid
graph TD
A[Истец]-->B[Ответчик]
```

`Платёжное поручение № 17`
READY_FOR_DOCX: analytical
""",
        encoding="utf-8",
    )
    output = tmp_path / "analysis.docx"
    result = _run(markdown, output, _case(tmp_path))

    assert result.returncode == 0, result.stderr
    assert output.is_file()
    assert result.stdout.strip() == str(output.resolve())
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None

    document = Document(output)
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "Арбитражный суд Московской области" in text
    assert "Дело № А41-1234/2025" in text
    assert "Истец: ООО Ромашка" in text
    assert "Правовой анализ" in text
    assert "доказательства" in text
    assert "процессуальные риски" in text
    assert "Договор поставки" in text
    assert "Требуется проверка юристом" in text
    assert "graph TD" in text
    assert "READY_FOR_DOCX" not in text
    assert len(document.tables) == 1
    assert document.tables[0].cell(1, 1).text == "Договор"
    assert any(run.bold for run in document.paragraphs[2].runs if "доказательства" in run.text)
    code_paragraph = next(paragraph for paragraph in document.paragraphs if "graph TD" in paragraph.text)
    assert code_paragraph.alignment == WD_ALIGN_PARAGRAPH.LEFT
    assert "PAGE" in document.sections[0].footer._element.xml


def test_render_docx_accepts_legacy_case_schema(tmp_path: Path):
    markdown = tmp_path / "motion.md"
    markdown.write_text("## Ходатайство\nПросим приобщить документы.\nREADY_FOR_DOCX: processual\n", encoding="utf-8")
    output = tmp_path / "motion.docx"

    result = _run(markdown, output, _case(tmp_path, nested=False), "processual")

    assert result.returncode == 0, result.stderr
    text = "\n".join(paragraph.text for paragraph in Document(output).paragraphs)
    assert "истец: ООО Ромашка" in text
    assert "ответчик: ООО Лютик" in text


def test_type_mismatch_does_not_replace_existing_output(tmp_path: Path):
    markdown = tmp_path / "analysis.md"
    markdown.write_text("## Анализ\nТекст.\nREADY_FOR_DOCX: analytical\n", encoding="utf-8")
    output = tmp_path / "analysis.docx"
    output.write_bytes(b"existing-content")

    result = _run(markdown, output, _case(tmp_path), "processual")

    assert result.returncode != 0
    assert "type mismatch" in result.stderr
    assert output.read_bytes() == b"existing-content"
    assert list(tmp_path.glob("*.tmp")) == []


def test_unclosed_code_block_leaves_no_partial_docx(tmp_path: Path):
    markdown = tmp_path / "analysis.md"
    markdown.write_text("## Анализ\n```mermaid\ngraph TD\n", encoding="utf-8")
    output = tmp_path / "analysis.docx"

    result = _run(markdown, output, _case(tmp_path))

    assert result.returncode != 0
    assert "unclosed fenced code block" in result.stderr
    assert not output.exists()
