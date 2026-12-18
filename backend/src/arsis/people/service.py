"""Business operations for people and their roles."""

import re
from collections.abc import Sequence
from copy import copy
from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook, load_workbook  # type: ignore[import-untyped]
from sqlalchemy.orm import Session

from arsis.audit.service import record_audit_event
from arsis.core.database import transaction
from arsis.core.errors import (
    ConflictError,
    ImportValidationError,
    InvalidPersonError,
    InvalidPersonRoleError,
    ResourceNotFoundError,
)
from arsis.core.time import utc_now_iso
from arsis.core.versioning import update_versioned
from arsis.generated.models import Person, PersonRole
from arsis.generated.schemas import (
    PersonCreateDTO,
    PersonRoleCreateDTO,
    PersonRoleUpdateDTO,
    PersonUpdateDTO,
)
from arsis.people.repository import PeopleRepository
from arsis.roles.service import RoleCatalogue, RoleTypesService

# Roles come from the configurable catalogue (RB-21); only statuses are fixed here.
_ROLE_STATUSES = {"active", "inactive"}
_IMPORT_HEADERS = {"first_name", "last_name"}
_MAX_IMPORT_BYTES = 5 * 1024 * 1024

# Columns of the import file: field, header label, legend text.
# The template uses the labels; the import also accepts the field names.
_IMPORT_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("first_name", "Nome", "Obbligatorio: nome della persona"),
    ("last_name", "Cognome", "Obbligatorio: cognome della persona"),
    ("membership_number", "Numero tessera", "Facoltativo: numero della tessera"),
    ("admission_date", "Data ammissione", "Facoltativo: data di ammissione"),
    (
        "withdrawal_date",
        "Data recesso/esclusione",
        "Facoltativo: data di recesso o esclusione, non precedente all'ammissione",
    ),
    ("birth_date", "Data di nascita", "Facoltativo: data di nascita"),
    ("birth_place", "Luogo di nascita", "Facoltativo: luogo di nascita"),
    ("tax_code", "Codice fiscale", "Facoltativo: codice fiscale"),
    ("residence_address", "Indirizzo", "Facoltativo: indirizzo di residenza"),
    ("email", "Email", "Facoltativo: indirizzo email"),
    ("phone", "Telefono", "Facoltativo: numero di telefono"),
    ("notes", "Note", "Facoltativo: note libere"),
    (
        "roles",
        "Ruoli",
        "Facoltativo: uno o più ruoli, separati da virgola o punto e virgola; "
        "si può usare il nome del ruolo o il valore tecnico",
    ),
)
_COLUMN_LABELS = {field: label for field, label, _help in _IMPORT_COLUMNS}
_HEADER_ALIASES: dict[str, str] = {
    **{field: field for field in _COLUMN_LABELS},
    **{label.casefold(): field for field, label in _COLUMN_LABELS.items()},
    "tessera": "membership_number",
    "data di ammissione": "admission_date",
    "data recesso": "withdrawal_date",
    "data esclusione": "withdrawal_date",
    "data recesso / esclusione": "withdrawal_date",
    "indirizzo di residenza": "residence_address",
    "e-mail": "email",
}
_DATE_HELP = "Date Excel oppure testo nei formati AAAA-MM-GG o GG/MM/AAAA"
_ITALIAN_DATE = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$")


class _InvalidCell(ValueError):
    """A cell whose value cannot be imported; the message names the column."""


