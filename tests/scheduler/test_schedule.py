# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from trading_r1.scheduler.schedule import Schedule, ScheduleError

_NOW = datetime(2026, 3, 2, 12, 0, tzinfo=UTC)  # a Monday


def test_preset_every_day_builds_a_cron_expression() -> None:
    schedule = Schedule.preset("day", "08:30", None, "UTC")

    assert (schedule.kind, schedule.cron, schedule.tz) == ("cron", "30 8 * * *", "UTC")


def test_preset_weekdays_uses_monday_to_friday() -> None:
    assert Schedule.preset("weekdays", "07:05", None, "UTC").cron == "5 7 * * 1-5"


@pytest.mark.parametrize(("weekday", "dow"), [("mon", "1"), ("sat", "6"), ("sun", "0")])
def test_preset_week_maps_weekday_to_cron_day(weekday: str, dow: str) -> None:
    assert Schedule.preset("week", "09:00", weekday, "UTC").cron == f"0 9 * * {dow}"


@pytest.mark.parametrize("bad_time", ["8:30", "24:00", "08:60", "0830", ""])
def test_preset_rejects_malformed_time(bad_time: str) -> None:
    with pytest.raises(ScheduleError, match="HH:MM"):
        Schedule.preset("day", bad_time, None, "UTC")


def test_preset_week_requires_a_weekday() -> None:
    with pytest.raises(ScheduleError, match="every must be one of"):
        Schedule.preset("week", "09:00", None, "UTC")


def test_preset_rejects_unknown_frequency() -> None:
    with pytest.raises(ScheduleError, match="every must be one of"):
        Schedule.preset("hourly", "09:00", None, "UTC")


def test_once_converts_local_time_to_utc() -> None:
    schedule = Schedule.once("2026-07-01 09:00", "America/New_York")

    assert datetime.fromisoformat(schedule.run_at) == datetime(2026, 7, 1, 13, 0, tzinfo=UTC)


def test_once_keeps_an_iso_instant_as_given() -> None:
    schedule = Schedule.once("2026-07-01T09:00:00+00:00", "UTC")

    assert schedule.run_at == "2026-07-01T09:00:00+00:00"


def test_once_rejects_an_impossible_local_date() -> None:
    with pytest.raises(ScheduleError, match="not a date and time"):
        Schedule.once("2026-13-45 99:99", "UTC")


def test_once_rejects_unknown_zone() -> None:
    with pytest.raises(ScheduleError, match="unknown time zone"):
        Schedule.once("2026-07-01 09:00", "Mars/Olympus")


def test_after_for_cron_yields_future_fires_in_order() -> None:
    schedule = Schedule.preset("day", "08:00", None, "UTC")
    fires = []
    for fire in schedule.after(_NOW):
        fires.append(fire)
        if len(fires) == 3:
            break

    assert fires == [
        datetime(2026, 3, 3, 8, 0, tzinfo=UTC),
        datetime(2026, 3, 4, 8, 0, tzinfo=UTC),
        datetime(2026, 3, 5, 8, 0, tzinfo=UTC),
    ]


def test_after_weekdays_skips_the_weekend() -> None:
    friday_noon = datetime(2026, 3, 6, 12, 0, tzinfo=UTC)
    schedule = Schedule.preset("weekdays", "08:00", None, "UTC")

    assert next(schedule.after(friday_noon)) == datetime(2026, 3, 9, 8, 0, tzinfo=UTC)


def test_after_honors_the_time_zone_offset() -> None:
    schedule = Schedule.preset("day", "08:00", None, "America/New_York")  # UTC-5 in early March

    assert next(schedule.after(_NOW)) == datetime(2026, 3, 2, 13, 0, tzinfo=UTC)


def test_after_for_once_yields_only_a_future_instant() -> None:
    future = Schedule.once("2026-03-02T13:00:00+00:00", "UTC")
    past = Schedule.once("2026-03-02T11:00:00+00:00", "UTC")

    assert list(future.after(_NOW)) == [datetime(2026, 3, 2, 13, 0, tzinfo=UTC)]
    assert list(past.after(_NOW)) == []


def test_validate_accepts_a_daily_preset() -> None:
    Schedule.preset("day", "08:00", None, "UTC").validate(_NOW)


def test_validate_rejects_garbage_cron() -> None:
    with pytest.raises(ScheduleError, match="not a cron expression"):
        Schedule("cron", cron="not cron").validate(_NOW)


def test_validate_rejects_unknown_zone() -> None:
    with pytest.raises(ScheduleError, match="unknown time zone"):
        Schedule("cron", cron="0 8 * * *", tz="Nope/Zone").validate(_NOW)


def test_validate_rejects_fires_closer_than_the_minimum_interval() -> None:
    with pytest.raises(ScheduleError, match="closer than 15 minutes"):
        Schedule("cron", cron="*/5 * * * *").validate(_NOW)


def test_validate_accepts_fires_exactly_fifteen_minutes_apart() -> None:
    Schedule("cron", cron="*/15 * * * *").validate(_NOW)


def test_validate_rejects_an_expression_that_never_fires() -> None:
    with pytest.raises(ScheduleError):
        Schedule("cron", cron="0 0 31 2 *").validate(_NOW)


def test_validate_once_rejects_past_times() -> None:
    past = Schedule.once((_NOW - timedelta(hours=1)).isoformat(), "UTC")

    with pytest.raises(ScheduleError, match="already passed"):
        past.validate(_NOW)


def test_validate_once_accepts_a_future_time() -> None:
    Schedule.once((_NOW + timedelta(hours=1)).isoformat(), "UTC").validate(_NOW)


def test_validate_once_rejects_naive_timestamp() -> None:
    with pytest.raises(ScheduleError, match="UTC offset"):
        Schedule("once", run_at="2026-07-01T09:00:00").validate(_NOW)


def test_validate_once_rejects_unparseable_timestamp() -> None:
    with pytest.raises(ScheduleError, match="not a time"):
        Schedule("once", run_at="tomorrow-ish").validate(_NOW)


def test_describe_presets_in_plain_words() -> None:
    assert Schedule.preset("day", "08:30", None, "UTC").describe() == "every day at 08:30 (UTC)"
    assert Schedule.preset("weekdays", "08:30", None, "UTC").describe() == (
        "weekdays at 08:30 (UTC)"
    )
    assert Schedule.preset("week", "08:30", "wed", "UTC").describe() == ("every wed at 08:30 (UTC)")
    assert Schedule.preset("week", "08:30", "sun", "UTC").describe() == ("every sun at 08:30 (UTC)")


def test_describe_other_expressions_as_written() -> None:
    assert Schedule("cron", cron="*/20 * * * *", tz="UTC").describe() == "*/20 * * * * (UTC)"


def test_describe_once_in_local_time() -> None:
    schedule = Schedule.once("2026-07-01 09:00", "America/New_York")

    assert schedule.describe() == "once at 2026-07-01 09:00 (America/New_York)"
