"""PDF exports of the annual balance: the full report and a one-page summary."""

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Flowable,
    KeepInFrame,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from arsis.accounting.repository import AccountingRepository
from arsis.accounting.service import AccountingService
from arsis.generated.models import AppSetting

ZERO = Decimal("0.00")
ACCOUNT_LABELS = {"bank": "Banca", "cash": "Cassa"}
# Categories listed one by one on the summary page; the rest are grouped.
SUMMARY_CATEGORY_LIMIT = 8


@dataclass(frozen=True)
class AccountRow:
    label: str
    opening: Decimal
    income: Decimal
    expense: Decimal
    closing: Decimal


@dataclass(frozen=True)
class CategoryRow:
    name: str
    amount: Decimal
    share: Decimal  # percentage of the direction total


@dataclass(frozen=True)
class MovementRow:
    occurred_on: str
    account: str
    category: str
    subject: str
    description: str
    document: str | None
    income: Decimal | None
    expense: Decimal | None
    balance: Decimal  # running total of both accounts after this movement


@dataclass(frozen=True)
class MonthRow:
    month: int  # 1-12
    income: Decimal
    expense: Decimal

    @property
    def net(self) -> Decimal:
        return self.income - self.expense


MONTH_NAMES = (
    "Gennaio",
    "Febbraio",
    "Marzo",
    "Aprile",
    "Maggio",
    "Giugno",
    "Luglio",
    "Agosto",
    "Settembre",
    "Ottobre",
    "Novembre",
    "Dicembre",
)


@dataclass(frozen=True)
class BalanceReport:
    organization: str
    fiscal_year: int
    generated_at: datetime
    accounts: list[AccountRow]
    total: AccountRow
    income_categories: list[CategoryRow]
    expense_categories: list[CategoryRow]
    movements: list[MovementRow]
    months: list[MonthRow]

    @property
    def result(self) -> Decimal:
        """Surplus (positive) or deficit (negative) of the year."""
        return self.total.income - self.total.expense


def build_balance_report(
    session: Session,
    fiscal_year: int,
    *,
    service: AccountingService | None = None,
    repository: AccountingRepository | None = None,
    now: datetime | None = None,
) -> BalanceReport:
    """Figures of the year, the same as the Bilancio view, plus every movement in order."""
    service = service or AccountingService()
    repository = repository or AccountingRepository()
    summary = service.summarize(session, fiscal_year)
    accounts = [
        AccountRow(
            label=ACCOUNT_LABELS.get(row["account"], row["account"]),
            opening=Decimal(row["opening"]),
            income=Decimal(row["income"]),
            expense=Decimal(row["expense"]),
            closing=Decimal(row["closing"]),
        )
        for row in sorted(
            summary["accounts"],
            key=lambda row: (
                list(ACCOUNT_LABELS).index(row["account"])
                if row["account"] in ACCOUNT_LABELS
                else 99
            ),
        )
    ]
    total = AccountRow(
        label="Totale",
        opening=sum((row.opening for row in accounts), ZERO),
        income=sum((row.income for row in accounts), ZERO),
        expense=sum((row.expense for row in accounts), ZERO),
        closing=sum((row.closing for row in accounts), ZERO),
    )
    names = {
        category.id: category.name
        for category in repository.list_categories(session, include_archived=True)
    }

    def categories(direction: str, direction_total: Decimal) -> list[CategoryRow]:
        rows = [
            CategoryRow(
                name=names.get(item["category_id"], f"Categoria #{item['category_id']}"),
                amount=Decimal(item["amount"]),
                share=_share(Decimal(item["amount"]), direction_total),
            )
            for item in summary["categories"]
            if item["direction"] == direction
        ]
        return sorted(rows, key=lambda row: (-row.amount, row.name.casefold()))

    movements: list[MovementRow] = []
    balance = total.opening
    chronological = reversed(
        repository.list_movements(
            session,
            fiscal_year=fiscal_year,
            account=None,
            direction=None,
            category_id=None,
            person_id=None,
            course_id=None,
            search=None,
        )
    )
    for movement in chronological:
        amount = Decimal(movement.amount)
        income = amount if movement.direction == "income" else None
        expense = amount if movement.direction == "expense" else None
        balance += amount if income is not None else -amount
        movements.append(
            MovementRow(
                occurred_on=movement.occurred_on,
                account=ACCOUNT_LABELS.get(movement.account, movement.account),
                category=names.get(movement.category_id, f"Categoria #{movement.category_id}"),
                subject=movement.subject,
                description=movement.description,
                document=movement.document_reference,
                income=income,
                expense=expense,
                balance=balance,
            )
        )
    return BalanceReport(
        organization=_organization_name(session),
        fiscal_year=fiscal_year,
        generated_at=now or datetime.now(),
        accounts=accounts,
        total=total,
        income_categories=categories("income", total.income),
        expense_categories=categories("expense", total.expense),
        movements=movements,
        months=_months(movements),
    )


