import datetime
import logging
import unicodedata

import pytz

from . import api, commons

logger = logging.getLogger(__name__)

_PARIS_TZ = pytz.timezone("Europe/Paris")

# services expected to have left longer ago than this are ignored
MAX_OVERDUE = datetime.timedelta(minutes=5)

# Cache: SIRI LineRef.value -> {"code": "A", "modality": "commercial_mode:RapidTransit"}
_line_info_cache: dict = {}

# Map CLI --mode values to Navitia commercial_mode IDs
_MODE_TO_COMMERCIAL_MODES = {
    "bus":   {"commercial_mode:Bus"},
    "metro": {"commercial_mode:Metro"},
    "rer":   {"commercial_mode:RapidTransit"},
    "rail":  {"commercial_mode:RapidTransit", "commercial_mode:LocalTrain"},
    "tram":  {"commercial_mode:Tramway"},
}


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


def _siri_line_ref_to_navitia_id(line_ref: str) -> str:
    """'STIF:Line::C01275:' → 'line:IDFM:C01275'"""
    stripped = line_ref.rstrip(":")
    if "::" in stripped:
        code = stripped.split("::", 1)[1]
        return f"line:IDFM:{code}"
    return ""


def _fetch_line_info(line_ref: str) -> dict:
    """Return cached Navitia line info for a SIRI LineRef, fetching on first use."""
    if line_ref in _line_info_cache:
        return _line_info_cache[line_ref]
    info: dict = {}
    navitia_id = _siri_line_ref_to_navitia_id(line_ref)
    if navitia_id:
        try:
            data = api.line_by_id(navitia_id)
        except commons.IdfmException as e:
            # departures can be shown without this; not cached, to try again next time
            logger.warning("%s - line %s", str(e), navitia_id)
            return info
        if data and data.get("lines"):
            l = data["lines"][0]
            info["code"] = l.get("code", "")
            info["modality"] = l.get("commercial_mode", {}).get("id", "")
    _line_info_cache[line_ref] = info
    return info


def _navitia_id_to_monitoring_ref(navitia_id: str) -> str:
    """'stop_area:IDFM:474151' → 'STIF:StopArea:SP:474151:'"""
    is_area = navitia_id.startswith("stop_area:")
    for prefix in ("stop_area:", "stop_point:"):
        if navitia_id.startswith(prefix):
            navitia_id = navitia_id[len(prefix):]
            break
    if ":" in navitia_id:
        navitia_id = navitia_id[navitia_id.index(":") + 1:]
    # with StopPoint, areas may have no departures
    kind = "StopArea:SP" if is_area else "StopPoint:Q"
    return f"STIF:{kind}:{navitia_id}:"


def _parse_time(dt_str: str):
    """Returns None if missing or invalid."""
    try:
        dt = datetime.datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=datetime.timezone.utc)


def _can_be_boarded(call: dict) -> bool:
    """False if service ends at stop, doesn't take passengers, or has left."""
    if call.get("DepartureBoardingActivity") == "noBoarding":
        return False
    if not call.get("ExpectedDepartureTime") and not call.get("AimedDepartureTime"):
        return False
    # expected times of late services are updated, so this is out of date
    expected = _parse_time(call.get("ExpectedDepartureTime"))
    if expected is None or call.get("VehicleAtStop"):
        return True
    age = datetime.datetime.now(datetime.timezone.utc) - expected
    return age <= MAX_OVERDUE


def _is_stif_ref(s: str) -> bool:
    return s.upper().startswith("STIF:")


def _normalize(s: str) -> str:
    """Lowercase and strip accents for fuzzy substring matching."""
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()


