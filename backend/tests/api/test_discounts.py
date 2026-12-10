from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from arsis.auth.service import bootstrap_first_responsible
from arsis.core.database import get_database_session
from arsis.discounts.calculation import age_on, discount_amount
from arsis.generated.models import Base
from arsis.main import create_app


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'discounts.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        bootstrap_first_responsible(
            session,
            email="responsabile@example.it",
            display_name="Responsabile",
            password="correct horse battery staple",
        )

    def override_session() -> Iterator[Session]:
        with factory() as session:
            try:
                yield session
            finally:
                if session.in_transaction():
                    session.rollback()

    application: FastAPI = create_app()
    application.dependency_overrides[get_database_session] = override_session
    with TestClient(application) as test_client:
        login = test_client.post(
            "/api/v1/auth/login",
            json={"email": "responsabile@example.it", "password": "correct horse battery staple"},
        )
        test_client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield test_client
    engine.dispose()


def _person(
    client: TestClient, first_name: str, *, role: str, birth_date: str | None = None
) -> int:
    person = client.post(
        "/api/v1/people",
        json={"first_name": first_name, "last_name": "Test", "birth_date": birth_date},
    ).json()
    client.post(
        f"/api/v1/people/{person['id']}/roles",
        json={"role_type": role, "start_date": "2020-01-01"},
    )
    return int(person["id"])


def _course(client: TestClient, teacher_id: int, fee: str, name: str = "Pianoforte") -> int:
    response = client.post(
        "/api/v1/courses",
        json={
            "name": name,
            "mode": "individual",
            "category": "instrument",
            "teacher_person_id": teacher_id,
            "annual_fee": fee,
            "color": "#378ADD",
        },
    )
    assert response.status_code == 201, response.json()
    return int(response.json()["id"])


def _enroll(client: TestClient, course_id: int, student_id: int) -> dict[str, Any]:
    response = client.post(
        "/api/v1/enrollments",
        json={
            "course_id": course_id,
            "student_person_id": student_id,
            "enrolled_on": "2026-09-01",
            "starts_on": "2026-09-15",
        },
    )
    assert response.status_code == 201, response.json()
    return dict(response.json())


def _rule(client: TestClient, **payload: Any) -> dict[str, Any]:
    response = client.post("/api/v1/discount-rules", json=payload)
    assert response.status_code == 201, response.json()
    return dict(response.json())


def test_calculation_helpers() -> None:
    assert discount_amount(Decimal("600"), "percentage", Decimal("15")) == Decimal("90.00")
    assert discount_amount(Decimal("100"), "fixed", Decimal("150")) == Decimal("100.00")
    assert age_on("2012-09-15", "2026-09-14") == 13
    assert age_on("2012-09-15", "2026-09-15") == 14


def test_rules_validation(client: TestClient) -> None:
    no_age = client.post(
        "/api/v1/discount-rules",
        json={
            "name": "Under",
            "condition_type": "age_under",
            "discount_type": "fixed",
            "value": "10",
        },
    )
    assert no_age.status_code == 422
    too_much = client.post(
        "/api/v1/discount-rules",
        json={
            "name": "Fratelli",
            "condition_type": "sibling",
            "discount_type": "percentage",
            "value": "120",
        },
    )
    assert too_much.status_code == 422
    rule = _rule(
        client,
        name="Fratelli",
        condition_type="sibling",
        max_age=30,
        discount_type="percentage",
        value="10",
    )
    assert rule["max_age"] is None  # only meaningful for the age rule


def test_every_sibling_gets_the_discount(client: TestClient) -> None:
    teacher = _person(client, "Elena", role="teacher")
    course = _course(client, teacher, "600.00")
    _rule(client, name="Fratelli", condition_type="sibling", discount_type="percentage", value="20")
    first = _person(client, "Anna", role="student")
    second = _person(client, "Luca", role="student")

    first_enrollment = _enroll(client, course, first)
    assert first_enrollment["discount"] is None
    assert first_enrollment["annual_fee"] == "600.00"
    assert first_enrollment["final_fee"] == "600.00"

    linked = client.post(f"/api/v1/people/{first}/family", json={"person_id": second})
    assert [member["id"] for member in linked.json()] == [second]

    second_enrollment = _enroll(client, course, second)
    assert second_enrollment["discount"]["rule_name"] == "Fratelli"
    assert second_enrollment["final_fee"] == "480.00"
    # The sibling who enrolled first gets it too.
    refreshed = client.get(f"/api/v1/enrollments/{first_enrollment['id']}").json()
    assert refreshed["discount"]["amount"] == "120.00"
    assert refreshed["final_fee"] == "480.00"

    # Leaving the family removes it from both.
    assert client.delete(f"/api/v1/people/{second}/family").status_code == 204
    assert client.get(f"/api/v1/people/{first}/family").json() == []
    for enrollment_id in (first_enrollment["id"], second_enrollment["id"]):
        assert client.get(f"/api/v1/enrollments/{enrollment_id}").json()["discount"] is None


