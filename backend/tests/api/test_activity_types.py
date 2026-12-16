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


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'types.db').as_posix()}",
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
        seed_activity_catalogue(session, rehearsal="2.00")
        session.commit()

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
        response = test_client.post(
            "/api/v1/auth/login",
            json={"email": "responsabile@example.it", "password": "correct horse battery staple"},
        )
        test_client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        yield test_client
    engine.dispose()


def _create(client: TestClient, name: str, plural: str, color: str = "#7F77DD") -> dict:
    response = client.post(
        "/api/v1/activity-types", json={"name": name, "plural_name": plural, "color": color}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _activity(client: TestClient, kind: str) -> dict:
    return client.post(
        "/api/v1/activities",
        json={"type": kind, "title": f"Attività {kind}", "starts_at": "2026-05-04T20:45"},
    )


def test_seeded_types_are_listed_in_order_with_colors(client: TestClient) -> None:
    listed = client.get("/api/v1/activity-types").json()
    assert [(t["code"], t["name"], t["color"]) for t in listed] == [
        ("rehearsal", "Prova", "#1D9E75"),
        ("concert", "Concerto", "#378ADD"),
        ("event", "Processione", "#BA7517"),
    ]


def test_new_type_gets_a_code_from_its_name_and_can_be_used(client: TestClient) -> None:
    created = _create(client, "Gita sociale", "Gite sociali", color="#c2507a")
    assert created["code"] == "gita-sociale"
    assert created["color"] == "#C2507A"  # stored upper-case
    assert created["display_order"] == 40
    again = _create(client, "Gita  Sociale!", "Altre gite")  # different name, same slug
    assert again["code"] == "gita-sociale-2"

    activity = _activity(client, "gita-sociale")
    assert activity.status_code == 201
    counted = {t["code"]: t["activity_count"] for t in client.get("/api/v1/activity-types").json()}
    assert counted["gita-sociale"] == 1

    duplicate = client.post(
        "/api/v1/activity-types",
        json={"name": " gita sociale ", "plural_name": "x", "color": "#378ADD"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "ACTIVITY_TYPE_NAME_EXISTS"

    bad_color = client.post(
        "/api/v1/activity-types", json={"name": "Altro", "plural_name": "Altri", "color": "blue"}
    )
    assert bad_color.status_code == 422


def test_rename_and_recolor_keep_the_code(client: TestClient) -> None:
    concert = next(t for t in client.get("/api/v1/activity-types").json() if t["code"] == "concert")
    updated = client.patch(
        f"/api/v1/activity-types/{concert['id']}",
        json={"version": concert["version"], "name": "Concerto in piazza", "color": "#5a6572"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["code"] == "concert"
    assert updated.json()["name"] == "Concerto in piazza"
    assert updated.json()["color"] == "#5A6572"

    stale = client.patch(
        f"/api/v1/activity-types/{concert['id']}",
        json={"version": concert["version"], "name": "Altro nome"},
    )
    assert stale.status_code == 409


def test_archived_type_stays_on_activities_but_is_not_offered(client: TestClient) -> None:
    event = next(t for t in client.get("/api/v1/activity-types").json() if t["code"] == "event")
    existing = _activity(client, "event").json()

    archived = client.delete(
        f"/api/v1/activity-types/{event['id']}", params={"version": event["version"]}
    )
    assert archived.status_code == 200
    assert "event" not in {t["code"] for t in client.get("/api/v1/activity-types").json()}
    everything = client.get("/api/v1/activity-types", params={"include_archived": True}).json()
    assert "event" in {t["code"] for t in everything}

    refused = _activity(client, "event")
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "INVALID_ACTIVITY_TYPE"
    assert _activity(client, "unknown").status_code == 409

    # The old activity keeps its type and can still be edited.
    edited = client.patch(
        f"/api/v1/activities/{existing['id']}",
        json={"version": existing["version"], "title": "Processione patronale"},
    )
    assert edited.status_code == 200
    assert edited.json()["type"] == "event"
    # Moving it to an archived type is not allowed.
    moved_back = client.patch(
        f"/api/v1/activities/{existing['id']}",
        json={"version": edited.json()["version"], "type": "concert"},
    )
    assert moved_back.status_code == 200
    to_archived = client.patch(
        f"/api/v1/activities/{existing['id']}",
        json={"version": moved_back.json()["version"], "type": "event"},
    )
    assert to_archived.status_code == 409


def test_last_active_type_cannot_be_archived(client: TestClient) -> None:
    types = client.get("/api/v1/activity-types").json()
    for item in types[:-1]:
        response = client.delete(
            f"/api/v1/activity-types/{item['id']}", params={"version": item["version"]}
        )
        assert response.status_code == 200
    last = types[-1]
    refused = client.delete(
        f"/api/v1/activity-types/{last['id']}", params={"version": last["version"]}
    )
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "ACTIVITY_TYPE_LAST_ACTIVE"


def test_refund_for_a_new_type_uses_its_configured_amount(client: TestClient) -> None:
    _create(client, "Sfilata", "Sfilate")
    person = client.post("/api/v1/people", json={"first_name": "Anna", "last_name": "Banda"})
    activity = _activity(client, "sfilata").json()

    rules = client.get("/api/v1/settings/activity-refund-rules").json()
    assert rules["amounts"]["sfilata"] == "0.00"
    saved = client.put(
        "/api/v1/settings/activity-refund-rules",
        json={**rules, "amounts": {**rules["amounts"], "sfilata": "7.50"}},
    )
    assert saved.status_code == 200, saved.text

    recorded = client.put(
        f"/api/v1/activities/{activity['id']}/attendances",
        json={"rows": [{"person_id": person.json()["id"], "attendance": "present"}]},
    )
    assert recorded.status_code == 200
    summary = client.get("/api/v1/activities/refund-summary").json()
    assert summary[0]["by_type"] == {"sfilata": "7.50"}
    assert summary[0]["total"] == "7.50"
