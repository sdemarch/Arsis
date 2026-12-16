"""RB-19: milestones on attendance and reimbursements, reset per person keeping the excess."""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from arsis.auth.service import bootstrap_first_responsible
from arsis.core.database import get_database_session
from arsis.generated.models import Base
from arsis.main import create_app
from tests.support import seed_activity_catalogue

RULES = {
    "rehearsal": "2.00",
    "concert": "10.00",
    "event": "5.00",
    "mileage": {
        "enabled_types": ["event"],
        "rate_per_km": "0.00",
        "passenger_bonus_pct": 0,
        "max_bonus_passengers": 4,
    },
}


@pytest.fixture
def app(tmp_path) -> Iterator[FastAPI]:
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'milestones.db').as_posix()}",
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
        seed_activity_catalogue(
            session,
            rehearsal=RULES["rehearsal"],
            concert=RULES["concert"],
            event=RULES["event"],
            mileage=RULES["mileage"],
        )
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
    engine.dispose()


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/v1/auth/login",
            json={"email": "responsabile@example.it", "password": "correct horse battery staple"},
        )
        test_client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        yield test_client


def _person(client: TestClient, first_name: str) -> int:
    response = client.post("/api/v1/people", json={"first_name": first_name, "last_name": "Banda"})
    assert response.status_code == 201
    return int(response.json()["id"])


def _attend(client: TestClient, kind: str, present: list[int], times: int = 1) -> None:
    for index in range(times):
        activity = client.post(
            "/api/v1/activities",
            json={
                "type": kind,
                "title": f"{kind} {index}",
                "starts_at": f"2026-03-{index + 1:02d}T20:45",
            },
        ).json()
        response = client.put(
            f"/api/v1/activities/{activity['id']}/attendances",
            json={"rows": [{"person_id": pid, "attendance": "present"} for pid in present]},
        )
        assert response.status_code == 200


