import re
from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from arsis.accounting.reports import (
    AccountRow,
    BalanceReport,
    build_balance_report,
    euro,
    full_report_pdf,
    summary_pdf,
)
from arsis.auth.service import bootstrap_first_responsible
from arsis.core.database import get_database_session
from arsis.generated.models import (
    AccountingCategory,
    AccountingMovement,
    AccountingOpeningBalance,
    AppSetting,
    Base,
)
from arsis.main import create_app


@pytest.fixture
def factory(tmp_path) -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'reports.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions() as session:
        bootstrap_first_responsible(
            session,
            email="responsabile@example.it",
            display_name="Responsabile",
            password="correct horse battery staple",
        )
        session.add(AppSetting(key="organization.name", value='"Banda Città di Prova"'))
        session.commit()
    yield sessions
    engine.dispose()


@pytest.fixture
def client(factory: sessionmaker[Session]) -> Iterator[TestClient]:
    def override_session() -> Iterator[Session]:
        with factory() as session:
            try:
                yield session
            finally:
                if session.in_transaction():
                    session.rollback()

    application = create_app()
    application.dependency_overrides[get_database_session] = override_session
    with TestClient(application) as test_client:
        login = test_client.post(
            "/api/v1/auth/login",
            json={"email": "responsabile@example.it", "password": "correct horse battery staple"},
        )
        test_client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield test_client


def _seed(session: Session, *, categories: int = 2, per_category: int = 2) -> None:
    """Opening balances and a few movements in 2026, plus one in 2025 that must be ignored."""
    session.add_all(
        [
            AccountingOpeningBalance(fiscal_year=2026, account="bank", amount=Decimal("1000.00")),
            AccountingOpeningBalance(fiscal_year=2026, account="cash", amount=Decimal("50.00")),
        ]
    )
    created = []
    for index in range(categories):
        direction = "income" if index % 2 == 0 else "expense"
        category = AccountingCategory(name=f"Categoria {index:02d}", direction=direction)
        session.add(category)
        created.append(category)
    session.flush()
    for index, category in enumerate(created):
        for step in range(per_category):
            session.add(
                AccountingMovement(
                    occurred_on=f"2026-{(index + step) % 12 + 1:02d}-{step % 28 + 1:02d}",
                    direction=category.direction,
                    account="bank" if step % 2 == 0 else "cash",
                    category_id=category.id,
                    amount=Decimal(10 * (index + 1)),
                    subject=f"Soggetto {index}-{step}",
                    description="Descrizione con àccenti & <simboli>",
                    document_reference=None,
                )
            )
    session.add(
        AccountingMovement(
            occurred_on="2025-12-31",
            direction="income",
            account="bank",
            category_id=created[0].id,
            amount=Decimal("999.00"),
            subject="Anno precedente",
            description="Fuori esercizio",
        )
    )
    session.commit()


def _pages(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page[^s]", pdf))


def test_report_figures_match_the_balance(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        _seed(session)
        report = build_balance_report(session, 2026, now=datetime(2026, 12, 11, 9, 30))

    assert report.organization == "Banda Città di Prova"
    assert [row.label for row in report.accounts] == ["Banca", "Cassa"]
    # Category 00 (income, 10 €) twice, category 01 (expense, 20 €) twice.
    assert report.total.opening == Decimal("1050.00")
    assert (report.total.income, report.total.expense) == (Decimal("20"), Decimal("40"))
    assert report.result == Decimal("-20")
    assert report.total.closing == Decimal("1030.00")
    assert [(c.name, c.share) for c in report.income_categories] == [
        ("Categoria 00", Decimal("100.0"))
    ]

    # Chronological, the previous year excluded, running balance ending on the closing one.
    dates = [row.occurred_on for row in report.movements]
    assert dates == sorted(dates) and len(dates) == 4
    assert report.movements[-1].balance == report.total.closing
    assert sum((month.net for month in report.months), Decimal(0)) == report.result
    assert len(report.months) == 12


def test_empty_year_still_produces_documents(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        report = build_balance_report(session, 2030)
    assert report.movements == [] and report.total.closing == Decimal("0.00")
    assert full_report_pdf(report).startswith(b"%PDF")
    assert _pages(summary_pdf(report)) == 1


def test_summary_is_one_page_even_with_many_categories(
    factory: sessionmaker[Session],
) -> None:
    with factory() as session:
        _seed(session, categories=40, per_category=10)
        report = build_balance_report(session, 2026)
    assert len(report.income_categories) == 20
    assert _pages(summary_pdf(report)) == 1
    # 400 movements do not fit on one page: the full report spans several.
    assert _pages(full_report_pdf(report)) > 3


def test_pdf_endpoints_download_files(client: TestClient, factory: sessionmaker[Session]) -> None:
    with factory() as session:
        _seed(session)

    full = client.get("/api/v1/accounting/reports/2026/balance.pdf")
    assert full.status_code == 200
    assert full.headers["content-type"] == "application/pdf"
    assert 'filename="bilancio-2026.pdf"' in full.headers["content-disposition"]
    assert full.content.startswith(b"%PDF")

    summary = client.get("/api/v1/accounting/reports/2026/summary.pdf")
    assert summary.status_code == 200
    assert 'filename="riepilogo-bilancio-2026.pdf"' in summary.headers["content-disposition"]
    assert _pages(summary.content) == 1

    assert client.get("/api/v1/accounting/reports/1999/summary.pdf").status_code == 422
    client.headers.pop("Authorization")
    assert client.get("/api/v1/accounting/reports/2026/balance.pdf").status_code == 401


def test_euro_uses_italian_format() -> None:
    assert euro(Decimal("1234567.5")) == "1.234.567,50 €"
    assert euro(Decimal("-0.4")) == "-0,40 €"
    assert euro(None) == ""


def test_documents_render_from_figures_alone() -> None:
    """Rendering needs no database: the report figures are enough."""
    zero = Decimal("0.00")
    report = BalanceReport(
        organization="",
        fiscal_year=2026,
        generated_at=datetime(2026, 1, 1),
        accounts=[],
        total=AccountRow(label="Totale", opening=zero, income=zero, expense=zero, closing=zero),
        income_categories=[],
        expense_categories=[],
        movements=[],
        months=[],
    )
    assert _pages(summary_pdf(report)) == 1
    assert full_report_pdf(report).startswith(b"%PDF")
