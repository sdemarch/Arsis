"""Reference data that migrations seed in production, for tests built with create_all."""

import json
from typing import Any

from sqlalchemy.orm import Session

from arsis.generated.models import ActivityType, AppSetting

ACTIVITY_TYPES = (
    ("rehearsal", "Prova", "Prove", "#1D9E75"),
    ("concert", "Concerto", "Concerti", "#378ADD"),
    ("event", "Processione", "Processioni", "#BA7517"),
)


def seed_activity_types(session: Session) -> None:
    """The three activity types changeset 0021 creates."""
    session.add_all(
        ActivityType(
            code=code, name=name, plural_name=plural, color=color, display_order=(index + 1) * 10
        )
        for index, (code, name, plural, color) in enumerate(ACTIVITY_TYPES)
    )


def seed_activity_catalogue(
    session: Session,
    *,
    rehearsal: str = "0.00",
    concert: str = "0.00",
    event: str = "0.00",
    mileage: dict[str, Any] | None = None,
) -> None:
    """Activity types plus the refund rules setting, in the format of changeset 0021."""
    seed_activity_types(session)
    value: dict[str, Any] = {
        "amounts": {"rehearsal": rehearsal, "concert": concert, "event": event}
    }
    if mileage is not None:
        value["mileage"] = mileage
    session.add(AppSetting(key="activities.refund_rules", value=json.dumps(value)))