def _milestone(
    client: TestClient, name: str, metric: str, threshold: str, types: list[str] | None = None
) -> dict:
    response = client.post(
        "/api/v1/milestones",
        json={
            "name": name,
            "metric": metric,
            "threshold": threshold,
            "activity_types": types or [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _entry(client: TestClient, milestone_id: int) -> dict:
    board = client.get("/api/v1/milestones/board")
    assert board.status_code == 200
    return next(e for e in board.json() if e["milestone"]["id"] == milestone_id)


def test_new_milestone_counts_history_and_reset_keeps_excess(client: TestClient) -> None:
    anna, bruno = _person(client, "Anna"), _person(client, "Bruno")
    _attend(client, "rehearsal", [anna, bruno], times=3)
    _attend(client, "rehearsal", [anna], times=2)
    milestone = _milestone(client, "Due prove", "attendance_count", "2", ["rehearsal"])
    assert milestone["threshold"] == "2.00"

    entry = _entry(client, milestone["id"])
    reached = {row["person_id"]: row for row in entry["reached"]}
    assert reached[anna]["progress"] == "5.00"
    assert reached[anna]["times_reached"] == 2
    assert reached[bruno]["times_reached"] == 1
    assert entry["in_progress"] == []

    reset = client.post(
        f"/api/v1/milestones/{milestone['id']}/resets", json={"person_ids": [anna, bruno]}
    )
    assert reset.status_code == 200
    reached = {row["person_id"]: row for row in reset.json()["reached"]}
    in_progress = {row["person_id"]: row for row in reset.json()["in_progress"]}
    assert reached[anna]["progress"] == "3.00"  # 5 − 2: still reached once
    assert in_progress[bruno]["progress"] == "1.00"  # 3 − 2: excess kept
    assert in_progress[bruno]["remaining"] == "1.00"

    refused = client.post(
        f"/api/v1/milestones/{milestone['id']}/resets", json={"person_ids": [bruno]}
    )
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "MILESTONE_NOT_REACHED"

    undone = client.delete(
        f"/api/v1/milestones/{milestone['id']}/resets/{in_progress[bruno]['last_reset_id']}"
    )
    assert undone.status_code == 200
    assert {row["person_id"] for row in undone.json()["reached"]} == {anna, bruno}


def test_reimbursement_and_type_metrics(client: TestClient) -> None:
    anna = _person(client, "Anna")
    _attend(client, "concert", [anna], times=2)  # 2 × 10 €
    _attend(client, "rehearsal", [anna], times=3)  # 3 × 2 €
    money = _milestone(client, "Cassa", "reimbursement_total", "25.50")
    _attend(client, "event", [anna], times=1)  # 1 × 5 €
    concerts = _milestone(client, "Concerti", "attendance_count", "3", ["concert"])
    # Several types add up; the order sent does not matter, the catalogue order is kept.
    outdoor = _milestone(client, "Uscite", "attendance_count", "3", ["event", "concert"])
    total = _milestone(client, "Presenze", "attendance_count", "6")

    assert concerts["activity_types"] == ["concert"]
    assert outdoor["activity_types"] == ["concert", "event"]
    assert total["activity_types"] == []
    assert _entry(client, money["id"])["reached"][0]["progress"] == "31.00"
    assert _entry(client, concerts["id"])["in_progress"][0]["remaining"] == "1.00"
    assert _entry(client, outdoor["id"])["reached"][0]["times_reached"] == 1
    assert _entry(client, total["id"])["reached"][0]["times_reached"] == 1

    # Narrowing the types recomputes progress from the whole history.
    narrowed = client.patch(
        f"/api/v1/milestones/{outdoor['id']}",
        json={"version": outdoor["version"], "activity_types": ["event"]},
    )
    assert narrowed.status_code == 200, narrowed.text
    assert narrowed.json()["version"] == outdoor["version"] + 1
    assert _entry(client, outdoor["id"])["in_progress"][0]["progress"] == "1.00"


def test_milestone_configuration_rules(client: TestClient) -> None:
    fractional = client.post(
        "/api/v1/milestones",
        json={"name": "Prove", "metric": "attendance_count", "threshold": "2.5"},
    )
    assert fractional.status_code == 422

    unknown_type = client.post(
        "/api/v1/milestones",
        json={
            "name": "Gite",
            "metric": "attendance_count",
            "threshold": "1",
            "activity_types": ["gita"],
        },
    )
    assert unknown_type.status_code == 422
    types_on_money = client.post(
        "/api/v1/milestones",
        json={
            "name": "Cassa",
            "metric": "reimbursement_total",
            "threshold": "1",
            "activity_types": ["concert"],
        },
    )
    assert types_on_money.status_code == 422

    created = _milestone(client, "Prove", "attendance_count", "10", ["rehearsal"])
    duplicate = client.post(
        "/api/v1/milestones",
        json={"name": " prove ", "metric": "attendance_count", "threshold": "1"},
    )
    assert duplicate.status_code == 409

    updated = client.patch(
        f"/api/v1/milestones/{created['id']}",
        json={
            "version": created["version"],
            "metric": "reimbursement_total",
            "threshold": "150.00",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["threshold"] == "150.00"
    # A reimbursement milestone counts every activity: its types are cleared.
    assert updated.json()["activity_types"] == []

    archived = client.delete(
        f"/api/v1/milestones/{created['id']}", params={"version": updated.json()["version"]}
    )
    assert archived.status_code == 200
    assert client.get("/api/v1/milestones/board").json() == []
    listed = client.get("/api/v1/milestones", params={"include_archived": True}).json()
    assert listed["items"][0]["archived_at"] is not None


def _log(client: TestClient, **params: object) -> list[dict]:
    response = client.get("/api/v1/milestones/achievements", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_achievement_log_follows_attendance_resets_and_undo(client: TestClient) -> None:
    """RB-20: each threshold covered is logged; resets close entries, undo reopens them."""
    anna = _person(client, "Anna")
    milestone = _milestone(client, "Due prove", "attendance_count", "2", ["rehearsal"])
    assert _log(client) == []

    _attend(client, "rehearsal", [anna], times=2)  # reached while recording attendance
    (entry,) = _log(client, status="open")
    assert entry["person_id"] == anna
    assert entry["milestone_name"] == "Due prove"
    assert entry["progress"] == "2.00"
    assert entry["reached_at"]
    board = _entry(client, milestone["id"])
    assert board["reached"][0]["reached_at"] == entry["reached_at"]

    reset = client.post(
        f"/api/v1/milestones/{milestone['id']}/resets", json={"person_ids": [anna]}
    ).json()
    assert reset["in_progress"][0]["reached_at"] is None
    (closed,) = _log(client, status="reset")
    assert closed["id"] == entry["id"]
    assert closed["closed_at"] is not None
    assert _log(client, status="open") == []

    reset_id = reset["in_progress"][0]["last_reset_id"]
    client.delete(f"/api/v1/milestones/{milestone['id']}/resets/{reset_id}")
    (reopened,) = _log(client, status="open")
    assert reopened["id"] == entry["id"]  # same entry, original date kept
    assert reopened["reached_at"] == entry["reached_at"]
    assert reopened["reset_id"] is None


def test_achievements_revoked_when_progress_drops(client: TestClient) -> None:
    anna = _person(client, "Anna")
    _attend(client, "rehearsal", [anna], times=3)
    milestone = _milestone(client, "Tre prove", "attendance_count", "3", ["rehearsal"])
    assert len(_log(client, status="open")) == 1  # history counted at creation

    extra = client.post(
        "/api/v1/activities",
        json={"type": "rehearsal", "title": "Extra", "starts_at": "2026-04-01T20:45"},
    ).json()
    client.put(
        f"/api/v1/activities/{extra['id']}/attendances",
        json={"rows": [{"person_id": anna, "attendance": "present"}]},
    )
    # Lowering the threshold to 2: four rehearsals cover it twice.
    updated = client.patch(
        f"/api/v1/milestones/{milestone['id']}",
        json={"version": milestone["version"], "threshold": "2"},
    ).json()
    assert len(_log(client, status="open")) == 2

    archived = client.delete(
        f"/api/v1/activities/{extra['id']}", params={"version": extra["version"]}
    )
    assert archived.status_code == 200
    assert len(_log(client, status="open")) == 1  # three rehearsals cover 2 only once
    client.patch(
        f"/api/v1/milestones/{milestone['id']}",
        json={"version": updated["version"], "threshold": "5"},
    )
    assert _log(client, status="open") == []
    revoked = _log(client, status="revoked")
    assert len(revoked) == 2
    assert all(row["closed_at"] for row in revoked)
    assert len(_log(client, person_id=anna)) == 2
