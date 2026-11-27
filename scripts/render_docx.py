#!/usr/bin/env python3
"""Render vassal-litigator Markdown output as a validated DOCX document."""

from __future__ import annotations

import argparse
import os
import re
import sys
import uuid
import zipfile
from pathlib import Path
from typing import Any

import yaml
from docx import Document
from docx.document import Document as DocumentObject
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

DOC_TYPES = ("analytical", "processual", "letter")
READY_RE = re.compile(r"^READY_FOR_DOCX:\s*(analytical|processual|letter)\s*$", re.IGNORECASE)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
ULIST_RE = re.compile(r"^\s*[-*+]\s+(.+)$")
OLIST_RE = re.compile(r"^\s*\d+[.)]\s+(.+)$")
TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$")
INLINE_RE = re.compile(r"(\*\*.+?\*\*|__.+?__|(?<!\*)\*[^*\n]+?\*(?!\*)|`[^`\n]+?`)")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


class RenderError(RuntimeError):
    pass


def _set_run_font(run, name: str = "Times New Roman", size: int = 14) -> None:
    run.font.name = name
    run.font.size = Pt(size)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)


def _configure_document(document: DocumentObject) -> None:
    section = document.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Mm(20)
    section.bottom_margin = Mm(20)
    section.left_margin = Mm(30)
    section.right_margin = Mm(15)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.first_line_indent = Mm(12.5)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(0)

    for style_name in ("List Bullet", "List Number"):
        style = styles[style_name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(14)
        style.paragraph_format.line_spacing = 1.5
        style.paragraph_format.space_after = Pt(0)

    for level in range(1, 7):
        style = styles[f"Heading {level}"]
        style.font.name = "Times New Roman"
        style.font.size = Pt(16 if level == 1 else 14)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.first_line_indent = Mm(0)
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.keep_with_next = True

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run()
    field_begin = OxmlElement("w:fldChar")
    field_begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    field_end = OxmlElement("w:fldChar")
    field_end.set(qn("w:fldCharType"), "end")
    run._r.extend((field_begin, instruction, field_end))
    _set_run_font(run, size=10)


def _add_inline(paragraph, text: str, *, base_italic: bool = False) -> None:
    text = LINK_RE.sub(lambda match: f"{match.group(1)} ({match.group(2)})", text)
    cursor = 0
    for match in INLINE_RE.finditer(text):
        if match.start() > cursor:
            run = paragraph.add_run(text[cursor:match.start()])
            run.italic = base_italic
            _set_run_font(run)
        token = match.group(0)
        run = paragraph.add_run(token[2:-2] if token.startswith(("**", "__")) else token[1:-1])
        run.bold = token.startswith(("**", "__"))
        run.italic = base_italic or token.startswith("*") and not token.startswith("**")
        if token.startswith("`"):
            _set_run_font(run, "Courier New", 11)
        else:
            _set_run_font(run)
        cursor = match.end()
    if cursor < len(text):
        run = paragraph.add_run(text[cursor:])
        run.italic = base_italic
        _set_run_font(run)


def _load_case(path: Path) -> dict[str, Any]:
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise RenderError(f"cannot read case metadata: {exc}") from exc
    if not isinstance(payload, dict):
        raise RenderError("case metadata must be a YAML mapping")
    nested = payload.get("case")
    return nested if isinstance(nested, dict) else payload


def _metadata_lines(case: dict[str, Any], doc_type: str) -> list[str]:
    court = case.get("court")
    number = case.get("number") or case.get("case_number")
    judge = case.get("judge")
    lines: list[str] = []
    if court:
        lines.append(str(court))
    if number:
        lines.append(f"Дело № {number}")
    if judge:
        lines.append(f"Судья: {judge}")

    parties = case.get("parties")
    if isinstance(parties, list):
        for party in parties:
            if not isinstance(party, dict) or not party.get("name"):
                continue
            role = party.get("role") or "Сторона"
            lines.append(f"{role}: {party['name']}")
    else:
        for key, default_role in (("our_client", "Наш клиент"), ("opponent", "Оппонент")):
            party = case.get(key)
            if isinstance(party, dict) and party.get("name"):
                lines.append(f"{party.get('role') or default_role}: {party['name']}")

    if doc_type == "letter":
        representative = case.get("representative")
        if isinstance(representative, dict) and representative.get("name"):
            lines.append(f"Представитель: {representative['name']}")
    return lines


def _add_metadata(document: DocumentObject, case: dict[str, Any], doc_type: str) -> None:
    lines = _metadata_lines(case, doc_type)
    if not lines:
        return
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Mm(0)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT if doc_type in {"processual", "letter"} else WD_ALIGN_PARAGRAPH.LEFT
    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        _set_run_font(run, size=12)
        if index < len(lines) - 1:
            run.add_break()


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _is_special(lines: list[str], index: int) -> bool:
    line = lines[index]
    stripped = line.strip()
    return bool(
        not stripped
        or stripped.startswith("```")
        or HEADING_RE.match(line)
        or ULIST_RE.match(line)
        or OLIST_RE.match(line)
        or stripped.startswith(">")
        or index + 1 < len(lines)
        and "|" in line
        and TABLE_SEPARATOR_RE.match(lines[index + 1])
    )


def _add_table(document: DocumentObject, rows: list[list[str]]) -> None:
    width = max(len(row) for row in rows)
    table = document.add_table(rows=len(rows), cols=width)
    table.style = "Table Grid"
    table.autofit = True
    for row_index, row in enumerate(rows):
        for column_index in range(width):
            cell = table.cell(row_index, column_index)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.first_line_indent = Mm(0)
            paragraph.paragraph_format.line_spacing = 1.0
            value = row[column_index] if column_index < len(row) else ""
            _add_inline(paragraph, value)
            for run in paragraph.runs:
                _set_run_font(run, size=11)
                if row_index == 0:
                    run.bold = True
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def _add_code_block(document: DocumentObject, language: str, code: list[str]) -> None:
    if language.lower() == "mermaid":
        caption = document.add_paragraph()
        caption.paragraph_format.first_line_indent = Mm(0)
        run = caption.add_run("Схема (исходный текст Mermaid):")
        run.bold = True
        _set_run_font(run, size=11)
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.first_line_indent = Mm(0)
    paragraph.paragraph_format.left_indent = Mm(5)
    paragraph.paragraph_format.line_spacing = 1.0
    run = paragraph.add_run("\n".join(code))
    _set_run_font(run, "Courier New", 10)


def _render_markdown(document: DocumentObject, markdown: str) -> None:
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    index = 0
    title_used = False
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped or stripped in {"---", "***", "___"}:
            index += 1
            continue
        if stripped.startswith("```"):
            language = stripped[3:].strip()
            code: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index])
                index += 1
            if index >= len(lines):
                raise RenderError("unclosed fenced code block")
            index += 1
            _add_code_block(document, language, code)
            continue
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2).strip()
            paragraph = document.add_paragraph(style=f"Heading {min(level, 6)}")
            is_title = not title_used
            if is_title:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                title_used = True
            _add_inline(paragraph, text)
            for run in paragraph.runs:
                run.bold = True
                _set_run_font(run, size=16 if is_title or level == 1 else 14)
            index += 1
            continue
        if index + 1 < len(lines) and "|" in line and TABLE_SEPARATOR_RE.match(lines[index + 1]):
            rows = [_split_table_row(line)]
            index += 2
            while index < len(lines) and "|" in lines[index] and lines[index].strip():
                rows.append(_split_table_row(lines[index]))
                index += 1
            _add_table(document, rows)
            continue
        bullet = ULIST_RE.match(line)
        numbered = OLIST_RE.match(line)
        if bullet or numbered:
            paragraph = document.add_paragraph(style="List Bullet" if bullet else "List Number")
            paragraph.paragraph_format.first_line_indent = Mm(0)
            _add_inline(paragraph, (bullet or numbered).group(1))
            index += 1
            continue
        if stripped.startswith(">"):
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.first_line_indent = Mm(0)
            paragraph.paragraph_format.left_indent = Mm(10)
            _add_inline(paragraph, stripped[1:].lstrip(), base_italic=True)
            index += 1
            continue

        paragraph_lines = [line.strip()]
        index += 1
        while index < len(lines) and not _is_special(lines, index):
            paragraph_lines.append(lines[index].strip())
            index += 1
        paragraph = document.add_paragraph()
        _add_inline(paragraph, "\n".join(paragraph_lines))


