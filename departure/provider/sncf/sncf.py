import datetime
import re
import time
import unicodedata

from . import data, commons, realtime

DEFAULT_MAX_TRAINS = 20
LOOK_AHEAD_IN_S = 24 * 60 * 60
# how late a train can be and still be listed
MAX_DELAY_IN_S = 6 * 60 * 60


def check_params(stop_area_id: str = None):
    if stop_area_id is not None and stop_area_id not in data.stations():
        raise commons.SncfException(f"invalid stop area id {stop_area_id}")


def _searchable(string: str) -> str:
    """Fold case, accents, and hyphens, which are used inconsistently in names."""
    string = unicodedata.normalize("NFD", string.lower())
    string = "".join(c for c in string if not unicodedata.combining(c))
    return " ".join(re.sub(r"[-'’]", " ", string).split())


def stations_by_string(string):
    string = _searchable(str(string))
    return {
        station_id: station
        for station_id, station in data.stations().items()
        if string in _searchable(station["nom"])
    }


def _hhmm(timestamp: int) -> str:
    return datetime.datetime.fromtimestamp(timestamp, data.TIMEZONE).strftime("%H:%M")


def _train_number(trip_id: str) -> str:
    # e.g. 'OCESN5472F' => '5472'
    match = re.match(r"OCES[A-Z]*(\d+)", trip_id)
    return match.group(1) if match else ""


def _calls(trip_id: str, date: str, update):
    """Calls of trip, from real-time data if available, otherwise from timetable."""
    if update is not None:
        return update["calls"]

    day_start = data.service_day_start(datetime.datetime.strptime(date, "%Y%m%d"))
    calls = data.trip_calls(trip_id)
    return [
        {
            "station_id": station_id,
            "mode": mode,
            "time": day_start + call_time,
            "base_time": day_start + call_time,
            "departs": i < len(calls) - 1,
            "skipped": False,
        }
        for i, (station_id, mode, call_time) in enumerate(calls)
    ]


def _timetable(calls, names, has_base):
    timetable = []
    for i, call in enumerate(calls):
        item = {
            # a train can call at a station more than once
            "id": f"{call['station_id']}#{i}",
            "name": names.get(call["station_id"], {"nom": "?"})["nom"],
            "amended_departure_time": "--:--"
            if call["skipped"]
            else _hhmm(call["time"]),
        }
        if has_base:
            item["base_departure_time"] = _hhmm(call["base_time"])
        timetable.append(item)
    return timetable


def _candidates(station_id: str, now: float, updates):
    """
    Yield (trip_id, date, number, scheduled departure time, update) of trips that may
    depart from station; scheduled departure time is None if call is not in timetable.
    """
    today = datetime.datetime.fromtimestamp(now, data.TIMEZONE).date()
    day_starts = {}
    for offset in (-1, 0, 1):
        day = today + datetime.timedelta(days=offset)
        day_starts[day.strftime("%Y%m%d")] = data.service_day_start(day)

    timetabled = set()
    numbers = set()

    for trip_id, date, number, call_time, pickup in data.station_calls(
        station_id, list(day_starts)
    ):
        timetabled.add((trip_id, date))
        numbers.add((number, date))
        if pickup:
            base = day_starts[date] + call_time
            if now - MAX_DELAY_IN_S <= base <= now + LOOK_AHEAD_IN_S:
                yield trip_id, date, number, base, updates.get((trip_id, date))

    # added trains, and added calls of timetabled trains
    for (trip_id, date), update in updates.items():
        if (trip_id, date) in timetabled:
            continue
        number = _train_number(trip_id)
        # same train under a different id, if feeds are out of step
        if not update["added"] and (number, date) in numbers:
            continue
        if any(call["station_id"] == station_id for call in update["calls"]):
            yield trip_id, date, number, None, update


def _find_call(calls, station_id: str, base):
    """Index of departing call at station (nearest to scheduled time), or None."""
    indices = [
        i
        for i, call in enumerate(calls)
        if call["station_id"] == station_id and call["departs"]
    ]
    if base is None:
        return indices[0] if indices else None
    return min(indices, key=lambda i: abs(calls[i]["base_time"] - base), default=None)


def next_trains(
    stop_area_id: str,
    timetable_for_all_trains: bool = False,
    max_trains: int = DEFAULT_MAX_TRAINS,
    within_minutes: int = None,
):
    check_params(stop_area_id)

    now = time.time()
    latest = now + LOOK_AHEAD_IN_S
    if within_minutes is not None:
        latest = min(latest, now + within_minutes * 60)

    departures = []
    for trip_id, date, number, base, update in _candidates(
        stop_area_id, now, realtime.trip_updates()
    ):
        departure_time = base
        cancelled = False

        if update is not None:
            calls = update["calls"]
            index = _find_call(calls, stop_area_id, base)
            if index is None:
                continue
            # no departure if train doesn't call here or anywhere further
            cancelled = calls[index]["skipped"] or all(
                call["skipped"] for call in calls[index + 1 :]
            )
            departure_time = calls[index]["base_time" if cancelled else "time"]

        # minute precision: keep trains leaving during the current minute
        if now - 60 < departure_time <= latest:
            departures.append(
                (departure_time, number, trip_id, date, base, update, cancelled)
            )

    departures.sort(key=lambda departure: departure[:4])
    departures = departures[:max_trains]

    names = data.stations()
    trains = []

    for departure in departures:
        departure_time, number, trip_id, date, base, update, cancelled = departure
        calls = _calls(trip_id, date, update)
        index = _find_call(calls, stop_area_id, base)
        if index is None:  # timetable was replaced in the meantime
            continue

        following = calls[index + 1 :]
        served = [call for call in following if not call["skipped"]]
        destination = (served or following)[-1]["station_id"]

        train = {
            "stop_point_id": f"{stop_area_id}#{index}",
            "direction": names.get(destination, {"nom": "?"})["nom"],
            "headsign": number,
            "time": _hhmm(departure_time),
            "commercial_mode": calls[index]["mode"] or "Train",
            "cancelled": cancelled,
        }
        if base is not None:
            train["base_time"] = _hhmm(base)
        if not trains or timetable_for_all_trains:
            train["timetable"] = _timetable(calls, names, base is not None)

        trains.append(train)

    return trains