def test_age_rule_and_best_discount_only(client: TestClient) -> None:
    teacher = _person(client, "Elena", role="teacher")
    course = _course(client, teacher, "500.00")
    _rule(
        client,
        name="Under 14",
        condition_type="age_under",
        max_age=14,
        discount_type="fixed",
        value="50",
    )
    _rule(client, name="Fratelli", condition_type="sibling", discount_type="percentage", value="20")
    young = _person(client, "Giulio", role="student", birth_date="2013-01-10")  # 13 at start
    adult = _person(client, "Sara", role="student", birth_date="1990-05-03")
    unknown = _person(client, "Ugo", role="student")  # no birth date: age rule cannot apply

    assert _enroll(client, course, young)["discount"]["rule_name"] == "Under 14"
    assert _enroll(client, course, adult)["discount"] is None
    assert _enroll(client, course, unknown)["discount"] is None

    # Young is now also a sibling: 20% (100) beats the fixed 50, and only one applies.
    client.post(f"/api/v1/people/{young}/family", json={"person_id": adult})
    enrollments = client.get("/api/v1/enrollments").json()["items"]
    by_student = {item["student_person_id"]: item for item in enrollments}
    assert by_student[young]["discount"]["rule_name"] == "Fratelli"
    assert by_student[young]["final_fee"] == "400.00"
    assert by_student[adult]["final_fee"] == "400.00"


def test_course_scope_manual_override_and_apply(client: TestClient) -> None:
    teacher = _person(client, "Elena", role="teacher")
    piano = _course(client, teacher, "600.00", "Pianoforte")
    guitar = _course(client, teacher, "400.00", "Chitarra")
    student = _person(client, "Anna", role="student", birth_date="2015-03-01")

    guitar_enrollment = _enroll(client, guitar, student)
    rule = _rule(
        client,
        name="Under 18 piano",
        condition_type="age_under",
        max_age=18,
        discount_type="percentage",
        value="10",
        course_id=piano,
    )
    piano_enrollment = _enroll(client, piano, student)
    assert piano_enrollment["discount"]["amount"] == "60.00"
    assert client.get(f"/api/v1/enrollments/{guitar_enrollment['id']}").json()["discount"] is None

    # A manual discount wins and is kept when the rules are applied again.
    manual = client.put(
        f"/api/v1/enrollments/{piano_enrollment['id']}/discount",
        json={"discount_type": "fixed", "value": "0", "reason": "Accordo specifico"},
    ).json()
    assert manual["discount"]["manual"] is True
    assert manual["final_fee"] == "600.00"

    # A rule change reaches existing enrollments only through "apply".
    widened = client.patch(
        f"/api/v1/discount-rules/{rule['id']}", json={"version": rule["version"], "course_id": None}
    )
    assert widened.status_code == 200, widened.json()
    assert client.get(f"/api/v1/enrollments/{guitar_enrollment['id']}").json()["discount"] is None
    applied = client.post("/api/v1/discount-rules/apply").json()
    assert applied == {"updated_enrollments": 1}
    assert (
        client.get(f"/api/v1/enrollments/{guitar_enrollment['id']}").json()["final_fee"] == "360.00"
    )
    assert (
        client.get(f"/api/v1/enrollments/{piano_enrollment['id']}").json()["final_fee"] == "600.00"
    )

    # Back to the rules.
    restored = client.delete(f"/api/v1/enrollments/{piano_enrollment['id']}/discount").json()
    assert restored["discount"]["manual"] is False
    assert restored["final_fee"] == "540.00"


def test_family_merge_and_self_link(client: TestClient) -> None:
    a, b, c, d = (_person(client, name, role="student") for name in ("A", "B", "C", "D"))
    client.post(f"/api/v1/people/{a}/family", json={"person_id": b})
    client.post(f"/api/v1/people/{c}/family", json={"person_id": d})
    merged = client.post(f"/api/v1/people/{a}/family", json={"person_id": c}).json()
    assert sorted(member["id"] for member in merged) == sorted([b, c, d])
    assert client.post(f"/api/v1/people/{a}/family", json={"person_id": a}).status_code == 409
    family_ids = {client.get(f"/api/v1/people/{pid}").json()["family_id"] for pid in (a, b, c, d)}
    assert len(family_ids) == 1 and None not in family_ids


def test_people_search_matches_every_word(client: TestClient) -> None:
    for first, last in (("Anna", "Neri"), ("Anna", "Rossi"), ("Luca", "Neri")):
        client.post("/api/v1/people", json={"first_name": first, "last_name": last})
    found = client.get("/api/v1/people", params={"q": "anna neri"}).json()["items"]
    assert [(p["first_name"], p["last_name"]) for p in found] == [("Anna", "Neri")]
    assert len(client.get("/api/v1/people", params={"q": "neri"}).json()["items"]) == 2


def test_people_search_by_active_role(client: TestClient) -> None:
    student = _person(client, "Anna", role="student")
    _person(client, "Anna", role="teacher")
    found = client.get("/api/v1/people", params={"q": "anna", "role": "student"}).json()["items"]
    assert [person["id"] for person in found] == [student]