def _months(movements: list[MovementRow]) -> list[MonthRow]:
    """Income and expense of each month of the year, empty months included."""
    income = [ZERO] * 12
    expense = [ZERO] * 12
    for row in movements:
        index = int(row.occurred_on[5:7]) - 1
        income[index] += row.income or ZERO
        expense[index] += row.expense or ZERO
    return [MonthRow(month=i + 1, income=income[i], expense=expense[i]) for i in range(12)]


def _share(amount: Decimal, total: Decimal) -> Decimal:
    if total == 0:
        return ZERO
    return (amount * 100 / total).quantize(Decimal("0.1"))


def _organization_name(session: Session) -> str:
    setting = session.get(AppSetting, "organization.name")
    if setting is None:
        return ""
    try:
        value = json.loads(setting.value)
    except json.JSONDecodeError:
        return ""
    return value.strip() if isinstance(value, str) else ""


# Formatting ---------------------------------------------------------------------------


def euro(value: Decimal | None) -> str:
    """Italian currency format: 1.234,56 €."""
    if value is None:
        return ""
    text = f"{value.quantize(Decimal('0.01')):,.2f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".") + " €"


def _percent(value: Decimal) -> str:
    return f"{value:.1f}".replace(".", ",") + "%"


def _date(iso: str) -> str:
    year, month, day = iso[:10].split("-")
    return f"{day}/{month}/{year}"


def _generated(report: BalanceReport) -> str:
    return report.generated_at.strftime("%d/%m/%Y alle %H:%M")


# Styles -------------------------------------------------------------------------------

INK = colors.HexColor("#14211c")
MUTED = colors.HexColor("#5b6b65")
RULE = colors.HexColor("#d5ddd9")
BAND = colors.HexColor("#f1f5f3")
ACCENT = colors.HexColor("#1f7a5c")
INCOME = colors.HexColor("#1d7a4a")
EXPENSE = colors.HexColor("#b3261e")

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


def _p(text: str, style: str = "cell") -> Paragraph:
    return Paragraph(escape(text), STYLES[style])


def _grid(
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


def _kpis(report: BalanceReport, width: float) -> Table:
    result = report.result
    items = [
        ("Saldo iniziale", euro(report.total.opening), INK),
        ("Entrate", euro(report.total.income), INCOME),
        ("Uscite", euro(report.total.expense), EXPENSE),
        (
            "Avanzo" if result >= 0 else "Disavanzo",
            euro(abs(result)),
            INCOME if result >= 0 else EXPENSE,
        ),
        ("Saldo finale", euro(report.total.closing), INK if report.total.closing >= 0 else EXPENSE),
    ]
    cells = [
        [
            _p(label, "kpi_label"),
            Paragraph(
                f'<font color="{color.hexval().replace("0x", "#")}">{escape(value)}</font>',
                STYLES["kpi_value"],
            ),
        ]
        for label, value, color in items
    ]
    table = Table([cells], colWidths=[width / len(items)] * len(items))
    table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, RULE),
                ("LINEBEFORE", (1, 0), (-1, -1), 0.6, RULE),
                ("BACKGROUND", (0, 0), (-1, -1), BAND),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def _accounts_table(report: BalanceReport, width: float) -> Table:
    data: list[list[Any]] = [["Conto", "Saldo iniziale", "Entrate", "Uscite", "Saldo finale"]]
    for row in [*report.accounts, report.total]:
        data.append(
            [row.label, euro(row.opening), euro(row.income), euro(row.expense), euro(row.closing)]
        )
    first = width * 0.28
    rest = (width - first) / 4
    table = _grid(data, [first, rest, rest, rest, rest], numeric_from=1, total_row=True)
    table.setStyle(
        TableStyle(
            [
                ("TEXTCOLOR", (2, 1), (2, -1), INCOME),
                ("TEXTCOLOR", (3, 1), (3, -1), EXPENSE),
            ]
        )
    )
    return table


