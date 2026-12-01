import datetime
import threading

import pytest

import departure.board.data_updater as data_updater


# 29 November 2026, 19:47 in London, 20:47 in Paris and Amsterdam
NOW = datetime.datetime(2026, 11, 29, 19, 47, tzinfo=datetime.timezone.utc)


class FakeDatetime(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        # computer in a time zone that isn't any of the operators'
        return NOW.astimezone(tz or datetime.timezone(datetime.timedelta(hours=5)))


@pytest.fixture
def filter_times(monkeypatch):
    monkeypatch.setattr(data_updater, "datetime", FakeDatetime)

    def run(times, timezone, within_minutes=None, max_departures=None):
        updater = data_updater.DataUpdater(
            None,
            15,
            threading.Event(),
            max_departures=max_departures,
            within_minutes=within_minutes,
        )
        items = [{"t": t} for t in times]
        # pylint: disable=protected-access
        return [i["t"] for i in updater._filter_hhmm(items, "t", timezone)]

    return run


@pytest.mark.parametrize(
    "timezone, times, expected",
    [
        ("Europe/London", ["19:57", "20:17", "20:18"], ["19:57", "20:17"]),
        ("Europe/Paris", ["20:57", "21:17", "21:18"], ["20:57", "21:17"]),
        ("Europe/Amsterdam", ["20:57", "21:17", "21:18"], ["20:57", "21:17"]),
    ],
)
def test_within_minutes_uses_operator_time_zone(
    filter_times, timezone, times, expected
):
    assert filter_times(times, timezone, within_minutes=30) == expected


def test_within_minutes_past_midnight(filter_times):
    times = ["23:59", "00:10", "00:50"]
    assert filter_times(times, "Europe/London", within_minutes=270) == times[:2]


def test_within_minutes_keeps_unknown_times(filter_times):
    assert filter_times(["??"], "Europe/London", within_minutes=30) == ["??"]


def test_max_departures(filter_times):
    times = ["19:50", "19:51", "19:52"]
    assert filter_times(times, "Europe/London", max_departures=2) == times[:2]


@pytest.mark.parametrize(
    "scheduled, expected, kept",
    [
        ("19:40", "19:55", True),  # late, scheduled time has passed
        ("19:40", "19:55*", True),  # National Rail: uncertain estimate
        ("20:10", "20:30", False),  # late, and now outside limit
        ("19:57", "On time", True),
        ("20:30", "On time", False),
        ("19:57", "Cancelled", True),
        ("19:57", None, True),
        ("19:40", "Delayed", True),  # late, not known by how much
        ("19:57", "Delayed", True),
        ("20:30", "Delayed", False),
    ],
)
def test_within_minutes_uses_expected_time(monkeypatch, scheduled, expected, kept):
    monkeypatch.setattr(data_updater, "datetime", FakeDatetime)
    updater = data_updater.DataUpdater(None, 15, threading.Event(), within_minutes=30)
    items = [{"std": scheduled, "etd": expected}]
    # pylint: disable=protected-access
    result = updater._filter_hhmm(items, "std", "Europe/London", expected_key="etd")
    assert result == (items if kept else [])


def test_expected_time_past_midnight(monkeypatch):
    monkeypatch.setattr(data_updater, "datetime", FakeDatetime)
    updater = data_updater.DataUpdater(None, 15, threading.Event(), within_minutes=270)
    items = [{"std": "23:59", "etd": "00:10"}]
    # pylint: disable=protected-access
    assert updater._filter_hhmm(items, "std", "Europe/London", "etd") == items
