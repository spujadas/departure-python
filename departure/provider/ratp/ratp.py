import datetime

import pytz

from . import api, commons

_PARIS_TZ = pytz.timezone("Europe/Paris")


def _format_time(dt_str: str) -> str:
    """Convert a UTC ISO 8601 departure time to Paris local HH:MM."""
    if not dt_str:
        return "??"
    dt_str = dt_str.replace(".000Z", "+00:00").replace("Z", "+00:00")
    try:
        dt = datetime.datetime.fromisoformat(dt_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(_PARIS_TZ).strftime("%H:%M")
    except (ValueError, OverflowError):
        return "??"


def next_departures(monitoring_ref: str, line_ref: str = None) -> dict:
    commons.check_env_vars()

    # SIRI MonitoringRef must end with ":"
    if not monitoring_ref.endswith(":"):
        monitoring_ref = monitoring_ref + ":"

    data = api.stop_monitoring(monitoring_ref, line_ref)
    if data is None:
        return None

    try:
        visits = (
            data["Siri"]["ServiceDelivery"]["StopMonitoringDelivery"][0]
            .get("MonitoredStopVisit", [])
        )
    except (KeyError, IndexError, TypeError):
        return None

    missions = []
    station_name = ""
    line_code = ""

    for visit in visits:
        journey = visit.get("MonitoredVehicleJourney", {})
        call = journey.get("MonitoredCall", {})

        # station name (first encounter wins)
        if not station_name:
            names = call.get("StopPointName", [])
            if names:
                station_name = names[0].get("value", "")

        # line code
        if not line_code:
            names = journey.get("PublishedLineName", [])
            if names:
                line_code = names[0].get("value", "")

        # departure time
        dt_str = call.get("ExpectedDepartureTime") or call.get("AimedDepartureTime", "")
        message = _format_time(dt_str) if dt_str else "??"

        # destination
        dest = journey.get("DestinationName", [])
        destination = dest[0].get("value", "?") if dest else "?"

        # RER trains carry a mission code; metro/bus set code=None
        note = journey.get("JourneyNote", [])
        mission_code = note[0].get("value") if note else None

        missions.append({
            "code": mission_code,
            "destinationName": destination,
            "message": message,
        })

    return {
        "station_name": station_name,
        "line_code": line_code,
        "missions": missions,
        "perturbations": "",
    }


def search_stops(query: str) -> list:
    """Search for stop areas by name; returns list of dicts with id and name."""
    commons.check_env_vars()

    data = api.places(query)
    if data is None:
        return []

    results = []
    for place in data.get("places", []):
        if place.get("embedded_type") != "stop_area":
            continue
        area = place["stop_area"]
        # Navitia stop_area id looks like "stop_area:IDFM:Q:12345"
        # The SIRI MonitoringRef is "STIF:StopPoint:Q:12345:"
        nav_id = area.get("id", "")
        monitoring_ref = _navitia_id_to_monitoring_ref(nav_id)
        lines = [ln.get("code", ln.get("name", "")) for ln in area.get("lines", [])]
        results.append({
            "name": area.get("name", ""),
            "monitoring_ref": monitoring_ref,
            "navitia_id": nav_id,
            "lines": ", ".join(sorted(lines)),
        })
    return results


def _navitia_id_to_monitoring_ref(navitia_id: str) -> str:
    """
    Convert a Navitia stop_area ID to a SIRI MonitoringRef.
    e.g. "stop_area:IDFM:Q:12345" → "STIF:StopPoint:Q:12345:"
    """
    # strip leading "stop_area:" or "stop_point:" prefix
    for prefix in ("stop_area:", "stop_point:"):
        if navitia_id.startswith(prefix):
            navitia_id = navitia_id[len(prefix):]
            break
    # strip network prefix (e.g. "IDFM:")
    if ":" in navitia_id:
        navitia_id = navitia_id[navitia_id.index(":") + 1:]
    return f"STIF:StopPoint:Q:{navitia_id}:"
