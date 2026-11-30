#!/usr/bin/env python3
"""md_to_docx.py — детерминированное оформление markdown в .docx (контракт 3.2).

Заменяет внешний скилл arbitrum-docx. Работает только на python-docx и PyYAML,
которые уже ставит scripts/setup.sh.

Использование:
    python3 md_to_docx.py --in body.md --out /abs/path/doc.docx \
        --doc-type processual|analytical|letter \
        [--case-yaml /abs/path/.vassal/case.yaml] [--title "Заголовок"]

    Вместо --in можно передать markdown через stdin (--in -).

Поведение:
    - финальная строка `READY_FOR_DOCX: <type>` снимается, если она есть;
      если --doc-type не задан, тип берётся из неё;
    - заголовок документа: --title (тело не меняется); без него — первая
      строка, если это `# `/`## `-заголовок (тогда она убирается из тела);
    - processual: «шапка» суда и сторон справа по case.yaml, заголовок по центру,
      абзацный отступ 1,25 см, блок подписи представителя;
    - analytical: заголовок, строка с номером дела и судом, без шапки и подписи;
    - letter: заголовок и тело, без шапки суда;
    - блоки ```mermaid заменяются пометкой (схема остаётся в markdown-оригинале).

Вывод: ЕДИНСТВЕННАЯ строка — абсолютный путь к созданному .docx.
Код возврата 0 — успех; 1 — ошибка входа; 2 — нет python-docx.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt
except ImportError:  # pragma: no cover
    print("ERROR: python-docx не установлен (pip install python-docx)", file=sys.stderr)
    sys.exit(2)

DOC_TYPES = ("processual", "analytical", "letter")
READY_RE = re.compile(r"^\s*READY_FOR_DOCX:\s*(\w+)\s*$")
FONT = "Times New Roman"
BODY_PT = {"processual": 14, "analytical": 12, "letter": 12}


# ---------------------------------------------------------------- case.yaml

def load_case(path: str | None) -> dict:
    if not path:
        return {}
    p = Path(path)
    if not p.is_file():
        return {}
    try:
        import yaml
    except ImportError:
        return {}
    with p.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        return {}
    case = data.get("case", data)
    # совместимость со старой плоской схемой (case_number на верхнем уровне)
    if not case.get("number") and case.get("case_number"):
        case["number"] = case["case_number"]
    return case


def _v(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def header_lines(case: dict) -> list[str]:
    """Шапка процессуального документа: суд, дело, судья, стороны, представитель."""
    lines: list[str] = []
    if _v(case.get("court")):
        lines.append(f"В {_v(case['court'])}")
    if _v(case.get("number")):
        lines.append(f"Дело № {_v(case['number'])}")
    if _v(case.get("judge")):
        lines.append(f"Судья {_v(case['judge'])}")
    for party in case.get("parties") or []:
        if not isinstance(party, dict) or not _v(party.get("name")):
            continue
        lines.append("")
        lines.append(f"{_v(party.get('role')) or 'Сторона'}: {_v(party['name'])}")
        ids = []
        if _v(party.get("inn")):
            ids.append(f"ИНН {_v(party['inn'])}")
        if _v(party.get("ogrn")):
            ids.append(f"ОГРН {_v(party['ogrn'])}")
        if ids:
            lines.append(", ".join(ids))
        if _v(party.get("address")):
            lines.append(f"Адрес: {_v(party['address'])}")
    rep = case.get("representative") or {}
    if isinstance(rep, dict) and _v(rep.get("name")):
        lines.append("")
        lines.append(f"Представитель: {_v(rep['name'])}")
        if _v(rep.get("power_of_attorney")):
            lines.append(f"({_v(rep['power_of_attorney'])})")
        contacts = [x for x in (_v(rep.get("phone")), _v(rep.get("email"))) if x]
        if contacts:
            lines.append(", ".join(contacts))
    return lines


# ---------------------------------------------------------------- inline md

INLINE_RE = re.compile(
    r"(\*\*[^*]+\*\*|__[^_]+__|\*[^*\s][^*]*\*|_[^_\s][^_]*_|`[^`]+`|\[[^\]]+\]\([^)]+\))"
)


def add_inline(paragraph, text: str, size: int, bold: bool = False) -> None:
    for chunk in INLINE_RE.split(text):
        if not chunk:
            continue
        b, i, mono = bold, False, False
        if (chunk.startswith("**") and chunk.endswith("**")) or (
            chunk.startswith("__") and chunk.endswith("__")
        ):
            chunk, b = chunk[2:-2], True
        elif chunk.startswith("`") and chunk.endswith("`"):
            chunk, mono = chunk[1:-1], True
        elif chunk.startswith("[") and "](" in chunk and chunk.endswith(")"):
            chunk = chunk[1 : chunk.index("](")]
        elif len(chunk) > 2 and chunk[0] in "*_" and chunk[-1] == chunk[0]:
            chunk, i = chunk[1:-1], True
        run = paragraph.add_run(chunk)
        run.bold, run.italic = b, i
        run.font.size = Pt(size)
        run.font.name = "Courier New" if mono else FONT


# ---------------------------------------------------------------- document

def setup_document(doc_type: str):
    doc = Document()
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(1.5)
    sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(BODY_PT[doc_type])
    rpr = normal.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), FONT)
    pf = normal.paragraph_format
    pf.space_before, pf.space_after = Pt(0), Pt(0)
    pf.line_spacing = 1.0 if doc_type == "processual" else 1.15
    _add_page_number(sec)
    return doc


def _add_page_number(section) -> None:
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)


def body_paragraph(doc, doc_type: str, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True):
    p = doc.add_paragraph()
    p.alignment = align
    if indent and doc_type == "processual":
        p.paragraph_format.first_line_indent = Cm(1.25)
    p.paragraph_format.space_after = Pt(0 if doc_type == "processual" else 6)
    return p


def add_heading(doc, text: str, level: int, size: int) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if level <= 1 else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    add_inline(p, text, size + (2 if level <= 1 else 0), bold=True)


def add_table(doc, rows: list[list[str]], size: int) -> None:
    header, data = rows[0], rows[1:]
    ncols = max(len(r) for r in rows)
    table = doc.add_table(rows=0, cols=ncols)
    table.style = "Table Grid"
    for r_i, row in enumerate([header] + data):
        cells = table.add_row().cells
        for c_i in range(ncols):
            cell_text = row[c_i] if c_i < len(row) else ""
            par = cells[c_i].paragraphs[0]
            add_inline(par, cell_text, size - 1, bold=(r_i == 0))
    doc.add_paragraph()


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def render_markdown(doc, lines: list[str], doc_type: str) -> None:
    size = BODY_PT[doc_type]
    i, n = 0, len(lines)
    while i < n:
        line = lines[i].rstrip()
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # fenced code / mermaid
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            j = i + 1
            block = []
            while j < n and not lines[j].strip().startswith("```"):
                block.append(lines[j].rstrip("\n"))
                j += 1
            i = j + 1
            if lang == "mermaid":
                p = body_paragraph(doc, doc_type, WD_ALIGN_PARAGRAPH.LEFT, indent=False)
                r = p.add_run("[Схема приведена в markdown-оригинале документа]")
                r.italic, r.font.size = True, Pt(size - 1)
            else:
                for code_line in block:
                    p = body_paragraph(doc, doc_type, WD_ALIGN_PARAGRAPH.LEFT, indent=False)
                    r = p.add_run(code_line)
                    r.font.name, r.font.size = "Courier New", Pt(size - 2)
            continue

        # headings
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            add_heading(doc, m.group(2).strip(), len(m.group(1)) - 1, size)
            i += 1
            continue

        # horizontal rule
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped):
            i += 1
            continue

        # table
        if stripped.startswith("|") and i + 1 < n and re.match(
            r"^\|?\s*:?-{2,}", lines[i + 1].strip()
        ):
            rows = [split_row(stripped)]
            j = i + 2
            while j < n and lines[j].strip().startswith("|"):
                rows.append(split_row(lines[j]))
                j += 1
            add_table(doc, rows, size)
            i = j
            continue

        # blockquote
        if stripped.startswith(">"):
            p = body_paragraph(doc, doc_type, indent=False)
            p.paragraph_format.left_indent = Cm(1.0)
            text = re.sub(r"^>\s?(\[!\w+\]\s*)?", "", stripped)
            add_inline(p, text, size)
            for run in p.runs:
                run.italic = True
            i += 1
            continue

        # lists
        m = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(\[[ xX]\]\s+)?(.*)$", line)
        if m:
            depth = len(m.group(1).replace("\t", "    ")) // 2
            marker = m.group(2)
            bullet = "—" if marker in "-*+" else marker
            if m.group(3):
                bullet = "☑" if m.group(3).strip().lower() == "[x]" else "☐"
            p = body_paragraph(doc, doc_type, indent=False)
            p.paragraph_format.left_indent = Cm(1.25 + 0.75 * depth)
            p.paragraph_format.first_line_indent = Cm(-0.6)
            add_inline(p, f"{bullet} {m.group(4).strip()}", size)
            i += 1
            continue

        # paragraph: glue consecutive plain lines
        buf = [stripped]
        j = i + 1
        while j < n:
            nxt = lines[j].strip()
            if (
                not nxt
                or nxt.startswith(("#", "|", ">", "```"))
                or re.match(r"^([-*+]|\d+[.)])\s+", nxt)
            ):
                break
            buf.append(nxt)
            j += 1
        p = body_paragraph(doc, doc_type)
        add_inline(p, " ".join(buf), size)
        i = j


def signature_block(doc, case: dict, size: int) -> None:
    rep = case.get("representative") or {}
    if not isinstance(rep, dict):
        rep = {}
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    position = _v(rep.get("position")) or "Представитель"
    name = _v(rep.get("short_name")) or _v(rep.get("name")) or "________________"

    def plain(par, text, pt):
        run = par.add_run(text)
        run.font.name, run.font.size = FONT, Pt(pt)

    plain(p, f"{position}\t\t_______________ / {name}", size)
    if _v(rep.get("power_of_attorney")):
        plain(doc.add_paragraph(), _v(rep["power_of_attorney"]), size - 2)
    plain(doc.add_paragraph(), "«___» ____________ 20___ г.", size)


# ---------------------------------------------------------------- main

def build(md_text: str, out: Path, doc_type: str | None, case: dict, title: str | None) -> Path:
    lines = md_text.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if lines:
        m = READY_RE.match(lines[-1])
        if m:
            doc_type = doc_type or m.group(1)
            lines.pop()
    doc_type = doc_type or "analytical"
    if doc_type not in DOC_TYPES:
        raise ValueError(f"unknown doc_type: {doc_type}")
    size = BODY_PT[doc_type]

    if not title:
        # без --title заголовком становится первая строка, если это `#`/`##`
        first = next((k for k, ln in enumerate(lines) if ln.strip()), None)
        if first is not None:
            hm = re.match(r"^#{1,2}\s+(.*)$", lines[first].strip())
            if hm:
                title = hm.group(1).strip()
                del lines[first]
    title = title or "Документ"

    doc = setup_document(doc_type)

    if doc_type == "processual":
        for hl in header_lines(case):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(8.0)
            add_inline(p, hl, size - 1)
        doc.add_paragraph()

    add_heading(doc, title, 0, size)

    if doc_type == "analytical":
        meta = " — ".join(x for x in (
            f"Дело № {_v(case.get('number'))}" if _v(case.get("number")) else "",
            _v(case.get("court")),
        ) if x)
        if meta:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_inline(p, meta, size - 1)
            for r in p.runs:
                r.italic = True
            doc.add_paragraph()

    render_markdown(doc, lines, doc_type)

    if doc_type == "processual":
        signature_block(doc, case, size)

    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    return out.resolve()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--in", dest="inp", required=True, help="путь к markdown или '-' для stdin")
    ap.add_argument("--out", required=True, help="абсолютный путь к .docx")
    ap.add_argument("--doc-type", choices=DOC_TYPES)
    ap.add_argument("--case-yaml")
    ap.add_argument("--title")
    args = ap.parse_args(argv)

    if args.inp == "-":
        md_text = sys.stdin.read()
    else:
        src = Path(args.inp)
        if not src.is_file():
            print(f"ERROR: нет файла {src}", file=sys.stderr)
            return 1
        md_text = src.read_text(encoding="utf-8")
    if not md_text.strip():
        print("ERROR: пустой markdown", file=sys.stderr)
        return 1
    if not args.out.endswith(".docx"):
        print("ERROR: --out должен оканчиваться на .docx", file=sys.stderr)
        return 1
    try:
        path = build(md_text, Path(args.out), args.doc_type, load_case(args.case_yaml), args.title)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
