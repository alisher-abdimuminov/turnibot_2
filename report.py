"""Rasm topshirmagan xodimlar hisoboti (PDF)."""

import html
from collections import defaultdict
from datetime import datetime
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from db import NO_DEPARTMENT, Employee

# Lotin (oʻ, gʻ) va kirill harflari uchun shrift
FONTS = Path(__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("DejaVu", FONTS / "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", FONTS / "DejaVuSans-Bold.ttf"))

TITLE = ParagraphStyle("title", fontName="DejaVu-Bold", fontSize=14, leading=19)
INFO = ParagraphStyle("info", fontName="DejaVu", fontSize=9, leading=13)
DEPARTMENT = ParagraphStyle(
    "department", fontName="DejaVu-Bold", fontSize=11, leading=15, spaceAfter=2 * mm
)
CELL = ParagraphStyle("cell", fontName="DejaVu", fontSize=9, leading=12)
HEAD = ParagraphStyle("head", parent=CELL, fontName="DejaVu-Bold")

TABLE_STYLE = TableStyle(
    [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ca3af")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
)


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(html.escape(text[:300]), style)


def _page_number(canvas, doc):
    canvas.setFont("DejaVu", 8)
    canvas.drawRightString(A4[0] - 15 * mm, 8 * mm, str(doc.page))


def build_report(missing: list[Employee], total: int) -> bytes:
    """Har bir bo'lim nomi va ostida rasm topshirmagan xodimlari jadvali."""
    departments: dict[str, list[Employee]] = defaultdict(list)
    for employee in missing:
        departments[employee.department].append(employee)

    story = [
        _p("Rasm topshirmagan xodimlar", TITLE),
        _p(f"Sana: {datetime.now():%d.%m.%Y %H:%M}", INFO),
        _p(
            f"Jami xodimlar: {total}, topshirgan: {total - len(missing)}, "
            f"topshirmagan: {len(missing)}",
            INFO,
        ),
    ]
    # Bo'limsizlar oxirida
    for name in sorted(departments, key=lambda n: (n == NO_DEPARTMENT, n.casefold())):
        employees = departments[name]
        rows = [[_p("№", HEAD), _p("Ism familiya", HEAD), _p("Lavozim", HEAD)]]
        rows += [
            [_p(str(i), CELL), _p(e.full_name, CELL), _p(e.position, CELL)]
            for i, e in enumerate(employees, 1)
        ]
        table = Table(rows, colWidths=[14 * mm, 88 * mm, 78 * mm], repeatRows=1)
        table.setStyle(TABLE_STYLE)
        story += [
            Spacer(1, 6 * mm),
            CondPageBreak(35 * mm),  # sarlavha jadvaldan ajralib qolmasin
            _p(f"{name} ({len(employees)})", DEPARTMENT),
            table,
        ]

    buffer = BytesIO()
    SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title="Rasm topshirmagan xodimlar",
    ).build(story, onFirstPage=_page_number, onLaterPages=_page_number)
    return buffer.getvalue()
