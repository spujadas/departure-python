import datetime

import pytz

from . import api, commons

_PARIS_TZ = pytz.timezone("Europe/Paris")


def _format_time(dt_str: str) -> str:
    """Convert a UTC ISO 8601 departure time to Paris local HH:MM."""
    if not dt_str:
        return "??"
    # Python 3.8 fromisoformat does not handle 'Z'; normalise to +00:00
    dt_str = dt_str.replace(".000Z", "+00:00").replace("Z", "+00:00")
    try:
        dt = datetime.datetime.fromisoformat(dt_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(_PARIS_TZ).strftime("%H:%M")
    except (ValueError, OverflowError):
        return "??"


def _navitia_id_to_monitoring_ref(navitia_id: str) -> str:
    """Convert 'stop_area:IDFM:63880' → 'STIF:StopPoint:Q:63880:'."""
    for prefix in ("stop_area:", "stop_point:"):
        if navitia_id.startswith(prefix):
            navitia_id = navitia_id[len(prefix):]
            break
    if ":" in navitia_id:
        navitia_id = navitia_id[navitia_id.index(":") + 1:]
    return f"STIF:StopPoint:Q:{navitia_id}:"


def check_params(station_id: str = None):
    commons.check_env_vars()


def next_trains(station_id: str):
    """Return list of next trains at a stop, plus station name."""
    commons.check_env_vars()

    if not station_id.endswith(":"):
        station_id = station_id + ":"

    data = api.stop_monitoring(station_id)
    if data is None:
        return [], ""

    try:
        visits = (
            data["Siri"]["ServiceDelivery"]["StopMonitoringDelivery"][0]
            .get("MonitoredStopVisit", [])
        )
    except (KeyError, IndexError, TypeError):
        return [], ""

    trains = []
    station_name = ""

    for visit in visits:
        journey = visit.get("MonitoredVehicleJourney", {})
        call = journey.get("MonitoredCall", {})

        if not station_name:
            names = call.get("StopPointName", [])
            if names:
                station_name = names[0].get("value", "")

        aimed = call.get("AimedDepartureTime", "")
        expected = call.get("ExpectedDepartureTime", "")
        time_str = _format_time(expected or aimed)

        dest = journey.get("DestinationName", [])
        terminus = dest[0].get("value", "?") if dest else "?"

        trains.append({
            "time": time_str,
            "mission": "",  # not exposed by PRIM for Transilien trains
            "terminus": terminus,
        })

    return trains, station_name


def search_stops(query: str) -> list:
    """Search for stops by name; returns list of dicts with monitoring_ref and name."""
    commons.check_env_vars()

    data = api.places(query)
    if data is None:
        return []

    results = []
    for place in data.get("places", []):
        if place.get("embedded_type") != "stop_area":
            continue
        area = place["stop_area"]
        nav_id = area.get("id", "")
        monitoring_ref = _navitia_id_to_monitoring_ref(nav_id)
        lines = [ln.get("code", ln.get("name", "")) for ln in area.get("lines", [])]
        results.append({
            "name": area.get("name", ""),
            "monitoring_ref": monitoring_ref,
            "lines": ", ".join(sorted(set(lines))),
        })
    return results


def stations_by_string(query: str) -> list:
    """Compatibility alias for search_stops."""
    return search_stops(query)