def _strip_ready_marker(markdown: str, doc_type: str) -> str:
    lines = markdown.rstrip().splitlines()
    if not lines:
        raise RenderError("Markdown input is empty")
    match = READY_RE.fullmatch(lines[-1].strip())
    if match:
        actual_type = match.group(1).lower()
        if actual_type != doc_type:
            raise RenderError(f"READY_FOR_DOCX type mismatch: expected {doc_type}, got {actual_type}")
        lines.pop()
    if any(READY_RE.fullmatch(line.strip()) for line in lines):
        raise RenderError("READY_FOR_DOCX is allowed only once as the last non-empty line")
    body = "\n".join(lines).strip()
    if not body:
        raise RenderError("Markdown body is empty")
    return body


def render(markdown_path: Path, output_path: Path, case_path: Path, doc_type: str) -> None:
    try:
        markdown = markdown_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RenderError(f"cannot read Markdown input: {exc}") from exc
    body = _strip_ready_marker(markdown, doc_type)
    case = _load_case(case_path)

    document = Document()
    _configure_document(document)
    _add_metadata(document, case, doc_type)
    _render_markdown(document, body)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(f".{output_path.name}.{uuid.uuid4().hex}.tmp")
    try:
        document.save(temporary)
        with zipfile.ZipFile(temporary) as archive:
            corrupt_member = archive.testzip()
            if corrupt_member:
                raise RenderError(f"corrupt DOCX member: {corrupt_member}")
        validated = Document(temporary)
        if not validated.paragraphs and not validated.tables:
            raise RenderError("generated DOCX has no content")
        os.replace(temporary, output_path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Render legal Markdown as a validated DOCX file.")
    parser.add_argument("--input", required=True, type=Path, help="UTF-8 Markdown input")
    parser.add_argument("--output", required=True, type=Path, help="DOCX output path")
    parser.add_argument("--doc-type", required=True, choices=DOC_TYPES)
    parser.add_argument("--case", required=True, type=Path, help="Path to .vassal/case.yaml")
    args = parser.parse_args()

    try:
        if args.input.resolve() == args.output.resolve():
            raise RenderError("input and output paths must differ")
        render(args.input, args.output, args.case, args.doc_type)
    except (RenderError, OSError, ValueError, yaml.YAMLError) as exc:
        print(f"render_docx: {exc}", file=sys.stderr)
        return 1
    print(str(args.output.resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
