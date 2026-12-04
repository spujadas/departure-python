"""
Static SNCF timetable: GTFS feed imported into a local SQLite database, which is
refreshed when SNCF publishes a new version.
"""

import csv
import datetime
import io
import logging
import os
import pathlib
import sqlite3
import tempfile
import threading
import time
import zipfile
from contextlib import closing

import pytz

from departure.commons import config

from . import api, commons

logger = logging.getLogger(__name__)

TIMEZONE = pytz.timezone("Europe/Paris")
CHECK_INTERVAL_IN_S = 60 * 60
RETRY_INTERVAL_IN_S = 5 * 60
DB_PATTERN = "sncf-gtfs-v1-*.sqlite"

SCHEMA = """
CREATE TABLE meta (etag TEXT);
CREATE TABLE stations (id TEXT PRIMARY KEY, name TEXT);
CREATE TABLE trips (id INTEGER PRIMARY KEY, trip_id TEXT UNIQUE, service_id TEXT, number TEXT);
CREATE TABLE services (service_id TEXT, date TEXT, PRIMARY KEY (service_id, date)) WITHOUT ROWID;
CREATE TABLE calls (
    trip INTEGER, seq INTEGER, station_id TEXT, mode TEXT,
    time INTEGER, pickup INTEGER, PRIMARY KEY (trip, seq)
) WITHOUT ROWID;
"""

_lock = threading.Lock()
_current = {"path": None, "next_check": 0.0}


def parse_stop_id(stop_id: str):
    """'StopPoint:OCETrain TER-87391003' => ('87391003', 'Train TER')"""
    station_id = stop_id[-8:]
    mode = ""
    if stop_id.startswith("StopPoint:OCE"):
        mode = stop_id[len("StopPoint:OCE") : -9]
    return station_id, mode


def seconds(hhmmss: str) -> int:
    """GTFS time (may exceed 24:00:00) to seconds since start of service day"""
    h, m, s = hhmmss.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def service_day_start(date: datetime.date) -> int:
    """Origin of GTFS times: noon minus 12 hours (matters on clock-change days)."""
    noon = datetime.datetime(date.year, date.month, date.day, 12)
    return int(TIMEZONE.localize(noon).timestamp()) - 12 * 3600


def cache_dir() -> pathlib.Path:
    path = config.get("sncf.cache_dir")
    path = pathlib.Path(path) if path else pathlib.Path.home() / ".cache" / "departure"
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_db(zip_content: bytes, etag: str, path):
    with closing(sqlite3.connect(path)) as db, zipfile.ZipFile(
        io.BytesIO(zip_content)
    ) as feed:

        def rows(name):
            with feed.open(name) as f:
                yield from csv.DictReader(io.TextIOWrapper(f, "utf-8-sig", newline=""))

        db.execute("PRAGMA journal_mode = OFF")
        db.execute("PRAGMA synchronous = OFF")
        db.executescript(SCHEMA)
        db.execute("INSERT INTO meta VALUES (?)", (etag,))
        db.executemany(
            "INSERT OR IGNORE INTO stations VALUES (?, ?)",
            (
                (parse_stop_id(r["stop_id"])[0], r["stop_name"])
                for r in rows("stops.txt")
                if r["location_type"] == "1"
            ),
        )
        db.executemany(
            "INSERT OR IGNORE INTO services VALUES (?, ?)",
            (
                (r["service_id"], r["date"])
                for r in rows("calendar_dates.txt")
                if r["exception_type"] == "1"
            ),
        )

        trips = {}
        for r in rows("trips.txt"):
            trips[r["trip_id"]] = len(trips)
            db.execute(
                "INSERT INTO trips VALUES (?, ?, ?, ?)",
                (
                    trips[r["trip_id"]],
                    r["trip_id"],
                    r["service_id"],
                    r["trip_headsign"],
                ),
            )

        db.executemany(
            "INSERT INTO calls VALUES (?, ?, ?, ?, ?, ?)",
            (
                (
                    trips[r["trip_id"]],
                    int(r["stop_sequence"]),
                    *parse_stop_id(r["stop_id"]),
                    seconds(r["departure_time"]),
                    int(r["pickup_type"] != "1"),
                )
                for r in rows("stop_times.txt")
            ),
        )
        db.execute("CREATE INDEX calls_by_station ON calls (station_id)")
        db.commit()


def _refresh(path):
    """Return path of up-to-date database, given path of existing one (or None)."""
    etag = None
    if path is not None:
        with closing(sqlite3.connect(path)) as db:
            etag = db.execute("SELECT etag FROM meta").fetchone()[0]

    download = api.gtfs(etag)
    if download is None:
        return path

    logger.info("importing new SNCF timetable")
    directory = cache_dir()
    handle, temp_path = tempfile.mkstemp(suffix=".tmp", dir=directory)
    os.close(handle)
    try:
        try:
            build_db(*download, temp_path)
        except (KeyError, ValueError, zipfile.BadZipFile, sqlite3.Error) as e:
            raise commons.SncfException(f"invalid SNCF timetable: {e!r}") from e
        # new name each time, as files in use can't be replaced on Windows
        new_path = directory / DB_PATTERN.replace("*", str(time.time_ns()))
        os.replace(temp_path, new_path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    for old_path in directory.glob(DB_PATTERN):
        if old_path != new_path:
            try:
                old_path.unlink()
            except OSError:  # in use by another process: removed next time
                pass

    return new_path


def db_path():
    with _lock:
        path = _current["path"]
        if path is None or not path.exists():
            path = max(cache_dir().glob(DB_PATTERN), default=None)
            _current["next_check"] = 0.0

        if time.time() >= _current["next_check"]:
            interval = CHECK_INTERVAL_IN_S
            try:
                path = _refresh(path)
            except commons.SncfException as e:
                if path is None:
                    raise
                logger.warning("using existing SNCF timetable: %s", e)
                interval = RETRY_INTERVAL_IN_S
            _current["next_check"] = time.time() + interval

        _current["path"] = path
        return path


def query(sql: str, parameters=()):
    with closing(sqlite3.connect(db_path())) as db:
        return db.execute(sql, parameters).fetchall()


def stations():
    return {
        station_id: {"nom": name}
        for station_id, name in query("SELECT id, name FROM stations")
    }


def station_calls(station_id: str, dates):
    """Calls (trip_id, date, number, time, pickup) at station on service dates."""
    marks = ", ".join("?" * len(dates))
    return query(
        "SELECT t.trip_id, s.date, t.number, c.time, c.pickup FROM calls c "
        "JOIN trips t ON t.id = c.trip JOIN services s ON s.service_id = t.service_id "
        f"WHERE c.station_id = ? AND s.date IN ({marks})",
        (station_id, *dates),
    )


def trip_calls(trip_id: str):
    """Calls (station_id, mode, time) of trip, in order."""
    return query(
        "SELECT c.station_id, c.mode, c.time FROM calls c "
        "JOIN trips t ON t.id = c.trip WHERE t.trip_id = ? ORDER BY c.seq",
        (trip_id,),
    )
