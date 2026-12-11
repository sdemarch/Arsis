from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from arsis.auth.service import bootstrap_first_responsible
from arsis.core.database import get_database_session
from arsis.generated.models import AppSetting, Base
from arsis.main import create_app


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'activity-roles.db').as_posix()}",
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
        session.add(
            AppSetting(
                key="activities.refund_rules",
                value='{"rehearsal":"2.00","concert":"8.00","event":"5.00"}',
            )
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
    with TestClient(application) as test_client:
        login = test_client.post(
            "/api/v1/auth/login",
            json={"email": "responsabile@example.it", "password": "correct horse battery staple"},
        )
        test_client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        yield test_client
    engine.dispose()


def _role(client: TestClient, name: str, bonus_type: str | None, value: str | None) -> dict:
    response = client.post(
        "/api/v1/activity-roles",
        json={"name": name, "bonus_type": bonus_type, "bonus_value": value},
    )
    assert response.status_code == 201, response.json()
    return response.json()


def _person(client: TestClient, name: str) -> int:
    first_name, last_name = name.split()
    response = client.post(
        "/api/v1/people", json={"first_name": first_name, "last_name": last_name}
    )
    return int(response.json()["id"])


def _concert(client: TestClient) -> int:
    response = client.post(
        "/api/v1/activities",
        json={"type": "concert", "title": "Concerto di Natale", "starts_at": "2026-12-20T21:00"},
    )
    assert response.status_code == 201
    return int(response.json()["id"])


def _save(client: TestClient, activity_id: int, *, rows=(), roles=()):
    return client.put(
        f"/api/v1/activities/{activity_id}/attendances",
        json={"rows": list(rows), "roles": list(roles)},
    )


def _by_name(response) -> dict[str, dict]:
    return {row["person_name"]: row for row in response.json()}


def test_roles_catalogue_is_configurable(client: TestClient) -> None:
    maestro = _role(client, "Maestro", "percentage", "20")
    assert (maestro["bonus_type"], maestro["bonus_value"]) == ("percentage", "20.00")
    plain = _role(client, "Presentatore", None, None)
    assert plain["bonus_type"] is None and plain["bonus_value"] is None
    assert plain["display_order"] > maestro["display_order"]

    duplicate = client.post("/api/v1/activity-roles", json={"name": " maestro "})
    assert duplicate.status_code == 409
    half_bonus = client.post(
        "/api/v1/activity-roles", json={"name": "Capobanda", "bonus_type": "fixed"}
    )
    assert half_bonus.status_code == 422
    too_much = client.post(
        "/api/v1/activity-roles",
        json={"name": "Capobanda", "bonus_type": "percentage", "bonus_value": "1500"},
    )
    assert too_much.status_code == 422

    updated = client.patch(
        f"/api/v1/activity-roles/{maestro['id']}",
        json={"version": maestro["version"], "bonus_type": "fixed", "bonus_value": "5"},
    ).json()
    assert (updated["bonus_type"], updated["bonus_value"]) == ("fixed", "5.00")
    cleared = client.patch(
        f"/api/v1/activity-roles/{maestro['id']}",
        json={"version": updated["version"], "bonus_type": None, "bonus_value": None},
    ).json()
    assert cleared["bonus_type"] is None
    renamed = client.patch(
        f"/api/v1/activity-roles/{maestro['id']}",
        json={"version": cleared["version"], "name": "Direttore"},
    ).json()
    assert renamed["name"] == "Direttore"

    archived = client.delete(
        f"/api/v1/activity-roles/{plain['id']}", params={"version": plain["version"]}
    )
    assert archived.status_code == 200 and archived.json()["archived_at"]
    assert [r["name"] for r in client.get("/api/v1/activity-roles").json()] == ["Direttore"]
    everything = client.get("/api/v1/activity-roles", params={"include_archived": True}).json()
    assert len(everything) == 2
    # A new role may reuse the name of an archived one.
    assert client.post("/api/v1/activity-roles", json={"name": "Presentatore"}).status_code == 201


def test_role_bonus_is_added_to_the_holder_reimbursement(client: TestClient) -> None:
    maestro = _role(client, "Maestro", "percentage", "20")
    presenter = _role(client, "Presentatore", "fixed", "3.00")
    _role(client, "Capobanda", None, None)
    anna = _person(client, "Anna Bianchi")
    bruno = _person(client, "Bruno Conti")
    activity = _concert(client)

    slots = client.get(f"/api/v1/activities/{activity}/roles").json()
    assert [(s["name"], s["person_id"]) for s in slots] == [
        ("Maestro", None),
        ("Presentatore", None),
        ("Capobanda", None),
    ]

    # Roles can be given before attendance is recorded: the bonus follows presence.
    saved = _save(
        client,
        activity,
        rows=[{"person_id": anna, "attendance": "present"}],
        roles=[
            {"role_id": maestro["id"], "person_id": anna},
            {"role_id": presenter["id"], "person_id": bruno},
        ],
    )
    assert saved.status_code == 200, saved.json()
    rows = _by_name(saved)
    assert rows["Anna Bianchi"]["roles"] == ["Maestro"]
    assert rows["Anna Bianchi"]["refund_flat_amount"] == "8.00"
    assert rows["Anna Bianchi"]["refund_role_bonus_amount"] == "1.60"
    assert rows["Anna Bianchi"]["refund_total"] == "9.60"
    assert rows["Bruno Conti"]["roles"] == ["Presentatore"]
    assert rows["Bruno Conti"]["attendance"] is None

    rows = _by_name(_save(client, activity, rows=[{"person_id": bruno, "attendance": "present"}]))
    assert rows["Bruno Conti"]["refund_role_bonus_amount"] == "3.00"
    assert rows["Bruno Conti"]["refund_total"] == "11.00"

    totals = client.get(f"/api/v1/activities/{activity}").json()
    assert totals["reimbursement_flat"] == "16.00"
    assert totals["reimbursement_role_bonus"] == "4.60"
    assert totals["reimbursement_total"] == "20.60"

    # Moving a role re-snapshots only the two people involved, with no attendance rows.
    rows = _by_name(_save(client, activity, roles=[{"role_id": maestro["id"], "person_id": bruno}]))
    assert rows["Anna Bianchi"]["roles"] == []
    assert rows["Anna Bianchi"]["refund_role_bonus_amount"] == "0.00"
    assert rows["Bruno Conti"]["roles"] == ["Maestro", "Presentatore"]
    assert rows["Bruno Conti"]["refund_role_bonus_amount"] == "4.60"

    rows = _by_name(
        _save(client, activity, roles=[{"role_id": presenter["id"], "person_id": None}])
    )
    assert rows["Bruno Conti"]["refund_role_bonus_amount"] == "1.60"

    # Absent: no reimbursement at all, the role stays assigned.
    rows = _by_name(_save(client, activity, rows=[{"person_id": bruno, "attendance": "absent"}]))
    assert rows["Bruno Conti"]["refund_total"] == "0.00"
    assert rows["Bruno Conti"]["roles"] == ["Maestro"]

    rows = _by_name(_save(client, activity, rows=[{"person_id": bruno, "attendance": "present"}]))
    summary = {
        row["person_name"]: row for row in client.get("/api/v1/activities/refund-summary").json()
    }
    # The bonus is part of the concert column: no separate roles column.
    assert summary["Bruno Conti"]["concert"] == "9.60"
    assert "role_bonus" not in summary["Bruno Conti"]
    assert summary["Bruno Conti"]["total"] == "9.60"
    participations = client.get(
        "/api/v1/activities/participations", params={"person_id": bruno}
    ).json()
    assert participations[0]["roles"] == ["Maestro"]
    assert participations[0]["reimbursement_role_bonus"] == "1.60"


def test_rule_changes_apply_only_to_later_recordings(client: TestClient) -> None:
    maestro = _role(client, "Maestro", "percentage", "50")
    anna = _person(client, "Anna Bianchi")
    activity = _concert(client)
    _save(
        client,
        activity,
        rows=[{"person_id": anna, "attendance": "present"}],
        roles=[{"role_id": maestro["id"], "person_id": anna}],
    )

    client.patch(
        f"/api/v1/activity-roles/{maestro['id']}",
        json={"version": maestro["version"], "bonus_type": "fixed", "bonus_value": "10"},
    )
    rows = _by_name(client.get(f"/api/v1/activities/{activity}/participants"))
    assert rows["Anna Bianchi"]["refund_role_bonus_amount"] == "4.00"

    # Archiving keeps the assignment and its recorded bonus visible on the activity.
    current = client.get("/api/v1/activity-roles").json()[0]
    client.delete(f"/api/v1/activity-roles/{maestro['id']}", params={"version": current["version"]})
    slots = client.get(f"/api/v1/activities/{activity}/roles").json()
    assert [(s["name"], s["archived"], s["person_name"]) for s in slots] == [
        ("Maestro", True, "Anna Bianchi")
    ]
    rows = _by_name(client.get(f"/api/v1/activities/{activity}/participants"))
    assert rows["Anna Bianchi"]["refund_role_bonus_amount"] == "4.00"


def test_invalid_role_assignments_are_rejected(client: TestClient) -> None:
    maestro = _role(client, "Maestro", "percentage", "20")
    retired = _role(client, "Alfiere", None, None)
    client.delete(f"/api/v1/activity-roles/{retired['id']}", params={"version": 1})
    anna = _person(client, "Anna Bianchi")
    activity = _concert(client)

    assert _save(client, activity).status_code == 422
    assert _save(client, activity, roles=[{"role_id": 999, "person_id": anna}]).status_code == 422
    assert (
        _save(client, activity, roles=[{"role_id": retired["id"], "person_id": anna}]).status_code
        == 422
    )
    assert (
        _save(client, activity, roles=[{"role_id": maestro["id"], "person_id": 999}]).status_code
        == 422
    )
    duplicated = _save(
        client,
        activity,
        roles=[
            {"role_id": maestro["id"], "person_id": anna},
            {"role_id": maestro["id"], "person_id": None},
        ],
    )
    assert duplicated.status_code == 422
    # Nothing was stored by the rejected requests.
    assert all(
        s["person_id"] is None for s in client.get(f"/api/v1/activities/{activity}/roles").json()
    )


def test_role_default_person_is_proposed_in_the_register(client: TestClient) -> None:
    anna = _person(client, "Anna Bianchi")
    retired = _person(client, "Elio Fabbri")
    version = client.get(f"/api/v1/people/{retired}").json()["version"]
    client.delete(f"/api/v1/people/{retired}", params={"version": version})

    created = client.post(
        "/api/v1/activity-roles", json={"name": "Maestro", "default_person_id": anna}
    )
    assert created.status_code == 201
    maestro = created.json()
    assert (maestro["default_person_id"], maestro["default_person_name"]) == (
        anna,
        "Anna Bianchi",
    )
    for person_id in (retired, 999):
        rejected = client.post(
            "/api/v1/activity-roles", json={"name": "Alfiere", "default_person_id": person_id}
        )
        assert rejected.status_code == 422

    # The default is only proposed: the activity's role stays empty until saved.
    activity = _concert(client)
    slot = client.get(f"/api/v1/activities/{activity}/roles").json()[0]
    assert (slot["person_id"], slot["default_person_id"]) == (None, anna)

    # Changing other fields keeps the default; null removes it.
    renamed = client.patch(
        f"/api/v1/activity-roles/{maestro['id']}",
        json={"version": maestro["version"], "name": "Direttore"},
    ).json()
    assert renamed["default_person_id"] == anna
    cleared = client.patch(
        f"/api/v1/activity-roles/{maestro['id']}",
        json={"version": renamed["version"], "default_person_id": None},
    ).json()
    assert (cleared["default_person_id"], cleared["default_person_name"]) == (None, None)
