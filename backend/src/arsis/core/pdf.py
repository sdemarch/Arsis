"""Shared look of the PDF documents: palette, text styles, ruled tables and page frame."""

import json
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle
from sqlalchemy.orm import Session

from arsis.generated.models import AppSetting

INK = colors.HexColor("#14211c")
MUTED = colors.HexColor("#5b6b65")
RULE = colors.HexColor("#d5ddd9")
BAND = colors.HexColor("#f1f5f3")
ACCENT = colors.HexColor("#1f7a5c")

_BASE = ParagraphStyle("base", fontName="Helvetica", fontSize=9, leading=12, textColor=INK)
STYLES = {
    "title": ParagraphStyle(
        "title", parent=_BASE, fontName="Helvetica-Bold", fontSize=18, leading=22
    ),
    "subtitle": ParagraphStyle("subtitle", parent=_BASE, textColor=MUTED, fontSize=9.5),
    "h2": ParagraphStyle(
        "h2",
        parent=_BASE,
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=15,
        spaceBefore=10,
        spaceAfter=5,
        textColor=ACCENT,
    ),
    "cell": ParagraphStyle("cell", parent=_BASE, fontSize=8, leading=10),
    "cell_bold": ParagraphStyle(
        "cell_bold", parent=_BASE, fontName="Helvetica-Bold", fontSize=8, leading=10
    ),
    "cell_small": ParagraphStyle("cell_small", parent=_BASE, fontSize=7.2, leading=8.8),
    "cell_muted": ParagraphStyle(
        "cell_muted", parent=_BASE, fontSize=7, leading=8.6, textColor=MUTED
    ),
    "kpi_label": ParagraphStyle(
        "kpi_label", parent=_BASE, fontSize=7.5, leading=9, textColor=MUTED
    ),
    "kpi_value": ParagraphStyle(
        "kpi_value", parent=_BASE, fontName="Helvetica-Bold", fontSize=13, leading=16
    ),
    "note": ParagraphStyle("note", parent=_BASE, fontSize=7.5, leading=10, textColor=MUTED),
    "right": ParagraphStyle("right", parent=_BASE, fontSize=8, leading=10, alignment=TA_RIGHT),
}

MARGIN = 14 * mm
# SimpleDocTemplate's frame keeps 6pt of padding on each side: tables use the width inside it.
FRAME_PADDING = 6


def paragraph(text: str, style: str = "cell") -> Paragraph:
    return Paragraph(escape(text), STYLES[style])


def italian_date(iso: str) -> str:
    """``YYYY-MM-DD[...]`` as ``DD/MM/YYYY``."""
    year, month, day = iso[:10].split("-")
    return f"{day}/{month}/{year}"


def organization_name(session: Session) -> str:
    setting = session.get(AppSetting, "organization.name")
    if setting is None:
        return ""
    try:
        value = json.loads(setting.value)
    except json.JSONDecodeError:
        return ""
    return value.strip() if isinstance(value, str) else ""


def ruled_table(
    data: list[list[Any]],
    widths: list[float],
    *,
    numeric_from: int,
    total_row: bool = False,
    repeat: int = 1,
) -> Table:
    """A ruled table with a tinted header; columns from ``numeric_from`` align right."""
    table = Table(data, colWidths=widths, repeatRows=repeat)
    commands: list[tuple[Any, ...]] = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.5),
        ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ("BACKGROUND", (0, 0), (-1, 0), BAND),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, RULE),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
        ("ALIGN", (numeric_from, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if total_row:
        commands += [
            ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8),
            ("LINEABOVE", (0, -1), (-1, -1), 0.8, INK),
            ("BACKGROUND", (0, -1), (-1, -1), BAND),
        ]
    table.setStyle(TableStyle(commands))
    return table


class _NumberedCanvas(Canvas):
    """Adds header and "Pagina x di y" once the total page count is known."""

    organization: str
    title: str
    generated_at: datetime

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._pages: list[dict[str, Any]] = []

    def showPage(self) -> None:  # noqa: N802 - ReportLab API
        self._pages.append(dict(self.__dict__))
        # ReportLab's "page x of y" recipe: defer drawing until the page count is known.
        self._startPage()  # type: ignore[attr-defined]

    def save(self) -> None:
        count = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._decorate(count)
            super().showPage()
        super().save()

    def _decorate(self, count: int) -> None:
        width, height = self._pagesize  # type: ignore[attr-defined]
        # Same edges as the content inside the frame.
        left_edge = MARGIN + FRAME_PADDING
        right = width - MARGIN - FRAME_PADDING
        self.saveState()
        self.setStrokeColor(RULE)
        self.setLineWidth(0.5)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(MUTED)
        if self.getPageNumber() > 1:
            left = " · ".join(part for part in (self.organization, self.title) if part)
            self.drawString(left_edge, height - 9 * mm, left)
            self.line(left_edge, height - 10.5 * mm, right, height - 10.5 * mm)
        self.line(left_edge, 10.5 * mm, right, 10.5 * mm)
        generated = self.generated_at.strftime("%d/%m/%Y alle %H:%M")
        self.drawString(left_edge, 7 * mm, f"Generato il {generated} con Arsis")
        self.drawRightString(right, 7 * mm, f"Pagina {self.getPageNumber()} di {count}")
        self.restoreState()


def numbered_canvas(organization: str, title: str, generated_at: datetime) -> type[_NumberedCanvas]:
    """Canvas class for ``doc.build(canvasmaker=...)``: running header and page numbers."""
    return type(
        "DocumentCanvas",
        (_NumberedCanvas,),
        {"organization": organization, "title": title, "generated_at": generated_at},
    )