def next_departures(
    monitoring_ref: str,
    line_ref: str = None,
    line_refs: list = None,
    modes: list = None,
    direction: str = None,
) -> dict:
    commons.check_settings()

    if not monitoring_ref.endswith(":"):
        monitoring_ref = monitoring_ref + ":"

    # Normalise legacy single line_ref into line_refs list
    if line_ref and not line_refs:
        line_refs = [line_ref]

    # Split into full STIF refs and human-friendly codes (e.g. "L", "A", "304")
    stif_line_refs = [lr for lr in (line_refs or []) if _is_stif_ref(lr)]
    code_filters = {lr.upper() for lr in (line_refs or []) if not _is_stif_ref(lr)}

    # Push a single STIF ref to the API; fetch everything else and filter client-side
    api_line_ref = None
    if stif_line_refs and len(stif_line_refs) == 1 and not code_filters and not modes:
        api_line_ref = stif_line_refs[0]

    # Build set of Navitia commercial_mode IDs that match the requested modes
    allowed_commercial_modes = None
    if modes:
        allowed_commercial_modes = set()
        for m in modes:
            allowed_commercial_modes |= _MODE_TO_COMMERCIAL_MODES.get(m.lower(), set())

    data = api.stop_monitoring(monitoring_ref, api_line_ref)

    try:
        delivery = data["Siri"]["ServiceDelivery"]["StopMonitoringDelivery"][0]
        visits = delivery.get("MonitoredStopVisit", [])
        error = delivery.get("ErrorCondition")
    except (AttributeError, KeyError, IndexError, TypeError) as e:
        raise commons.IdfmException("IDFM API returned an unexpected response") from e

    # e.g. unknown stop
    if error and not visits:
        info = error.get("ErrorInformation", {}) if isinstance(error, dict) else {}
        description = info.get("ErrorDescription") or info.get("ErrorText")
        raise commons.IdfmException(description or "IDFM API returned an error")

    # lines looked up for this request (so that failures aren't repeated per departure)
    line_infos: dict = {}

    departures = []
    station_name = ""

    for visit in visits:
        journey = visit.get("MonitoredVehicleJourney", {})
        call = journey.get("MonitoredCall", {})
        if not _can_be_boarded(call):
            continue

        # LineRef is {"value": "STIF:Line::C01275:"} in IDFM SIRI Lite
        line_ref_raw = journey.get("LineRef", "")
        if isinstance(line_ref_raw, dict):
            dep_line_ref = line_ref_raw.get("value", "")
        elif isinstance(line_ref_raw, str):
            dep_line_ref = line_ref_raw
        else:
            dep_line_ref = ""

        # STIF-ref client-side filter (when multiple STIF refs were requested)
        if stif_line_refs and dep_line_ref not in stif_line_refs and not code_filters:
            continue

        # Navitia lookup gives human-readable code and commercial_mode for mode filtering
        if dep_line_ref and dep_line_ref not in line_infos:
            line_infos[dep_line_ref] = _fetch_line_info(dep_line_ref)
        line_info = line_infos.get(dep_line_ref, {})
        dep_line_code = line_info.get("code", "")
        dep_modality = line_info.get("modality", "")

        # Human code filter (e.g. "L", "A", "304") — applied after Navitia code lookup
        if code_filters or stif_line_refs:
            if dep_line_code.upper() not in code_filters and dep_line_ref not in stif_line_refs:
                continue

        if allowed_commercial_modes and dep_modality not in allowed_commercial_modes:
            continue

        if not station_name:
            names = call.get("StopPointName", [])
            if names:
                station_name = names[0].get("value", "")

        dt_str = call.get("ExpectedDepartureTime") or call.get("AimedDepartureTime", "")
        time_str = _format_time(dt_str) if dt_str else "??"

        _dt = _parse_time(dt_str)

        dest = journey.get("DestinationName", [])
        destination = dest[0].get("value", "?") if dest else "?"

        # RER / suburban trains carry a mission code; metro/bus do not
        note = journey.get("JourneyNote", [])
        mission_code = note[0].get("value") if note else None

        departures.append({
            "time": time_str,
            "_dt": _dt,
            "mission_code": mission_code,
            "destination": destination,
            "line_code": dep_line_code,
            "line_ref": dep_line_ref,
            "modality": dep_modality,
        })

    # Collect unique destinations per line before direction filter (for CLI hint)
    directions: dict = {}
    for d in departures:
        lc = d["line_code"] or "?"
        if d["destination"] not in directions.get(lc, []):
            directions.setdefault(lc, []).append(d["destination"])

    # Direction filter: case-insensitive accent-normalised substring of destination
    if direction:
        needle = _normalize(direction)
        departures = [d for d in departures if needle in _normalize(d["destination"])]

    _epoch = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
    departures.sort(key=lambda d: d["_dt"] if d["_dt"] is not None else _epoch)
    for d in departures:
        del d["_dt"]

    # Top-level line_code for the 256-wide board header (single-line context only)
    top_line_code = ""
    if line_refs and len(line_refs) == 1 and departures:
        top_line_code = departures[0]["line_code"]

    return {
        "station_name": station_name,
        "line_code": top_line_code,
        "departures": departures,
        "perturbations": "",
        "directions": directions if not direction else {},
    }


def search_stops(query: str) -> list:
    commons.check_settings()

    data = api.places(query)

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
