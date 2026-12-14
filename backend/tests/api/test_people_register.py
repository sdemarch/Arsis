import re
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from arsis.auth.service import bootstrap_first_responsible
from arsis.core.database import get_database_session
from arsis.generated.models import AppSetting, Base, Family, Person, PersonRole, RoleType
from arsis.main import create_app
from arsis.people.register import build_register, register_pdf


@pytest.fixture
def factory(tmp_path) -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'register.db').as_posix()}",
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
        session.add(AppSetting(key="organization.name", value='"Filarmonica di prova"'))
        session.add_all(
            [
                RoleType(code="member", name="Socio", plural_name="Soci", display_order=10),
                RoleType(
                    code="musician", name="Musicante", plural_name="Musicanti", display_order=20
                ),
            ]
        )
        family = Family()
        session.add(family)
        session.flush()
        anna = Person(
            first_name="Anna",
            last_name="Rossi",
            progressive_number=2,
            membership_number="T-2",
            birth_date="1990-04-12",
            birth_place="Biella",
            tax_code="RSSNNA90D52A859X",
            residence_address="Via Roma 1, Biella",
            email="anna@example.it",
            phone="333 1234567",
            admission_date="2020-01-15",
            registration_date="2020-01-20",
            notes="Consigliera",
            family_id=family.id,
        )
        marco = Person(
            first_name="Marco",
            last_name="Rossi",
            progressive_number=1,
            withdrawal_date="2025-06-30",
            admission_date="2019-03-01",
            family_id=family.id,
        )
        archived = Person(
            first_name="Ex", last_name="Socio", progressive_number=3, archived_at="2026-01-01"
        )
        # A musician but not a member: not in the register, yet named as Anna's relative.
        luca = Person(
            first_name="Luca", last_name="Rossi", progressive_number=4, family_id=family.id
        )
        session.add_all([anna, marco, archived, luca])
        session.flush()
        session.add_all(
            [
                PersonRole(person_id=luca.id, role_type="musician", start_date="2022-01-01"),
                PersonRole(person_id=archived.id, role_type="member", start_date="2018-01-01"),
                PersonRole(person_id=anna.id, role_type="member", start_date="2020-01-15"),
                PersonRole(person_id=anna.id, role_type="musician", start_date="2021-01-01"),
                PersonRole(
                    person_id=marco.id,
                    role_type="member",
                    start_date="2019-03-01",
                    status="inactive",
                    end_date="2025-06-30",
                ),
            ]
        )
        session.commit()
    yield factory
    engine.dispose()


def test_register_lists_every_field_by_progressive_number(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        register = build_register(session)

    assert register.organization == "Filarmonica di prova"
    # Only soci, former ones included; archived people and non-members are left out.
    assert [(row.progressive_number, row.first_name) for row in register.rows] == [
        (1, "Marco"),
        (2, "Anna"),
    ]
    marco, anna = register.rows
    assert anna.roles == ["Socio", "Musicante"]
    assert anna.family == ["Marco Rossi", "Luca Rossi"]
    assert marco.family == ["Anna Rossi", "Luca Rossi"]
    assert (anna.tax_code, anna.membership_number, anna.notes) == (
        "RSSNNA90D52A859X",
        "T-2",
        "Consigliera",
    )
    assert marco.roles == [] and marco.withdrawn
    assert register.withdrawn_count == 1

    pdf = register_pdf(register)
    assert pdf.startswith(b"%PDF")
    assert b"/Title (Libro soci)" in pdf


def test_long_register_spans_several_landscape_pages(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        people = [
            Person(first_name=f"Nome{i}", last_name="Cognome", progressive_number=10 + i)
            for i in range(120)
        ]
        session.add_all(people)
        session.flush()
        session.add_all(
            PersonRole(person_id=person.id, role_type="member", start_date="2026-01-01")
            for person in people
        )
        session.commit()
        pdf = register_pdf(build_register(session))
    pages = re.findall(rb"/MediaBox \[ 0 0 ([\d.]+) ([\d.]+) \]", pdf)
    assert len(pages) > 2
    assert all(float(width) > float(height) for width, height in pages)


def test_register_endpoint_downloads_the_pdf(factory: sessionmaker[Session]) -> None:
    def override_session() -> Iterator[Session]:
        with factory() as session:
            yield session

    application = create_app()
    application.dependency_overrides[get_database_session] = override_session
    with TestClient(application) as client:
        assert client.get("/api/v1/people/register.pdf").status_code == 401
        token = client.post(
            "/api/v1/auth/login",
            json={"email": "responsabile@example.it", "password": "correct horse battery staple"},
        ).json()["access_token"]
        response = client.get(
            "/api/v1/people/register.pdf", headers={"Authorization": f"Bearer {token}"}
        )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert 'filename="libro-soci.pdf"' in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF")
