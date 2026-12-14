"""The "Libro soci" PDF: the people registry with every personal and registry field."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer
from sqlalchemy import select
from sqlalchemy.orm import Session

from arsis.core.pdf import (
    FRAME_PADDING,
    MARGIN,
    STYLES,
    italian_date,
    numbered_canvas,
    organization_name,
    paragraph,
    ruled_table,
)
from arsis.generated.models import Person, PersonRole, RoleType

TITLE = "Libro soci"
# Code of the built-in "Socio" role (changeset 0013).
MEMBER_ROLE = "member"


@dataclass(frozen=True)
class RegisterRow:
    progressive_number: int | None
    membership_number: str | None
    last_name: str
    first_name: str
    birth_date: str | None
    birth_place: str | None
    tax_code: str | None
    residence_address: str | None
    email: str | None
    phone: str | None
    admission_date: str | None
    registration_date: str | None
    withdrawal_date: str | None
    roles: list[str] = field(default_factory=list)
    family: list[str] = field(default_factory=list)
    notes: str | None = None

    @property
    def withdrawn(self) -> bool:
        return self.withdrawal_date is not None and self.withdrawal_date <= date.today().isoformat()


@dataclass(frozen=True)
class Register:
    organization: str
    generated_at: datetime
    rows: list[RegisterRow]

    @property
    def withdrawn_count(self) -> int:
        return sum(1 for row in self.rows if row.withdrawn)


def build_register(session: Session) -> Register:
    """Soci, by progressive number: whoever holds or held the member role.

    Former members (role ended or inactive) stay listed, as a members' register requires;
    archived people and roles are left out.
    """
    member_ids = set(
        session.scalars(
            select(PersonRole.person_id).where(
                PersonRole.role_type == MEMBER_ROLE, PersonRole.archived_at.is_(None)
            )
        )
    )
    everyone = session.scalars(
        select(Person)
        .where(Person.archived_at.is_(None))
        .order_by(
            Person.progressive_number.is_(None),
            Person.progressive_number,
            Person.last_name,
            Person.first_name,
        )
    ).all()
    roles: dict[int, list[str]] = defaultdict(list)
    for person_id, name in session.execute(
        select(PersonRole.person_id, RoleType.name)
        .join(RoleType, RoleType.code == PersonRole.role_type)
        .where(PersonRole.archived_at.is_(None), PersonRole.status == "active")
        .order_by(RoleType.display_order, RoleType.id)
    ).all():
        if name not in roles[person_id]:
            roles[person_id].append(name)
    people = [person for person in everyone if person.id in member_ids]
    # Relatives are named even when they are not members themselves.
    families: dict[int, list[Person]] = defaultdict(list)
    for person in everyone:
        if person.family_id is not None:
            families[person.family_id].append(person)

    def relatives(person: Person) -> list[str]:
        if person.family_id is None:
            return []
        return [
            f"{other.first_name} {other.last_name}"
            for other in families[person.family_id]
            if other.id != person.id
        ]

    rows = [
        RegisterRow(
            progressive_number=person.progressive_number,
            membership_number=person.membership_number,
            last_name=person.last_name,
            first_name=person.first_name,
            birth_date=person.birth_date,
            birth_place=person.birth_place,
            tax_code=person.tax_code,
            residence_address=person.residence_address,
            email=person.email,
            phone=person.phone,
            admission_date=person.admission_date,
            registration_date=person.registration_date,
            withdrawal_date=person.withdrawal_date,
            roles=roles.get(person.id, []),
            family=relatives(person),
            notes=person.notes,
        )
        for person in people
    ]
    return Register(organization=organization_name(session), generated_at=datetime.now(), rows=rows)


# Rendering ----------------------------------------------------------------------------

_EMPTY = "—"


def _lines(*parts: tuple[str, str | None], style: str = "cell_small") -> Paragraph:
    """Several labelled values in one cell, one per line; missing ones are skipped."""
    shown = [
        f'<font color="#5b6b65">{escape(label)}</font> {escape(value)}' if label else escape(value)
        for label, value in parts
        if value
    ]
    return Paragraph("<br/>".join(shown) or _EMPTY, STYLES[style])


def _day(value: str | None) -> str | None:
    return italian_date(value) if value else None


def _row(row: RegisterRow) -> list[Flowable]:
    name_style = "cell_muted" if row.withdrawn else "cell_bold"
    return [
        paragraph(str(row.progressive_number or _EMPTY), "cell_small"),
        paragraph(row.membership_number or _EMPTY, "cell_small"),
        paragraph(f"{row.last_name} {row.first_name}", name_style),
        _lines(("", _day(row.birth_date)), ("", row.birth_place)),
        paragraph(row.tax_code or _EMPTY, "cell_small"),
        paragraph(row.residence_address or _EMPTY, "cell_small"),
        _lines(("", row.email), ("", row.phone)),
        _lines(
            ("Amm.", _day(row.admission_date)),
            ("Reg.", _day(row.registration_date)),
            ("Rec.", _day(row.withdrawal_date)),
        ),
        _lines(
            ("Ruoli:", ", ".join(row.roles) or None),
            ("Famiglia:", ", ".join(row.family) or None),
            ("Note:", row.notes),
        ),
    ]


_HEADERS = [
    "N.",
    "Tessera",
    "Cognome e nome",
    "Nascita",
    "Codice fiscale",
    "Residenza",
    "Contatti",
    "Date",
    "Ruoli, famiglia e note",
]
# Millimetres; the last column takes what is left.
_FIXED = [10, 16, 36, 30, 31, 40, 40, 25]


def register_pdf(register: Register) -> bytes:
    buffer = BytesIO()
    pagesize = landscape(A4)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=TITLE,
        author=register.organization or "Arsis",
        creator="Arsis",
    )
    width = doc.width - 2 * FRAME_PADDING
    widths = [w * mm for w in _FIXED]
    widths.append(width - sum(widths))

    today = register.generated_at.strftime("%d/%m/%Y")
    total = len(register.rows)
    counts = f"{total} {'socio' if total == 1 else 'soci'}"
    if register.withdrawn_count:
        counts += f", di cui {register.withdrawn_count} con recesso o esclusione"
    story: list[Flowable] = []
    if register.organization:
        story.append(paragraph(register.organization.upper(), "subtitle"))
    story += [
        paragraph(TITLE, "title"),
        paragraph(f"Situazione al {today} · {counts}", "subtitle"),
        Spacer(1, 4 * mm),
    ]
    if register.rows:
        data: list[list[Flowable]] = [[paragraph(h, "cell_muted") for h in _HEADERS]]
        data += [_row(row) for row in register.rows]
        story.append(ruled_table(data, widths, numeric_from=len(_HEADERS)))
        story += [
            Spacer(1, 3 * mm),
            paragraph(
                "Date: Amm. = ammissione, Reg. = registrazione, Rec. = recesso o esclusione. "
                "Sono elencate le persone con il ruolo Socio, anche concluso; in grigio quelle con "
                "recesso o esclusione già efficace. Le persone archiviate non sono incluse.",
                "note",
            ),
        ]
    else:
        story.append(paragraph("Nessun socio in anagrafica.", "note"))
    doc.build(
        story, canvasmaker=numbered_canvas(register.organization, TITLE, register.generated_at)
    )
    return buffer.getvalue()