def _categories_table(
    rows: list[CategoryRow], total: Decimal, width: float, *, limit: int | None = None
) -> Table:
    shown = rows if limit is None or len(rows) <= limit else rows[: limit - 1]
    hidden = rows[len(shown) :]
    data: list[list[Any]] = [["Categoria", "Importo", "%"]]
    for row in shown:
        data.append([_p(row.name), euro(row.amount), _percent(row.share)])
    if hidden:
        amount = sum((row.amount for row in hidden), ZERO)
        data.append(
            [
                _p(f"Altre categorie ({len(hidden)})", "cell_muted"),
                euro(amount),
                _percent(_share(amount, total)),
            ]
        )
    if not rows:
        data.append([_p("Nessun movimento.", "cell_muted"), "", ""])
    data.append(["Totale", euro(total), "100,0%" if rows else ""])
    return _grid(data, [width * 0.56, width * 0.28, width * 0.16], numeric_from=1, total_row=True)


def _months_table(report: BalanceReport, width: float) -> Table:
    data: list[list[Any]] = [["Mese", "Entrate", "Uscite", "Differenza"]]
    for row in report.months:
        data.append(
            [MONTH_NAMES[row.month - 1], euro(row.income), euro(row.expense), euro(row.net)]
        )
    data.append(
        ["Totale", euro(report.total.income), euro(report.total.expense), euro(report.result)]
    )
    first = width * 0.31
    rest = (width - first) / 3
    table = _grid(data, [first, rest, rest, rest], numeric_from=1, total_row=True)
    commands: list[tuple[Any, ...]] = [
        ("TEXTCOLOR", (1, 1), (1, -1), INCOME),
        ("TEXTCOLOR", (2, 1), (2, -1), EXPENSE),
    ]
    nets = [*(month.net for month in report.months), report.result]
    for index, net in enumerate(nets, start=1):
        if net < 0:
            commands.append(("TEXTCOLOR", (3, index), (3, index), EXPENSE))
    table.setStyle(TableStyle(commands))
    return table


def _title_block(report: BalanceReport, title: str) -> list[Flowable]:
    subtitle = f"Esercizio dal 01/01/{report.fiscal_year} al 31/12/{report.fiscal_year}"
    flowables: list[Flowable] = []
    if report.organization:
        flowables.append(_p(report.organization.upper(), "subtitle"))
    flowables += [_p(title, "title"), _p(subtitle, "subtitle"), Spacer(1, 4 * mm)]
    return flowables


# Page decoration ----------------------------------------------------------------------

MARGIN = 14 * mm
# SimpleDocTemplate's frame keeps 6pt of padding on each side: tables use the width inside it.
FRAME_PADDING = 6


class _NumberedCanvas(Canvas):
    """Adds header and "Pagina x di y" once the total page count is known."""

    report: BalanceReport
    title: str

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
        width, height = A4
        # Same edges as the content inside the frame.
        left_edge = MARGIN + FRAME_PADDING
        right = width - MARGIN - FRAME_PADDING
        self.saveState()
        self.setStrokeColor(RULE)
        self.setLineWidth(0.5)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(MUTED)
        if self.getPageNumber() > 1:
            left = " · ".join(part for part in (self.report.organization, self.title) if part)
            self.drawString(left_edge, height - 9 * mm, left)
            self.line(left_edge, height - 10.5 * mm, right, height - 10.5 * mm)
        self.line(left_edge, 10.5 * mm, right, 10.5 * mm)
        self.drawString(left_edge, 7 * mm, f"Generato il {_generated(self.report)} con Arsis")
        self.drawRightString(right, 7 * mm, f"Pagina {self.getPageNumber()} di {count}")
        self.restoreState()


def _canvas_for(report: BalanceReport, title: str) -> type[_NumberedCanvas]:
    return type("ReportCanvas", (_NumberedCanvas,), {"report": report, "title": title})


def _document(buffer: BytesIO, report: BalanceReport, title: str) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"{title} {report.fiscal_year}",
        author=report.organization or "Arsis",
        creator="Arsis",
    )


# Documents ----------------------------------------------------------------------------


