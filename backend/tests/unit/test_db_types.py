from datetime import UTC, date, datetime, time

from sqlalchemy.dialects import postgresql

from arsis.core.db_types import IsoDate, IsoTime, JsonText, LocalTimestamp, UtcTimestamp

DIALECT = postgresql.dialect()  # type: ignore[no-untyped-call]


def test_local_timestamps_are_wall_clock_time_in_the_association_zone() -> None:
    column = LocalTimestamp()
    stored = column.process_bind_param("2026-07-10T20:45", DIALECT)
    assert stored == datetime(2026, 7, 10, 18, 45, tzinfo=UTC)
    assert column.process_result_value(stored, DIALECT) == "2026-07-10T20:45"
    # An explicit offset is honoured, then shown in local time.
    winter = column.process_bind_param("2026-01-10T20:45:30+00:00", DIALECT)
    assert column.process_result_value(winter, DIALECT) == "2026-01-10T21:45:30"


def test_utc_timestamps_round_trip_with_z() -> None:
    column = UtcTimestamp()
    stored = column.process_bind_param("2026-05-01T10:00:00Z", DIALECT)
    assert column.process_result_value(stored, DIALECT) == "2026-05-01T10:00:00Z"


def test_dates_times_and_json_keep_their_text_form() -> None:
    assert IsoDate().process_bind_param("2026-05-01", DIALECT) == date(2026, 5, 1)
    assert IsoDate().process_result_value(date(2026, 5, 1), DIALECT) == "2026-05-01"
    assert IsoTime().process_bind_param("18:30", DIALECT) == time(18, 30)
    assert IsoTime().process_result_value(time(18, 30), DIALECT) == "18:30"
    assert JsonText().process_bind_param('{"a": [1, "è"]}', DIALECT) == {"a": [1, "è"]}
    assert JsonText().process_result_value({"a": [1, "è"]}, DIALECT) == '{"a":[1,"è"]}'
