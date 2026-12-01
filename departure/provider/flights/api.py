"""
Aircraft positions (adsb.fi, or adsb.lol if it's down), and routes (adsbdb, hexdb.io)

All are free, for personal use, and need no key. See README for terms.
"""

import datetime
import logging
import math
import time

import requests

from . import geo
from .commons import FlightsException

logger = logging.getLogger(__name__)

# (connect, read)
TIMEOUT = (4, 6)
# routes are optional: don't wait as long
ROUTE_TIMEOUT = (3, 4)

# after a failure, leave adsb.fi alone for a while (requests that it rejects count
# towards a temporary block)
ADSB_FI_PAUSE_IN_S = 60
# adsb.lol allows 500 requests per day without a key
ADSB_LOL_MAX_REQUESTS_PER_DAY = 450

MAX_RADIUS_IN_KM = 400

# the location sent is rounded (to about 1 km), so ask for aircraft slightly further away
LOCATION_DECIMALS = 2
LOCATION_MARGIN_IN_KM = 1

_adsb_fi_paused_until = 0.0
_adsb_lol_day = None
_adsb_lol_requests = 0


def _get_json(url: str, timeout=TIMEOUT):
    """Returns parsed response, or None if not found."""
    try:
        response = requests.get(url, timeout=timeout)
    except requests.exceptions.RequestException as e:
        # not the exception itself: it contains the URL, i.e. the location
        raise FlightsException(f"request failed ({type(e).__name__})") from e

    if response.status_code == 404:
        return None
    if response.status_code != 200:
        raise FlightsException(f"HTTP {response.status_code}")

    try:
        return response.json()
    except ValueError as e:
        raise FlightsException("invalid response") from e


def _aircraft(url: str) -> list:
    data = _get_json(url)
    if not isinstance(data, dict) or not isinstance(data.get("ac"), list):
        raise FlightsException("unexpected response")
    return data["ac"]


def _aircraft_adsb_fi(lat, lon, radius_nm) -> list:
    global _adsb_fi_paused_until  # pylint: disable=global-statement

    if time.monotonic() < _adsb_fi_paused_until:
        raise FlightsException("paused after failure")
    try:
        return _aircraft(
            f"https://opendata.adsb.fi/api/v3/lat/{lat}/lon/{lon}/dist/{radius_nm}"
        )
    except FlightsException:
        _adsb_fi_paused_until = time.monotonic() + ADSB_FI_PAUSE_IN_S
        raise


def _aircraft_adsb_lol(lat, lon, radius_nm) -> list:
    global _adsb_lol_day, _adsb_lol_requests  # pylint: disable=global-statement

    today = datetime.datetime.now(datetime.timezone.utc).date()
    if today != _adsb_lol_day:
        _adsb_lol_day, _adsb_lol_requests = today, 0
    if _adsb_lol_requests >= ADSB_LOL_MAX_REQUESTS_PER_DAY:
        raise FlightsException("daily limit reached")
    _adsb_lol_requests += 1

    return _aircraft(f"https://api.adsb.lol/v2/point/{lat}/{lon}/{radius_nm}")


def aircraft_near(lat: float, lon: float, radius_km: float) -> list:
    """Aircraft (in the format of readsb) within radius_km of a location, or slightly
    further away."""
    lat, lon = round(lat, LOCATION_DECIMALS), round(lon, LOCATION_DECIMALS)
    radius_nm = math.ceil(
        (radius_km + LOCATION_MARGIN_IN_KM) / geo.KM_PER_NAUTICAL_MILE
    )

    errors = []
    for name, source in (
        ("adsb.fi", _aircraft_adsb_fi),
        ("adsb.lol", _aircraft_adsb_lol),
    ):
        try:
            return source(lat, lon, radius_nm)
        except FlightsException as e:
            errors.append(f"{name}: {e}")
    raise FlightsException("no aircraft positions - " + ", ".join(errors))


def _airport(iata, icao, lat, lon):
    return {"iata": iata, "icao": icao, "lat": float(lat), "lon": float(lon)}


def adsbdb_route(callsign: str):
    """Returns list of airports, or None if unknown."""
    data = _get_json(f"https://api.adsbdb.com/v0/callsign/{callsign}", ROUTE_TIMEOUT)
    try:
        if data is None or not isinstance(data["response"], dict):
            return None
        route = data["response"]["flightroute"]
        stops = [route["origin"], route.get("midpoint"), route["destination"]]
        return [
            _airport(s["iata_code"], s["icao_code"], s["latitude"], s["longitude"])
            for s in stops
            if s
        ]
    except (KeyError, TypeError, ValueError) as e:
        raise FlightsException("unexpected response") from e


def hexdb_route(callsign: str):
    """Returns list of airports, or None if unknown."""
    data = _get_json(f"https://hexdb.io/api/v2/routes/{callsign}", ROUTE_TIMEOUT)
    try:
        if data is None:
            return None
        return [
            _airport(s["iata"], s["icao"], s["latitude"], s["longitude"])
            for s in data["airports"]
        ]
    except (KeyError, TypeError, ValueError) as e:
        raise FlightsException("unexpected response") from e


def hexdb_airport(code: str):
    """Returns dict with name, lat and lon, or None if unknown (IATA or ICAO code)."""
    data = _get_json(f"https://hexdb.io/api/v2/airports/{code}")
    try:
        if data is None:
            return None
        return {
            "name": f"{data['name']} ({code})",
            "lat": float(data["latitude"]),
            "lon": float(data["longitude"]),
        }
    except (KeyError, TypeError, ValueError) as e:
        raise FlightsException("unexpected response") from e


def adsbdb_airline(icao_code: str):
    """Returns dict with name and iata, or None if unknown."""
    data = _get_json(f"https://api.adsbdb.com/v0/airline/{icao_code}", ROUTE_TIMEOUT)
    try:
        if data is None or not isinstance(data["response"], list):
            return None
        for airline in data["response"]:
            if airline["icao"] == icao_code:
                return {"name": airline["name"], "iata": airline["iata"]}
        return None
    except (KeyError, TypeError) as e:
        raise FlightsException("unexpected response") from e
