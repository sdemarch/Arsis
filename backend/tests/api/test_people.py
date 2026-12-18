from collections.abc import Iterator
from datetime import date, datetime
from io import BytesIO

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from arsis.auth.service import bootstrap_first_responsible
from arsis.core.database import get_database_session
from arsis.generated.models import AppSetting, AssociationMembership
from arsis.main import create_app
from tests.support import seed_activity_catalogue


@pytest.fixture
def people_app(database: sessionmaker[Session]) -> Iterator[FastAPI]:
    factory = database
    with factory() as session:
        bootstrap_first_responsible(
            session,
            email="responsabile@example.it",
            display_name="Responsabile",
            password="correct horse battery staple",
        )
        for setting in (
            AppSetting(key="organization.name", value='"Filarmonica di test"'),
            AppSetting(key="archive.google_drive_url", value='""'),
            AppSetting(key="ui.default_theme", value='"light"'),
        ):
            session.merge(setting)
        seed_activity_catalogue(session)
        session.commit()

    def override_session() -> Iterator[Session]:
        with factory() as session:
            try:
                yield session
            finally:
                if session.in_transaction():
                    session.rollback()

    application = create_app()
    application.dependency_overrides[get_database_session] = override_session
    yield application


def _headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "responsabile@example.it",
            "password": "correct horse battery staple",
        },
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_general_settings_are_persisted(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        initial = client.get("/api/v1/settings/general", headers=headers)
        assert initial.status_code == 200
        assert initial.json()["organization_name"] == "Filarmonica di test"

        saved = client.put(
            "/api/v1/settings/general",
            headers=headers,
            json={
                **initial.json(),
                "organization_name": "Nuova filarmonica",
                "archive_google_drive_url": "https://drive.google.com/drive/folders/test",
                "default_theme": "dark",
            },
        )
        assert saved.status_code == 200
        assert saved.json()["organization_name"] == "Nuova filarmonica"
        assert saved.json()["organization_name_version"] == 2
        assert saved.json()["default_theme"] == "dark"

        persisted = client.get("/api/v1/settings/general", headers=headers)
        assert persisted.json() == saved.json()

        stale = client.put(
            "/api/v1/settings/general",
            headers=headers,
            json={**initial.json(), "organization_name": "Versione obsoleta"},
        )
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "STALE_VERSION"


def test_activity_refund_rules_are_persisted(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        initial = client.get("/api/v1/settings/activity-refund-rules", headers=headers)
        assert initial.status_code == 200
        # Every active type is listed, in catalogue order.
        assert initial.json() == {
            "amounts": {"rehearsal": "0.00", "concert": "0.00", "event": "0.00"},
            "mileage": {
                "enabled_types": [],
                "rate_per_km": "0.00",
                "passenger_bonus_pct": 0,
                "max_bonus_passengers": 4,
            },
            "version": 1,
        }

        saved = client.put(
            "/api/v1/settings/activity-refund-rules",
            headers=headers,
            json={
                "amounts": {"rehearsal": "2", "concert": "8", "event": "5.50"},
                "mileage": {"enabled_types": ["event"]},
                "version": 1,
            },
        )
        assert saved.status_code == 200
        assert saved.json() == {
            "amounts": {"rehearsal": "2.00", "concert": "8.00", "event": "5.50"},
            "mileage": {
                "enabled_types": ["event"],
                "rate_per_km": "0.00",
                "passenger_bonus_pct": 0,
                "max_bonus_passengers": 4,
            },
            "version": 2,
        }

        # A type added later is listed at 0 until its amount is set.
        created = client.post(
            "/api/v1/activity-types",
            headers=headers,
            json={"name": "Sfilata", "plural_name": "Sfilate", "color": "#7f77dd"},
        )
        assert created.status_code == 201
        listed = client.get("/api/v1/settings/activity-refund-rules", headers=headers).json()
        assert listed["amounts"]["sfilata"] == "0.00"

        unknown = client.put(
            "/api/v1/settings/activity-refund-rules",
            headers=headers,
            json={"amounts": {"gita": "3"}, "version": 2},
        )
        assert unknown.status_code == 422

        stale = client.put(
            "/api/v1/settings/activity-refund-rules",
            headers=headers,
            json={"amounts": {"rehearsal": "3"}, "version": 1},
        )
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "STALE_VERSION"


def test_responsible_users_are_managed_from_settings(
    people_app: FastAPI, database: sessionmaker[Session]
) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        created = client.post(
            "/api/v1/settings/responsible-users",
            headers=headers,
            json={
                "email": "secondo@example.it",
                "display_name": "Secondo responsabile",
                "password": "another secure password",
            },
        )
        assert created.status_code == 201
        second_user = created.json()
        assert second_user["is_active"] is True
        with database() as session:
            membership = session.scalar(
                select(AssociationMembership).where(
                    AssociationMembership.user_id == second_user["id"]
                )
            )
            assert membership is not None
            assert membership.role == "admin"

        listing = client.get("/api/v1/settings/responsible-users", headers=headers)
        assert listing.status_code == 200
        assert [user["email"] for user in listing.json()] == [
            "responsabile@example.it",
            "secondo@example.it",
        ]
        current_user = listing.json()[0]

        deactivated = client.patch(
            f"/api/v1/settings/responsible-users/{second_user['id']}",
            headers=headers,
            json={"is_active": False, "version": second_user["version"]},
        )
        assert deactivated.status_code == 200
        assert deactivated.json()["is_active"] is False

        self_deactivation = client.patch(
            "/api/v1/settings/responsible-users/1",
            headers=headers,
            json={"is_active": False, "version": current_user["version"]},
        )
        assert self_deactivation.status_code == 409
        assert self_deactivation.json()["error"]["code"] == "CANNOT_DEACTIVATE_SELF"


def test_people_crud_roles_and_pagination(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        created = client.post(
            "/api/v1/people",
            headers=headers,
            json={"first_name": "Maria", "last_name": "Rossi", "email": "maria@example.it"},
        )
        assert created.status_code == 201
        person = created.json()
        assert person["id"] == 1
        assert person["version"] == 1

        listing = client.get("/api/v1/people?q=ross", headers=headers)
        assert listing.status_code == 200
        assert listing.json()["meta"]["total_items"] == 1
        assert listing.json()["items"][0]["id"] == person["id"]

        updated = client.patch(
            f"/api/v1/people/{person['id']}",
            headers=headers,
            json={"version": 1, "phone": "3331234567"},
        )
        assert updated.status_code == 200
        assert updated.json()["version"] == 2
        assert updated.json()["phone"] == "3331234567"

        role = client.post(
            f"/api/v1/people/{person['id']}/roles",
            headers=headers,
            json={"role_type": "teacher", "start_date": "2026-01-01"},
        )
        assert role.status_code == 201
        assert role.json()["status"] == "active"

        duplicate_role = client.post(
            f"/api/v1/people/{person['id']}/roles",
            headers=headers,
            json={"role_type": "teacher", "start_date": "2026-01-01"},
        )
        assert duplicate_role.status_code == 409
        assert duplicate_role.json()["error"]["code"] == "ACTIVE_ROLE_EXISTS"

        archived = client.delete(f"/api/v1/people/{person['id']}?version=2", headers=headers)
        assert archived.status_code == 200
        assert archived.json()["archived_at"] is not None
        assert client.get("/api/v1/people", headers=headers).json()["items"] == []


def test_people_creation_and_excel_import_with_roles(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        created = client.post(
            "/api/v1/people",
            headers=headers,
            json={
                "first_name": "Giulia",
                "last_name": "Blu",
                "roles": ["member", "teacher"],
            },
        )
        assert created.status_code == 201
        roles = client.get(f"/api/v1/people/{created.json()['id']}/roles", headers=headers)
        assert {role["role_type"] for role in roles.json()} == {"member", "teacher"}

        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append(["first_name", "last_name", "email", "roles"])
        worksheet.append(["Anna", "Neri", "anna@example.it", "allievo; musicante"])
        content = BytesIO()
        workbook.save(content)
        imported = client.post(
            "/api/v1/people/import",
            headers=headers,
            files={
                "file": (
                    "anagrafiche.xlsx",
                    content.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert imported.status_code == 200
        assert imported.json()["processed_rows"] == 1
        people = client.get("/api/v1/people?q=anna", headers=headers).json()["items"]
        assert len(people) == 1
        imported_roles = client.get(f"/api/v1/people/{people[0]['id']}/roles", headers=headers)
        assert {role["role_type"] for role in imported_roles.json()} == {"student", "musician"}

        template = client.get("/api/v1/people/import/template", headers=headers)
        assert template.status_code == 200
        assert template.headers["content-type"].startswith(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        template_workbook = load_workbook(BytesIO(template.content), read_only=True)
        assert template_workbook.sheetnames == ["Anagrafiche", "Legenda"]
        headers = [cell.value for cell in next(template_workbook["Anagrafiche"].iter_rows())]
        assert headers[:2] == ["Nome", "Cognome"]
        assert {
            "Numero tessera",
            "Data ammissione",
            "Luogo di nascita",
            "Data di nascita",
            "Indirizzo",
            "Data recesso/esclusione",
        } <= set(headers)
        assert "Data registrazione" not in headers
        assert "first_name" not in headers
        legend_rows = [
            tuple(cell.value for cell in row) for row in template_workbook["Legenda"].iter_rows()
        ]
        assert ("Socio", "member") in legend_rows
        assert ("Insegnante", "teacher") in legend_rows


def test_people_registry_fields_via_api_and_excel(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        created = client.post(
            "/api/v1/people",
            headers=headers,
            json={
                "first_name": "Luca",
                "last_name": "Verdi",
                "membership_number": "A-12",
                "admission_date": "2020-03-01",
                "birth_place": "Modena",
            },
        )
        assert created.status_code == 201
        person = created.json()
        assert person["membership_number"] == "A-12"
        assert person["admission_date"] == "2020-03-01"
        assert person["registration_date"] == date.today().isoformat()
        assert person["progressive_number"] == 1

        not_settable = client.post(
            "/api/v1/people",
            headers=headers,
            json={"first_name": "A", "last_name": "B", "registration_date": "2020-03-05"},
        )
        assert not_settable.status_code == 422
        assert person["withdrawal_date"] is None

        early_withdrawal = client.patch(
            f"/api/v1/people/{person['id']}",
            headers=headers,
            json={"version": person["version"], "withdrawal_date": "2019-12-31"},
        )
        assert early_withdrawal.status_code == 422
        assert early_withdrawal.json()["error"]["code"] == "INVALID_PERSON"

        bad_format = client.patch(
            f"/api/v1/people/{person['id']}",
            headers=headers,
            json={"version": person["version"], "withdrawal_date": "31/12/2024"},
        )
        assert bad_format.status_code == 422

        withdrawn = client.patch(
            f"/api/v1/people/{person['id']}",
            headers=headers,
            json={"version": person["version"], "withdrawal_date": "2024-12-31"},
        )
        assert withdrawn.status_code == 200
        assert withdrawn.json()["withdrawal_date"] == "2024-12-31"

        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append(
            [
                "Nome",
                "Cognome",
                "Numero Tessera",
                "Data Ammissione",
                "Luogo di nascita",
                "Data di nascita",
                "Indirizzo",
                "Data recesso/esclusione",
                "Data registrazione",
            ]
        )
        worksheet.append(
            [
                "Sara",
                "Gialli",
                77,
                datetime(2021, 9, 1),
                "Parma",
                "04/07/2001",
                "Via Emilia 3",
                None,
                "2021-09-02",
            ]
        )
        imported = client.post(
            "/api/v1/people/import", headers=headers, files=_xlsx_upload(workbook)
        )
        assert imported.status_code == 200, imported.json()
        sara = client.get("/api/v1/people?q=sara", headers=headers).json()["items"][0]
        detail = client.get(f"/api/v1/people/{sara['id']}", headers=headers).json()
        assert detail["membership_number"] == "77"
        assert detail["admission_date"] == "2021-09-01"
        assert detail["birth_place"] == "Parma"
        assert detail["birth_date"] == "2001-07-04"
        assert detail["residence_address"] == "Via Emilia 3"
        assert detail["withdrawal_date"] is None
        # A "Data registrazione" column is ignored: the system sets it on insert.
        assert detail["registration_date"] == date.today().isoformat()
        assert detail["progressive_number"] == 2

        invalid = Workbook()
        invalid.active.append(["first_name", "last_name", "admission_date", "withdrawal_date"])
        invalid.active.append(["Ugo", "Rosa", "2022-01-10", "2021-01-10"])
        rejected = client.post(
            "/api/v1/people/import", headers=headers, files=_xlsx_upload(invalid)
        )
        assert rejected.status_code == 422
        assert rejected.json()["error"]["details"] == {"row": 2}

        bad_date = Workbook()
        bad_date.active.append(["Nome", "Cognome", "Data ammissione"])
        bad_date.active.append(["Ugo", "Rosa", "ieri"])
        rejected = client.post(
            "/api/v1/people/import", headers=headers, files=_xlsx_upload(bad_date)
        )
        assert rejected.status_code == 422
        assert "Data ammissione" in rejected.json()["error"]["message"]


def _xlsx_upload(workbook: Workbook) -> dict[str, tuple[str, bytes, str]]:
    content = BytesIO()
    workbook.save(content)
    return {
        "file": (
            "anagrafiche.xlsx",
            content.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    }


def test_activities_crud_and_archiving(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        created = client.post(
            "/api/v1/activities",
            headers=headers,
            json={
                "type": "rehearsal",
                "title": "Prova generale",
                "starts_at": "2026-10-30T20:30:00Z",
                "location": "Sala prove",
            },
        )
        assert created.status_code == 201
        activity = created.json()
        assert activity["status"] == "planned"

        listing = client.get("/api/v1/activities?q=generale", headers=headers)
        assert listing.status_code == 200
        assert listing.json()["meta"]["total_items"] == 1

        updated = client.patch(
            f"/api/v1/activities/{activity['id']}",
            headers=headers,
            json={"version": 1, "status": "confirmed"},
        )
        assert updated.status_code == 200
        assert updated.json()["version"] == 2

        archived = client.delete(f"/api/v1/activities/{activity['id']}?version=2", headers=headers)
        assert archived.status_code == 200
        assert archived.json()["archived_at"] is not None


def test_courses_crud_search_and_archiving(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        teacher = client.post(
            "/api/v1/people",
            headers=headers,
            json={"first_name": "Luca", "last_name": "Bianchi"},
        ).json()
        client.post(
            f"/api/v1/people/{teacher['id']}/roles",
            headers=headers,
            json={"role_type": "teacher", "start_date": "2026-01-01"},
        )

        section = client.post(
            "/api/v1/sections", headers=headers, json={"name": "Clarinetti"}
        ).json()
        instrument = client.post(
            "/api/v1/instruments",
            headers=headers,
            json={"name": "Clarinetto", "section_id": section["id"]},
        ).json()
        created = client.post(
            "/api/v1/courses",
            headers=headers,
            json={
                "name": "Clarinetto base",
                "mode": "individual",
                "category": "instrument",
                "instrument_id": instrument["id"],
                "teacher_person_id": teacher["id"],
                "annual_fee": "450",
                "color": "#378ADD",
            },
        )
        assert created.status_code == 201
        course = created.json()
        assert course["status"] == "active"
        assert course["annual_fee"] == "450.00"

        listing = client.get("/api/v1/courses?q=clarinetto", headers=headers)
        assert listing.status_code == 200
        assert listing.json()["meta"]["total_items"] == 1
        assert listing.json()["items"][0]["annual_fee"] == "450.00"

        updated = client.patch(
            f"/api/v1/courses/{course['id']}",
            headers=headers,
            json={"version": 1, "annual_fee": "475.00"},
        )
        assert updated.status_code == 200
        assert updated.json()["annual_fee"] == "475.00"
        assert updated.json()["version"] == 2

        archived = client.delete(f"/api/v1/courses/{course['id']}?version=2", headers=headers)
        assert archived.status_code == 200
        assert archived.json()["archived_at"] is not None
        assert client.get("/api/v1/courses", headers=headers).json()["items"] == []


def test_enrollments_crud_and_active_student_rule(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        teacher = client.post(
            "/api/v1/people",
            headers=headers,
            json={"first_name": "Elena", "last_name": "Verdi"},
        ).json()
        client.post(
            f"/api/v1/people/{teacher['id']}/roles",
            headers=headers,
            json={"role_type": "teacher", "start_date": "2026-01-01"},
        )
        course = client.post(
            "/api/v1/courses",
            headers=headers,
            json={
                "name": "Musica d'insieme",
                "mode": "group",
                "category": "ensemble",
                "teacher_person_id": teacher["id"],
                "annual_fee": "180.00",
                "color": "#378ADD",
            },
        ).json()
        student = client.post(
            "/api/v1/people",
            headers=headers,
            json={"first_name": "Anna", "last_name": "Neri"},
        ).json()
        client.post(
            f"/api/v1/people/{student['id']}/roles",
            headers=headers,
            json={"role_type": "student", "start_date": "2026-01-01"},
        )

        created = client.post(
            "/api/v1/enrollments",
            headers=headers,
            json={
                "course_id": course["id"],
                "student_person_id": student["id"],
                "enrolled_on": "2026-09-01",
                "starts_on": "2026-09-15",
            },
        )
        assert created.status_code == 201
        enrollment = created.json()
        assert enrollment["status"] == "active"

        duplicate = client.post(
            "/api/v1/enrollments",
            headers=headers,
            json={
                "course_id": course["id"],
                "student_person_id": student["id"],
                "enrolled_on": "2026-09-01",
                "starts_on": "2026-09-15",
            },
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["code"] == "ACTIVE_ENROLLMENT_EXISTS"

        listing = client.get("/api/v1/enrollments?q=neri", headers=headers)
        assert listing.status_code == 200
        assert listing.json()["meta"]["total_items"] == 1

        updated = client.patch(
            f"/api/v1/enrollments/{enrollment['id']}",
            headers=headers,
            json={"version": 1, "notes": "Quota ricevuta"},
        )
        assert updated.status_code == 200
        assert updated.json()["version"] == 2

        archived = client.delete(
            f"/api/v1/enrollments/{enrollment['id']}?version=2", headers=headers
        )
        assert archived.status_code == 200
        assert archived.json()["archived_at"] is not None


def test_lessons_crud_search_and_active_relations(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        teacher = client.post(
            "/api/v1/people",
            headers=headers,
            json={"first_name": "Marta", "last_name": "Blu"},
        ).json()
        client.post(
            f"/api/v1/people/{teacher['id']}/roles",
            headers=headers,
            json={"role_type": "teacher", "start_date": "2026-01-01"},
        )
        course = client.post(
            "/api/v1/courses",
            headers=headers,
            json={
                "name": "Percussioni base",
                "mode": "group",
                "category": "ensemble",
                "teacher_person_id": teacher["id"],
                "annual_fee": "200.00",
                "color": "#378ADD",
            },
        ).json()

        created = client.post(
            "/api/v1/lessons",
            headers=headers,
            json={
                "course_id": course["id"],
                "teacher_person_id": teacher["id"],
                "starts_at": "2026-10-20T15:30:00Z",
                "ends_at": "2026-10-20T16:30:00Z",
                "topic": "Ritmo e coordinazione",
            },
        )
        assert created.status_code == 201
        lesson = created.json()
        assert lesson["status"] == "planned"

        listing = client.get("/api/v1/lessons?q=ritmo", headers=headers)
        assert listing.status_code == 200
        assert listing.json()["meta"]["total_items"] == 1

        invalid_schedule = client.post(
            "/api/v1/lessons",
            headers=headers,
            json={
                "course_id": course["id"],
                "teacher_person_id": teacher["id"],
                "starts_at": "2026-10-20T16:30:00Z",
                "ends_at": "2026-10-20T15:30:00Z",
            },
        )
        assert invalid_schedule.status_code == 409
        assert invalid_schedule.json()["error"]["code"] == "INVALID_LESSON_SCHEDULE"

        updated = client.patch(
            f"/api/v1/lessons/{lesson['id']}",
            headers=headers,
            json={"version": 1, "status": "completed"},
        )
        assert updated.status_code == 200
        assert updated.json()["version"] == 2

        archived = client.delete(f"/api/v1/lessons/{lesson['id']}?version=2", headers=headers)
        assert archived.status_code == 200
        assert archived.json()["archived_at"] is not None


def test_lesson_attendance_register_and_excel_import(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        teacher = client.post(
            "/api/v1/people",
            headers=headers,
            json={"first_name": "Paolo", "last_name": "Viola"},
        ).json()
        client.post(
            f"/api/v1/people/{teacher['id']}/roles",
            headers=headers,
            json={"role_type": "teacher", "start_date": "2026-01-01"},
        )
        student = client.post(
            "/api/v1/people",
            headers=headers,
            json={"first_name": "Sara", "last_name": "Gialli"},
        ).json()
        client.post(
            f"/api/v1/people/{student['id']}/roles",
            headers=headers,
            json={"role_type": "student", "start_date": "2026-01-01"},
        )
        course = client.post(
            "/api/v1/courses",
            headers=headers,
            json={
                "name": "Teoria musicale",
                "mode": "group",
                "category": "ensemble",
                "teacher_person_id": teacher["id"],
                "annual_fee": "150.00",
                "color": "#378ADD",
            },
        ).json()
        client.post(
            "/api/v1/enrollments",
            headers=headers,
            json={
                "course_id": course["id"],
                "student_person_id": student["id"],
                "enrolled_on": "2026-09-01",
                "starts_on": "2026-09-01",
            },
        )
        lesson = client.post(
            "/api/v1/lessons",
            headers=headers,
            json={
                "course_id": course["id"],
                "teacher_person_id": teacher["id"],
                "starts_at": "2026-10-20T15:30:00Z",
            },
        ).json()

        roster = client.get(f"/api/v1/lessons/{lesson['id']}/attendances", headers=headers)
        assert roster.status_code == 200
        assert roster.json()[0]["attendance"] is None
        assert roster.json()[0]["student_person_id"] == student["id"]

        saved = client.put(
            f"/api/v1/lessons/{lesson['id']}/attendances",
            headers=headers,
            json={"rows": [{"student_person_id": student["id"], "attendance": "present"}]},
        )
        assert saved.status_code == 200
        assert saved.json()["processed_rows"] == 1

        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append(["student_person_id", "student_name", "attendance"])
        worksheet.append([student["id"], "Sara Gialli", "assente"])
        content = BytesIO()
        workbook.save(content)
        imported = client.post(
            f"/api/v1/lessons/{lesson['id']}/attendances/import",
            headers=headers,
            files={
                "file": (
                    "presenze.xlsx",
                    content.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert imported.status_code == 200
        assert imported.json()["processed_rows"] == 1
        assert (
            client.get(f"/api/v1/lessons/{lesson['id']}/attendances", headers=headers).json()[0][
                "attendance"
            ]
            == "absent"
        )

        invalid_workbook = Workbook()
        invalid_worksheet = invalid_workbook.active
        invalid_worksheet.append(["student_person_id", "attendance"])
        invalid_worksheet.append([999, "present"])
        invalid_content = BytesIO()
        invalid_workbook.save(invalid_content)
        invalid_import = client.post(
            f"/api/v1/lessons/{lesson['id']}/attendances/import",
            headers=headers,
            files={
                "file": (
                    "presenze-non-valide.xlsx",
                    invalid_content.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert invalid_import.status_code == 422
        assert invalid_import.json()["error"]["code"] == "IMPORT_VALIDATION_ERROR"
        assert (
            client.get(f"/api/v1/lessons/{lesson['id']}/attendances", headers=headers).json()[0][
                "attendance"
            ]
            == "absent"
        )

        template = client.get(
            f"/api/v1/lessons/{lesson['id']}/attendances/template", headers=headers
        )
        assert template.status_code == 200
        assert template.headers["content-type"].startswith(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )


def test_catalogues_manage_sections_and_instruments(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)
        section = client.post(
            "/api/v1/sections", headers=headers, json={"name": "Archi", "display_order": 10}
        )
        assert section.status_code == 201
        section_data = section.json()
        instrument = client.post(
            "/api/v1/instruments",
            headers=headers,
            json={"name": "Violino", "section_id": section_data["id"], "display_order": 10},
        )
        assert instrument.status_code == 201
        instrument_data = instrument.json()
        assert client.get("/api/v1/instruments", headers=headers).json()["meta"]["total_items"] == 1

        blocked = client.delete(
            f"/api/v1/sections/{section_data['id']}?version={section_data['version']}",
            headers=headers,
        )
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "SECTION_HAS_ACTIVE_INSTRUMENTS"

        archived = client.delete(
            f"/api/v1/instruments/{instrument_data['id']}?version={instrument_data['version']}",
            headers=headers,
        )
        assert archived.status_code == 200
        section_archived = client.delete(
            f"/api/v1/sections/{section_data['id']}?version={section_data['version']}",
            headers=headers,
        )
        assert section_archived.status_code == 200


def test_progressive_number_counts_up_and_skips_failed_imports(people_app: FastAPI) -> None:
    with TestClient(people_app) as client:
        headers = _headers(client)

        def create(first_name: str) -> int:
            response = client.post(
                "/api/v1/people",
                headers=headers,
                json={"first_name": first_name, "last_name": "Test"},
            )
            assert response.status_code == 201
            return int(response.json()["progressive_number"])

        assert [create("Uno"), create("Due")] == [1, 2]

        rejected = Workbook()
        rejected.active.append(["Nome", "Cognome", "Data ammissione"])
        rejected.active.append(["Tre", "Test", "2024-01-01"])
        rejected.active.append(["Rotto", "Test", "non una data"])
        response = client.post(
            "/api/v1/people/import", headers=headers, files=_xlsx_upload(rejected)
        )
        assert response.status_code == 422

        accepted = Workbook()
        accepted.active.append(["Nome", "Cognome"])
        accepted.active.append(["Tre", "Test"])
        accepted.active.append(["Quattro", "Test"])
        response = client.post(
            "/api/v1/people/import", headers=headers, files=_xlsx_upload(accepted)
        )
        assert response.status_code == 200

        people = client.get("/api/v1/people?q=test", headers=headers).json()["items"]
        numbers = {person["first_name"]: person["progressive_number"] for person in people}
        assert numbers == {"Uno": 1, "Due": 2, "Tre": 3, "Quattro": 4}
        assert create("Cinque") == 5