class PeopleService:
    def __init__(
        self,
        repository: PeopleRepository | None = None,
        roles: RoleTypesService | None = None,
    ) -> None:
        self._repository = repository or PeopleRepository()
        self._roles = roles or RoleTypesService()

    def list_people(
        self,
        session: Session,
        *,
        search: str | None = None,
        include_archived: bool = False,
        role: str | None = None,
    ) -> Sequence[Person]:
        return self._repository.list_people(
            session, search=search, include_archived=include_archived, role=role
        )

    def get_person(self, session: Session, person_id: int) -> Person:
        person = self._repository.get_person(session, person_id)
        if person is None:
            raise ResourceNotFoundError("Persona", person_id)
        return person

    def create_person(
        self, session: Session, *, data: PersonCreateDTO, actor_id: int, roles: Sequence[str] = ()
    ) -> Person:
        self._validate_dates(data.admission_date, data.withdrawal_date)
        with transaction(session):
            normalized_roles = self._validate_roles(self._roles.catalogue(session), roles)
            person = self._repository.add_person(
                session,
                self._new_person(
                    data,
                    actor_id=actor_id,
                    number=self._repository.next_progressive_number(session),
                ),
            )
            session.flush()
            for role_type in normalized_roles:
                self._repository.add_role(
                    session,
                    PersonRole(
                        person_id=person.id,
                        role_type=role_type,
                        start_date=utc_now_iso()[:10],
                        status="active",
                        created_by=actor_id,
                        updated_by=actor_id,
                    ),
                )
            record_audit_event(
                session,
                action="person.created",
                entity_type="person",
                entity_id=person.id,
                user_id=actor_id,
            )
        return person

    def import_excel(self, session: Session, *, content: bytes, actor_id: int) -> int:
        if len(content) > _MAX_IMPORT_BYTES:
            raise ImportValidationError("Il file Excel supera la dimensione massima di 5 MB")
        with transaction(session):
            rows = self._parse_excel(content, self._roles.catalogue(session))
            first_number = self._repository.next_progressive_number(session)
            for offset, (data, roles) in enumerate(rows):
                person = self._repository.add_person(
                    session,
                    self._new_person(data, actor_id=actor_id, number=first_number + offset),
                )
                session.flush()
                for role_type in roles:
                    self._repository.add_role(
                        session,
                        PersonRole(
                            person_id=person.id,
                            role_type=role_type,
                            start_date=utc_now_iso()[:10],
                            status="active",
                            created_by=actor_id,
                            updated_by=actor_id,
                        ),
                    )
                record_audit_event(
                    session,
                    action="person.imported",
                    entity_type="person",
                    entity_id=person.id,
                    user_id=actor_id,
                )
        return len(rows)

    def build_import_template(self, session: Session) -> bytes:
        active_roles = self._roles.catalogue(session).active
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Anagrafiche"
        fields = list(_COLUMN_LABELS)
        example = {
            "first_name": "Mario",
            "last_name": "Rossi",
            "membership_number": "123",
            "admission_date": "2024-01-15",
            "birth_date": "1990-05-03",
            "birth_place": "Bologna",
            "residence_address": "Via Roma 1, Bologna",
            "roles": "Socio, Musicante",
        }
        worksheet.append([_COLUMN_LABELS[field] for field in fields])
        worksheet.append([example.get(field, "") for field in fields])
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for cell in worksheet[1]:
            font = copy(cell.font)
            font.bold = True
            cell.font = font
        for column in worksheet.columns:
            letter = column[0].column_letter
            worksheet.column_dimensions[letter].width = 20

        legend = workbook.create_sheet("Legenda")
        legend.append(["Campo", "Indicazioni"])
        for _field, label, help_text in _IMPORT_COLUMNS:
            legend.append([label, help_text])
        legend.append(["Date", _DATE_HELP])
        legend.append(
            ["Numero progressivo", "Assegnato automaticamente, insieme alla data di registrazione"]
        )
        legend.append([])
        legend.append(["Ruolo ammesso", "Valore tecnico"])
        roles_header_row = legend.max_row
        for role in active_roles:
            legend.append([role.name, role.code])
        legend.freeze_panes = "A2"
        legend.column_dimensions["A"].width = 28
        legend.column_dimensions["B"].width = 90
        for row_number in (1, roles_header_row):
            for cell in legend[row_number]:
                font = copy(cell.font)
                font.bold = True
                cell.font = font
        output = BytesIO()
        workbook.save(output)
        return output.getvalue()

    def update_person(
        self,
        session: Session,
        *,
        person_id: int,
        data: PersonUpdateDTO,
        expected_version: int,
        actor_id: int,
    ) -> Person:
        values = data.model_dump(exclude_unset=True)
        with transaction(session):
            current = self.get_person(session, person_id)
            self._validate_dates(
                values.get("admission_date", current.admission_date),
                values.get("withdrawal_date", current.withdrawal_date),
            )
            if values:
                values["updated_by"] = actor_id
                update_versioned(
                    session,
                    Person.__table__,
                    resource_name="Persona",
                    resource_id=person_id,
                    expected_version=expected_version,
                    values=values,
                )
                record_audit_event(
                    session,
                    action="person.updated",
                    entity_type="person",
                    entity_id=person_id,
                    user_id=actor_id,
                    details={"fields": sorted(values)},
                )
            session.flush()
            session.expire_all()
            person = self._repository.get_person(session, person_id)
            assert person is not None
        return person

    def archive_person(
        self, session: Session, *, person_id: int, expected_version: int, actor_id: int
    ) -> Person:
        with transaction(session):
            self.get_person(session, person_id)
            update_versioned(
                session,
                Person.__table__,
                resource_name="Persona",
                resource_id=person_id,
                expected_version=expected_version,
                values={
                    "archived_at": utc_now_iso(),
                    "archived_by": actor_id,
                    "updated_by": actor_id,
                },
            )
            record_audit_event(
                session,
                action="person.archived",
                entity_type="person",
                entity_id=person_id,
                user_id=actor_id,
            )
            session.flush()
            session.expire_all()
            person = self._repository.get_person(session, person_id, include_archived=True)
            assert person is not None
        return person

    def list_roles(
        self, session: Session, *, person_id: int, include_archived: bool = False
    ) -> Sequence[PersonRole]:
        self.get_person(session, person_id)
        return self._repository.list_roles(
            session, person_id=person_id, include_archived=include_archived
        )

    def create_role(
        self, session: Session, *, data: PersonRoleCreateDTO, actor_id: int
    ) -> PersonRole:
        status = data.status or "active"
        with transaction(session):
            self._validate_role_values(
                self._roles.catalogue(session),
                data.role_type,
                status,
                data.start_date,
                data.end_date,
            )
            self.get_person(session, data.person_id)
            if (
                status == "active"
                and data.end_date is None
                and self._repository.has_active_role(
                    session, person_id=data.person_id, role_type=data.role_type
                )
            ):
                raise ConflictError(
                    "La persona ha già questo ruolo attivo", code="ACTIVE_ROLE_EXISTS"
                )
            role = self._repository.add_role(
                session,
                PersonRole(
                    **data.model_dump(exclude={"status"}),
                    status=status,
                    created_by=actor_id,
                    updated_by=actor_id,
                ),
            )
            session.flush()
            record_audit_event(
                session,
                action="person_role.created",
                entity_type="person_role",
                entity_id=role.id,
                user_id=actor_id,
            )
        return role

    def update_role(
        self,
        session: Session,
        *,
        role_id: int,
        data: PersonRoleUpdateDTO,
        expected_version: int,
        actor_id: int,
    ) -> PersonRole:
        values = data.model_dump(exclude_unset=True)
        with transaction(session):
            role = self._repository.get_role(session, role_id)
            if role is None:
                raise ResourceNotFoundError("Ruolo persona", role_id)
            if "status" in values and values["status"] is None:
                raise InvalidPersonRoleError("Lo stato ruolo non può essere nullo")
            if "role_type" in values and values["role_type"] is None:
                raise InvalidPersonRoleError("Il tipo ruolo non può essere nullo")
            person_id = int(values.get("person_id", role.person_id))
            if person_id != role.person_id:
                self.get_person(session, person_id)
            new_type = str(values.get("role_type", role.role_type))
            self._validate_role_values(
                self._roles.catalogue(session),
                new_type,
                str(values.get("status", role.status)),
                str(values.get("start_date", role.start_date)),
                values.get("end_date", role.end_date),
                # Dates of an assignment can still change after its role is archived.
                keeps_type=new_type == role.role_type,
            )
            if (
                str(values.get("status", role.status)) == "active"
                and values.get("end_date", role.end_date) is None
                and self._repository.has_active_role(
                    session,
                    person_id=person_id,
                    role_type=str(values.get("role_type", role.role_type)),
                    exclude_role_id=role_id,
                )
            ):
                raise ConflictError(
                    "La persona ha già questo ruolo attivo", code="ACTIVE_ROLE_EXISTS"
                )
            if values:
                values["updated_by"] = actor_id
                update_versioned(
                    session,
                    PersonRole.__table__,
                    resource_name="Ruolo persona",
                    resource_id=role_id,
                    expected_version=expected_version,
                    values=values,
                )
                record_audit_event(
                    session,
                    action="person_role.updated",
                    entity_type="person_role",
                    entity_id=role_id,
                    user_id=actor_id,
                    details={"fields": sorted(values)},
                )
            session.flush()
            session.expire_all()
            updated = self._repository.get_role(session, role_id)
            assert updated is not None
        return updated

    def archive_role(
        self, session: Session, *, role_id: int, expected_version: int, actor_id: int
    ) -> PersonRole:
        with transaction(session):
            role = self._repository.get_role(session, role_id)
            if role is None:
                raise ResourceNotFoundError("Ruolo persona", role_id)
            update_versioned(
                session,
                PersonRole.__table__,
                resource_name="Ruolo persona",
                resource_id=role_id,
                expected_version=expected_version,
                values={
                    "archived_at": utc_now_iso(),
                    "archived_by": actor_id,
                    "updated_by": actor_id,
                },
            )
            record_audit_event(
                session,
                action="person_role.archived",
                entity_type="person_role",
                entity_id=role_id,
                user_id=actor_id,
            )
            session.flush()
            session.expire_all()
            archived = self._repository.get_role(session, role_id, include_archived=True)
            assert archived is not None
        return archived

    @staticmethod
    def _validate_role_values(
        catalogue: RoleCatalogue,
        role_type: str,
        status: str | None,
        start_date: str,
        end_date: str | None,
        *,
        keeps_type: bool = False,
    ) -> None:
        valid = catalogue.exists(role_type) if keeps_type else catalogue.is_assignable(role_type)
        if not valid:
            raise InvalidPersonRoleError("Tipo ruolo non valido o non più attivo")
        if status is not None and status not in _ROLE_STATUSES:
            raise InvalidPersonRoleError("Stato ruolo non valido")
        if end_date is not None and end_date < start_date:
            raise InvalidPersonRoleError("La data di fine non può precedere la data di inizio")

    @staticmethod
    def _new_person(data: PersonCreateDTO, *, actor_id: int, number: int) -> Person:
        """A new person with the system-assigned number and registration date."""
        return Person(
            **data.model_dump(exclude={"progressive_number", "registration_date"}),
            progressive_number=number,
            registration_date=date.today().isoformat(),
            created_by=actor_id,
            updated_by=actor_id,
        )

    @staticmethod
    def _validate_dates(admission_date: str | None, withdrawal_date: str | None) -> None:
        if admission_date and withdrawal_date and withdrawal_date < admission_date:
            raise InvalidPersonError(
                "La data di recesso/esclusione non può precedere la data di ammissione"
            )

    @staticmethod
    def _validate_roles(catalogue: RoleCatalogue, roles: Sequence[str]) -> list[str]:
        """Codes of active roles given by code, name or plural name."""
        normalized: list[str] = []
        for role in roles:
            canonical = catalogue.resolve(role)
            if canonical is None:
                raise InvalidPersonRoleError("Tipo ruolo non valido o non più attivo")
            if canonical not in normalized:
                normalized.append(canonical)
        return normalized

    def _parse_excel(
        self, content: bytes, catalogue: RoleCatalogue
    ) -> list[tuple[PersonCreateDTO, list[str]]]:
        try:
            workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
            values = workbook.active.iter_rows(values_only=True)
            headers = next(values, None)
        except Exception as exc:
            raise ImportValidationError("Il file Excel non è leggibile") from exc
        if headers is None:
            raise ImportValidationError("Il file Excel non contiene intestazioni")
        normalized_headers = [
            _HEADER_ALIASES.get(" ".join(str(value).split()).casefold(), "")
            if value is not None
            else ""
            for value in headers
        ]
        if not _IMPORT_HEADERS.issubset(normalized_headers):
            raise ImportValidationError(
                "Il file deve contenere le colonne Nome e Cognome (first_name e last_name)"
            )
        imported: list[tuple[PersonCreateDTO, list[str]]] = []
        for row_number, values_row in enumerate(values, start=2):
            row = {
                header: values_row[index] if index < len(values_row) else None
                for index, header in enumerate(normalized_headers)
                if header
            }
            if not any(value is not None and str(value).strip() for value in row.values()):
                continue
            try:
                first_name = self._string_cell(row, "first_name")
                last_name = self._string_cell(row, "last_name")
                if first_name is None or last_name is None:
                    raise ValueError("Nome e cognome sono obbligatori")
                data = PersonCreateDTO(
                    first_name=first_name,
                    last_name=last_name,
                    membership_number=self._string_cell(row, "membership_number"),
                    admission_date=self._date_cell(row, "admission_date"),
                    withdrawal_date=self._date_cell(row, "withdrawal_date"),
                    birth_date=self._date_cell(row, "birth_date"),
                    birth_place=self._string_cell(row, "birth_place"),
                    tax_code=self._string_cell(row, "tax_code"),
                    residence_address=self._string_cell(row, "residence_address"),
                    email=self._string_cell(row, "email"),
                    phone=self._string_cell(row, "phone"),
                    notes=self._string_cell(row, "notes"),
                )
                self._validate_dates(data.admission_date, data.withdrawal_date)
            except (_InvalidCell, InvalidPersonError) as exc:
                message = exc.message if isinstance(exc, InvalidPersonError) else str(exc)
                raise ImportValidationError(
                    f"Riga {row_number}: {message}", details={"row": row_number}
                ) from exc
            except Exception as exc:
                raise ImportValidationError(
                    "Riga anagrafica non valida", details={"row": row_number}
                ) from exc
            raw_roles = "" if row.get("roles") is None else str(row["roles"])
            try:
                roles = self._validate_roles(
                    catalogue,
                    [item for item in raw_roles.replace(";", ",").split(",") if item.strip()],
                )
            except ValueError as exc:
                raise ImportValidationError(
                    "Ruolo non valido", details={"row": row_number}
                ) from exc
            imported.append((data, roles))
        if not imported:
            raise ImportValidationError("Il file non contiene anagrafiche")
        return imported

    @staticmethod
    def _string_cell(row: dict[str, object | None], field: str) -> str | None:
        value = row.get(field)
        if value is None:
            return None
        if isinstance(value, float) and value.is_integer():
            value = int(value)  # a card number typed as a number
        normalized = str(value).strip()
        return normalized or None

    @classmethod
    def _date_cell(cls, row: dict[str, object | None], field: str) -> str | None:
        """ISO date from an Excel date cell or a YYYY-MM-DD / DD/MM/YYYY text."""
        value = row.get(field)
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        text = cls._string_cell(row, field)
        if text is None:
            return None
        try:
            if match := _ITALIAN_DATE.match(text):
                day, month, year = (int(part) for part in match.groups())
                return date(year, month, day).isoformat()
            return date.fromisoformat(text).isoformat()
        except ValueError as exc:
            raise _InvalidCell(
                f"data non valida nella colonna {_COLUMN_LABELS[field]} ({text})"
            ) from exc
