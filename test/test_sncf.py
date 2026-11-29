import datetime
import io
import zipfile

import pytest
from google.transit import gtfs_realtime_pb2

from departure.board import view_model as board_view_model
from departure.provider.sncf import api, commons, data, realtime, sncf, ui, view_model

A, B, C, D = "87000001", "87000002", "87000003", "87000004"
DATE = "20261129"
START = data.service_day_start(datetime.date(2026, 11, 29))
NOW = START + 10 * 3600

# trip_id: (service, number, [(station, time), ...])
TRIPS = {
    "OCESN101F1187_F:TER": ("S", "101", [(A, "10:10:00"), (B, "10:30:00"), (C, "11:00:00")]),
    "T2": ("S", "102", [(A, "10:20:00"), (B, "10:40:00"), (C, "11:10:00")]),
    "T3": ("S", "103", [(A, "09:30:00"), (C, "10:30:00")]),
    "T4": ("S", "104", [(C, "09:00:00"), (A, "10:15:00")]),  # terminates at A
    "T5": ("X", "105", [(A, "10:25:00"), (C, "11:00:00")]),  # doesn't run today
    "T6": ("S", "106", [(A, "24:30:00"), (C, "25:00:00")]),  # after midnight
}


def at(hhmm):
    return START + data.seconds(f"{hhmm}:00")


def gtfs_zip():
    stops = ["stop_id,stop_name,location_type"]
    for station in (A, B, C, D):
        stops.append(f"StopArea:OCE{station},Gare {station[-1]},1")
        stops.append(f"StopPoint:OCETrain TER-{station},Gare {station[-1]},0")
    trips = ["service_id,trip_id,trip_headsign"]
    times = ["trip_id,departure_time,stop_id,stop_sequence,pickup_type"]
    for trip_id, (service, number, calls) in TRIPS.items():
        trips.append(f"{service},{trip_id},{number}")
        for i, (station, time) in enumerate(calls):
            pickup = 1 if i == len(calls) - 1 else 0
            times.append(
                f"{trip_id},{time},StopPoint:OCETrain TER-{station},{i},{pickup}"
            )
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as feed:
        feed.writestr("stops.txt", "\n".join(stops))
        feed.writestr("trips.txt", "\n".join(trips))
        feed.writestr("stop_times.txt", "\n".join(times))
        feed.writestr(
            "calendar_dates.txt",
            f"service_id,date,exception_type\nS,{DATE},1\nX,20261215,1\n",
        )
    return content.getvalue()


class Feed:
    def __init__(self):
        self.message = gtfs_realtime_pb2.FeedMessage()
        self.message.header.gtfs_realtime_version = "1.0"

    def add(self, trip_id, calls, relationship="SCHEDULED"):
        """calls: (station, base time, delay in minutes or None if skipped)"""
        entity = self.message.entity.add(id=trip_id)
        trip = entity.trip_update.trip
        trip.trip_id, trip.start_date = trip_id, DATE
        trip.schedule_relationship = realtime.TRIP.ScheduleRelationship.Value(
            relationship
        )
        for i, (station, base, delay) in enumerate(calls):
            stop = entity.trip_update.stop_time_update.add(
                stop_id=f"StopPoint:OCETrain TER-{station}"
            )
            event = stop.departure if i < len(calls) - 1 else stop.arrival
            event.delay = (delay or 0) * 60
            event.time = at(base) + event.delay
            if delay is None:
                stop.schedule_relationship = realtime.CALL.SKIPPED


def fail(etag=None):
    raise commons.SncfException("down")


