"""Reference data helpers. The ``database`` fixture already provisions the default
catalogues, as a deploy would; these only adjust them for a test."""

import json
from typing import Any

from sqlalchemy.orm import Session

from arsis.generated.models import AppSetting


def seed_activity_types(session: Session) -> None:
    """Rehearsal, concert and event already exist: provisioning creates them."""


def seed_activity_catalogue(
    session: Session,
    *,
    rehearsal: str = "0.00",
    concert: str = "0.00",
    event: str = "0.00",
    mileage: dict[str, Any] | None = None,
) -> None:
    """Set the refund rules setting, in the format of changeset 0021."""
    value: dict[str, Any] = {
        "amounts": {"rehearsal": rehearsal, "concert": concert, "event": event}
    }
    if mileage is not None:
        value["mileage"] = mileage
    session.merge(AppSetting(key="activities.refund_rules", value=json.dumps(value)))