def full_report_pdf(report: BalanceReport) -> bytes:
    """Balance by account and category, then every movement of the year."""
    buffer = BytesIO()
    title = f"Bilancio {report.fiscal_year}"
    doc = _document(buffer, report, "Bilancio")
    width = doc.width - 2 * FRAME_PADDING
    story: list[Flowable] = [
        *_title_block(report, title),
        _kpis(report, width),
        _p("Conti", "h2"),
        _accounts_table(report, width),
        _p("Entrate per categoria", "h2"),
        _categories_table(report.income_categories, report.total.income, width),
        _p("Uscite per categoria", "h2"),
        _categories_table(report.expense_categories, report.total.expense, width),
        _p("Andamento mensile", "h2"),
        _months_table(report, width),
        _p(f"Prima nota ({len(report.movements)} movimenti)", "h2"),
        _p(
            "Movimenti in ordine di data. Il saldo è quello complessivo di Banca e Cassa "
            "dopo ogni movimento, a partire dal saldo iniziale.",
            "note",
        ),
        Spacer(1, 2 * mm),
        _movements_table(report, width),
    ]
    doc.build(story, canvasmaker=_canvas_for(report, title))
    return buffer.getvalue()


def _movements_table(report: BalanceReport, width: float) -> Flowable:
    if not report.movements:
        return _p("Nessun movimento registrato nell'esercizio.", "note")
    ratios = [0.085, 0.06, 0.15, 0.315, 0.09, 0.1, 0.1, 0.1]
    data: list[list[Any]] = [
        [
            "Data",
            "Conto",
            "Categoria",
            "Soggetto e descrizione",
            "Documento",
            "Entrate",
            "Uscite",
            "Saldo",
        ],
        ["", "", "", _p("Saldo iniziale", "cell_muted"), "", "", "", euro(report.total.opening)],
    ]
    for row in report.movements:
        detail = Paragraph(
            f"<b>{escape(row.subject)}</b><br/>"
            f'<font color="#5b6b65">{escape(row.description)}</font>',
            STYLES["cell_small"],
        )
        data.append(
            [
                _date(row.occurred_on),
                row.account,
                _p(row.category, "cell_small"),
                detail,
                _p(row.document or "", "cell_small"),
                euro(row.income),
                euro(row.expense),
                euro(row.balance),
            ]
        )
    data.append(
        [
            "",
            "",
            "",
            "Totale dell'esercizio",
            "",
            euro(report.total.income),
            euro(report.total.expense),
            euro(report.total.closing),
        ]
    )
    table = _grid(data, [width * ratio for ratio in ratios], numeric_from=5, total_row=True)
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 1), (-1, -2), "Helvetica", 7.2),
                ("TEXTCOLOR", (5, 1), (5, -1), INCOME),
                ("TEXTCOLOR", (6, 1), (6, -1), EXPENSE),
                ("BACKGROUND", (0, 1), (-1, 1), BAND),
            ]
        )
    )
    return table


def summary_pdf(report: BalanceReport) -> bytes:
    """The year at a glance on a single A4 page."""
    buffer = BytesIO()
    title = f"Riepilogo bilancio {report.fiscal_year}"
    doc = _document(buffer, report, "Riepilogo bilancio")
    width = doc.width - 2 * FRAME_PADDING
    gap = 6 * mm
    half = (width - gap) / 2
    categories = Table(
        [
            [_p("Entrate per categoria", "h2"), "", _p("Uscite per categoria", "h2")],
            [
                _categories_table(
                    report.income_categories,
                    report.total.income,
                    half,
                    limit=SUMMARY_CATEGORY_LIMIT,
                ),
                "",
                _categories_table(
                    report.expense_categories,
                    report.total.expense,
                    half,
                    limit=SUMMARY_CATEGORY_LIMIT,
                ),
            ],
        ],
        colWidths=[half, gap, half],
    )
    categories.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    result = report.result
    outcome = (
        f"L'esercizio chiude con un avanzo di {euro(result)}."
        if result >= 0
        else f"L'esercizio chiude con un disavanzo di {euro(-result)}."
    )
    content: list[Flowable] = [
        *_title_block(report, title),
        _kpis(report, width),
        Spacer(1, 2 * mm),
        _p(
            f"{outcome} Movimenti registrati: {len(report.movements)}. "
            "Il dettaglio dei movimenti è nel bilancio completo.",
            "note",
        ),
        _p("Conti", "h2"),
        _accounts_table(report, width),
        Spacer(1, 3 * mm),
        categories,
        _p("Andamento mensile", "h2"),
        _months_table(report, width),
    ]
    # Shrinks the content when it would not fit, so the summary is always one page.
    doc.build(
        [KeepInFrame(width, doc.height, content, mode="shrink")],
        canvasmaker=_canvas_for(report, title),
    )
    return buffer.getvalue()