@pytest.fixture(name="feed")
def fixture_feed(monkeypatch, tmp_path):
    feed = Feed()
    monkeypatch.setenv("DEPARTURE_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(data, "_current", {"path": None, "next_check": 0.0})
    monkeypatch.setattr(
        realtime, "_cache", {"trips": {}, "fetched": 0.0, "attempted": 0.0}
    )
    monkeypatch.setattr(
        api, "gtfs", lambda etag=None: None if etag == "e1" else (gtfs_zip(), "e1")
    )
    monkeypatch.setattr(api, "trip_updates", lambda: feed.message.SerializeToString())
    monkeypatch.setattr("time.time", lambda: NOW)
    return feed


def summary(trains):
    return [(t["headsign"], t["time"], t.get("base_time")) for t in trains]


def test_timetable_only(feed):
    trains = sncf.next_trains(A)
    assert summary(trains) == [
        ("101", "10:10", "10:10"),
        ("102", "10:20", "10:20"),
        ("106", "00:30", "00:30"),
    ]
    assert trains[0]["direction"] == "Gare 3"
    assert trains[0]["commercial_mode"] == "Train TER"
    assert [s["name"] for s in trains[0]["timetable"]] == ["Gare 1", "Gare 2", "Gare 3"]
    assert "timetable" not in trains[1]


def test_delays_reorder_and_keep_late_trains(feed):
    feed.add("OCESN101F1187_F:TER", [(A, "10:10", 15), (B, "10:30", 15), (C, "11:00", 10)])
    feed.add("T3", [(A, "09:30", 35), (C, "10:30", 35)])
    assert summary(sncf.next_trains(A))[:3] == [
        ("103", "10:05", "09:30"),
        ("102", "10:20", "10:20"),
        ("101", "10:25", "10:10"),
    ]


def test_cancelled_train(feed):
    calls = [(A, "10:10", None), (B, "10:30", None), (C, "11:00", None)]
    feed.add("OCESN101F1187_F:TER", calls, "CANCELED")
    train = sncf.next_trains(A)[0]
    assert train["cancelled"]
    assert (train["headsign"], train["time"]) == ("101", "10:10")
    assert train["direction"] == "Gare 3"


def test_skipped_terminus_changes_direction(feed):
    feed.add("OCESN101F1187_F:TER", [(A, "10:10", 0), (B, "10:30", 0), (C, "11:00", None)])
    train = sncf.next_trains(A)[0]
    assert not train["cancelled"]
    assert train["direction"] == "Gare 2"
    assert train["timetable"][2]["amended_departure_time"] == "--:--"


def test_train_cut_short_at_station_is_cancelled(feed):
    feed.add("OCESN101F1187_F:TER", [(A, "10:10", 0), (B, "10:30", 0), (C, "11:00", None)])
    assert sncf.next_trains(B)[0]["cancelled"]


def test_added_train_and_added_call(feed):
    feed.add("OCESN999F", [(A, "10:05", 0), (D, "10:50", 0)], "ADDED")
    feed.add("OCESN101F1187_F:TER", [(A, "10:10", 0), (D, "10:20", 0), (C, "11:00", 0)])
    assert summary(sncf.next_trains(A))[0] == ("999", "10:05", None)
    # timetabled train diverted via D: keeps its number
    assert summary(sncf.next_trains(D)) == [("101", "10:20", None)]


def test_same_train_under_other_id_is_not_duplicated(feed):
    feed.add("OCESN101F_NEW", [(A, "10:10", 0), (C, "11:00", 0)])
    assert [t["headsign"] for t in sncf.next_trains(A)] == ["101", "102", "106"]


def test_limits(feed):
    assert len(sncf.next_trains(A, max_trains=1)) == 1
    assert len(sncf.next_trains(A, within_minutes=15)) == 1


def test_realtime_failure_falls_back_to_timetable(feed, monkeypatch):
    monkeypatch.setattr(api, "trip_updates", fail)
    assert len(sncf.next_trains(A)) == 3
    monkeypatch.setattr(api, "trip_updates", lambda: b"<html>not protobuf")
    monkeypatch.setattr("time.time", lambda: NOW + 120)
    assert len(sncf.next_trains(A)) == 3


def test_timetable_refresh(feed, monkeypatch, tmp_path):
    path = data.db_path()

    # unchanged, then unavailable, then invalid: keep existing
    monkeypatch.setattr("time.time", lambda: NOW + 4000)
    assert data.db_path() == path
    monkeypatch.setattr(api, "gtfs", fail)
    monkeypatch.setattr("time.time", lambda: NOW + 8000)
    assert data.db_path() == path
    monkeypatch.setattr(api, "gtfs", lambda etag=None: (b"junk", "e2"))
    monkeypatch.setattr("time.time", lambda: NOW + 12000)
    assert data.db_path() == path
    # new version replaces existing one
    monkeypatch.setattr(api, "gtfs", lambda etag=None: (gtfs_zip(), "e3"))
    monkeypatch.setattr("time.time", lambda: NOW + 16000)
    assert data.db_path() != path
    assert list(tmp_path.iterdir()) == [data.db_path()]


def test_no_timetable(feed, monkeypatch):
    monkeypatch.setattr(api, "gtfs", fail)
    with pytest.raises(commons.SncfException):
        sncf.next_trains(A)


def test_stations(feed):
    assert sncf.stations_by_string("gare 2") == {B: {"nom": "Gare 2"}}
    assert sncf.stations_by_string("GÀRE-2") == {B: {"nom": "Gare 2"}}
    with pytest.raises(commons.SncfException):
        sncf.check_params("00000000")


@pytest.mark.parametrize("date", [(2026, 3, 29), (2026, 10, 25)])
def test_service_day_on_clock_changes(date):
    start = data.service_day_start(datetime.date(*date))
    assert sncf._hhmm(start + 12 * 3600) == "12:00"


def test_rendering(feed, capsys):
    calls = [(A, "10:10", None), (B, "10:30", None), (C, "11:00", None)]
    feed.add("OCESN101F1187_F:TER", calls, "CANCELED")
    feed.add("T2", [(A, "10:20", 5), (B, "10:40", 5), (C, "11:10", None)])
    for trains in ([], sncf.next_trains(A, True), sncf.next_trains(A, True)[1:]):
        for contents in (
            view_model.ViewModelContentsSncf_192_32_3(),
            view_model.ViewModelContentsSncf_256_51_4(),
        ):
            updates = contents.next_content(
                {"request": {"stop_area_name": "Gare 1"}, "trains": trains}
            )
            assert all(isinstance(u, board_view_model.SectionUpdate) for u in updates)
        ui.list_trains(trains)
    assert "supprimé (10:10)" in capsys.readouterr().out
