"""
Aircraft near a location
"""

import threading
import time

from . import api, geo, locations, routes
from .commons import FlightsException

DEFAULT_RADIUS_IN_KM = 30
DEFAULT_MAX_FLIGHTS = 6

# older positions are ignored
MAX_POSITION_AGE_IN_S = 15
# vertical speed from which aircraft is climbing or descending
LEVEL_FT_PER_MIN = 300
EMERGENCY_SQUAWK = "7700"

# callsigns are sent separately from positions, and may be missing for a while
CALLSIGN_TTL_IN_S = 10 * 60
MAX_CALLSIGNS = 5000

_callsigns = {}
_callsigns_lock = threading.Lock()


def clear_callsigns():
    with _callsigns_lock:
        _callsigns.clear()


def _callsign(aircraft) -> str:
    """Callsign of aircraft, or the last one it sent if it's recent."""
    callsign = (aircraft.get("flight") or "").strip().upper()
    address = aircraft.get("hex")
    now = time.monotonic()
    with _callsigns_lock:
        if callsign:
            _callsigns.pop(address, None)
            if len(_callsigns) >= MAX_CALLSIGNS:
                # oldest first (dictionaries are ordered)
                del _callsigns[next(iter(_callsigns))]
            _callsigns[address] = (now + CALLSIGN_TTL_IN_S, callsign)
        else:
            expiry, last = _callsigns.get(address, (0, ""))
            if expiry > now:
                callsign = last
    return callsign


def check_params(lat: float, lon: float, radius_km: float = DEFAULT_RADIUS_IN_KM):
    locations.check_coordinates(lat, lon)
    if not 0 < radius_km <= api.MAX_RADIUS_IN_KM:
        raise FlightsException(f"radius must be up to {api.MAX_RADIUS_IN_KM} km")


def _number(value):
    is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
    return value if is_number else None


def _altitude(aircraft):
    for key in ("alt_baro", "alt_geom"):
        altitude = _number(aircraft.get(key))
        if altitude is not None:
            # pressure altitude, so may be negative near the ground
            return max(0, altitude)
    return None


def _trend(aircraft) -> int:
    for key in ("baro_rate", "geom_rate"):
        rate = _number(aircraft.get(key))
        if rate is not None:
            if rate >= LEVEL_FT_PER_MIN:
                return 1
            return -1 if rate <= -LEVEL_FT_PER_MIN else 0
    return 0


def _is_on_ground(aircraft) -> bool:
    # category C: ground vehicles and obstacles
    category = aircraft.get("category") or ""
    return aircraft.get("alt_baro") == "ground" or category.startswith("C")


def _flight(aircraft, lat, lon):
    """Returns None if aircraft isn't flying, or its position isn't known."""
    aircraft_lat = _number(aircraft.get("lat"))
    aircraft_lon = _number(aircraft.get("lon"))
    if aircraft_lat is None or aircraft_lon is None or _is_on_ground(aircraft):
        return None
    if (_number(aircraft.get("seen_pos")) or 0) > MAX_POSITION_AGE_IN_S:
        return None

    callsign = _callsign(aircraft)
    registration = (aircraft.get("r") or "").strip()
    direction = geo.bearing(lat, lon, aircraft_lat, aircraft_lon)
    return {
        "hex": aircraft.get("hex"),
        "callsign": callsign,
        "registration": registration,
        "label": callsign or registration or (aircraft.get("hex") or "?").upper(),
        # tail number, rather than flight
        "is_tail_number": callsign in ("", registration.replace("-", "").upper()),
        "type": aircraft.get("t") or "",
        "lat": aircraft_lat,
        "lon": aircraft_lon,
        "altitude_ft": _altitude(aircraft),
        "trend": _trend(aircraft),
        "speed_kt": _number(aircraft.get("gs")),
        "distance_km": geo.distance_km(lat, lon, aircraft_lat, aircraft_lon),
        "direction": geo.compass_point(direction),
        "emergency": aircraft.get("squawk") == EMERGENCY_SQUAWK,
    }


def _add_route(flight) -> None:
    callsign = flight["callsign"]
    airline = routes.airline(callsign)
    flight["airline"] = airline["name"] if airline else ""
    # letters in callsign: not the number passengers know (e.g. BAW447X isn't BA447X)
    if airline and airline["iata"] and callsign[3:].isdigit():
        flight["label"] = airline["iata"] + callsign[3:]

    flight["route"] = routes.route(
        callsign, flight["lat"], flight["lon"], flight["altitude_ft"]
    )


def route_text(flight) -> str:
    """e.g. "CDG > BOD", with a question mark if uncertain; empty if unknown"""
    route = flight["route"]
    if not route:
        return ""
    origin, destination = [
        a["iata"] or a["icao"] for a in (route["origin"], route["destination"])
    ]
    return f"{origin} > {destination}" + ("" if route["certain"] else " ?")


def nearest(
    lat: float,
    lon: float,
    radius_km: float = DEFAULT_RADIUS_IN_KM,
    min_altitude_ft: float = None,
    max_altitude_ft: float = None,
    max_flights: int = None,
) -> list:
    """Flights near a location, nearest first."""
    check_params(lat, lon, radius_km)

    def is_selected(flight):
        if flight is None or flight["distance_km"] > radius_km:
            return False
        altitude = flight["altitude_ft"]
        if altitude is None:
            return min_altitude_ft is None and max_altitude_ft is None
        return (min_altitude_ft is None or altitude >= min_altitude_ft) and (
            max_altitude_ft is None or altitude <= max_altitude_ft
        )

    candidates = [_flight(a, lat, lon) for a in api.aircraft_near(lat, lon, radius_km)]
    result = sorted(
        (f for f in candidates if is_selected(f)), key=lambda f: f["distance_km"]
    )[: max_flights or DEFAULT_MAX_FLIGHTS]

    # only for those that are displayed
    routes.prefetch([f["callsign"] for f in result])
    for flight in result:
        _add_route(flight)
    return result
