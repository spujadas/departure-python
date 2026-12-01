"""
Locations, from coordinates, airport codes, or names of places

Airports: hexdb.io. Places: Nominatim (data © OpenStreetMap contributors, ODbL). Its usage
policy (https://operations.osmfoundation.org/policies/nominatim/) requires, among other
things: no more than 1 request per second, a User-Agent that identifies the application,
caching, no search as you type, and being able to switch to another server.
"""

import os
import re
import threading
import time
from importlib import metadata

import requests

from . import api
from .commons import FlightsException

LOCATION_VARIABLE = "DEPARTURE_FLIGHTS_LOCATION"
NOMINATIM_VARIABLE = "DEPARTURE_NOMINATIM_URL"
NOMINATIM_URL = "https://nominatim.openstreetmap.org"
USER_AGENT = (
    f"departure/{metadata.version('departure')} "
    "(https://github.com/spujadas/departure-python)"
)
MIN_DELAY_IN_S = 1.1
MAX_RESULTS = 5
MAX_CACHE_SIZE = 200

# capitals: airport code (PAU is in Myanmar), otherwise place (Pau is in France)
AIRPORT_CODE = re.compile(r"[A-Z]{3}|[A-Z]{4}")

_lock = threading.Lock()
_last_request = None
_place_cache = {}
_airport_cache = {}


def check_coordinates(lat: float, lon: float) -> None:
    # written so that NaN is rejected
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise FlightsException("invalid latitude or longitude")


def _coordinates(text: str):
    """Returns (latitude, longitude), or None if text isn't coordinates."""
    parts = text.split(",")
    if len(parts) != 2:
        return None
    try:
        lat, lon = [float(x) for x in parts]
    except ValueError:
        return None
    check_coordinates(lat, lon)
    return lat, lon


def _airport(code: str):
    if code not in _airport_cache:
        _airport_cache[code] = api.hexdb_airport(code)
    return _airport_cache[code]


def _request_places(query: str) -> list:
    url = os.environ.get(NOMINATIM_VARIABLE, NOMINATIM_URL).rstrip("/") + "/search"
    try:
        response = requests.get(
            url,
            params={"q": query, "format": "jsonv2", "limit": MAX_RESULTS},
            headers={"User-Agent": USER_AGENT},
            timeout=api.TIMEOUT,
        )
        response.raise_for_status()
        return [
            {
                "name": place["display_name"],
                "lat": float(place["lat"]),
                "lon": float(place["lon"]),
            }
            for place in response.json()
        ]
    except requests.exceptions.RequestException as e:
        raise FlightsException(f"place search failed ({type(e).__name__})") from e
    except (KeyError, TypeError, ValueError) as e:
        raise FlightsException("place search: unexpected response") from e


def _places(query: str) -> list:
    global _last_request  # pylint: disable=global-statement

    key = " ".join(query.lower().split())
    # one request at a time
    with _lock:
        if key not in _place_cache:
            if _last_request is not None:
                wait = _last_request + MIN_DELAY_IN_S - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
            try:
                places = _request_places(query)
            finally:
                _last_request = time.monotonic()
            if len(_place_cache) >= MAX_CACHE_SIZE:
                # oldest first (dictionaries are ordered)
                del _place_cache[next(iter(_place_cache))]
            _place_cache[key] = places
        return _place_cache[key]


def clear_caches() -> None:
    _place_cache.clear()
    _airport_cache.clear()


def search(query: str) -> list:
    """Returns list of dicts with name, lat and lon (best match first)."""
    query = query.strip()
    if not query:
        return []
    coordinates = _coordinates(query)
    if coordinates:
        lat, lon = coordinates
        return [{"name": f"{lat:.2f},{lon:.2f}", "lat": lat, "lon": lon}]
    if AIRPORT_CODE.fullmatch(query):
        airport = _airport(query)
        if airport:
            return [airport]
    return _places(query)


def resolve(location: str = None) -> dict:
    """Returns dict with name, lat and lon, for coordinates, an airport code, or the name of
    a place (default: environment variable)."""
    location = location or os.environ.get(LOCATION_VARIABLE)
    if not location:
        raise FlightsException(
            f"no location, and {LOCATION_VARIABLE} environment variable not set"
        )
    results = search(location)
    if not results:
        raise FlightsException("location not found")
    return results[0]
