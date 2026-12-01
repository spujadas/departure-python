"""
Routes and airlines of flights, from their callsigns

Free route databases are often incomplete, out of date, or wrong. So routes are:
- compared (two databases),
- only used if the aircraft is plausibly on them.

Kept in memory only.
"""

import concurrent.futures
import logging
import re
import threading
import time

from . import api, geo
from .commons import FlightsException

logger = logging.getLogger(__name__)

# airline flights only (e.g. AFR7442, BAW447X), rather than registrations (e.g. FGABC)
AIRLINE_CALLSIGN = re.compile(r"[A-Z]{3}\d[A-Z0-9]{0,4}")

FOUND_TTL_IN_S = 12 * 3600
NOT_FOUND_TTL_IN_S = 3 * 3600
ERROR_TTL_IN_S = 5 * 60
MAX_CACHE_SIZE = 2000
MAX_WORKERS = 6

# longest plausible detour from the great circle
DETOUR_RATIO = 0.2
DETOUR_IN_KM = 100
# aircraft below this altitude are near an airport of the route
LOW_ALTITUDE_IN_FT = 4000
LOW_ALTITUDE_MAX_DISTANCE_IN_KM = 75


class _Cache:
    def __init__(self, fetch):
        self.fetch = fetch
        self.entries = {}
        self.lock = threading.Lock()

    def get(self, key):
        with self.lock:
            if key in self.entries and self.entries[key][0] > time.monotonic():
                return self.entries[key][1]
        try:
            value = self.fetch(key)
            ttl = FOUND_TTL_IN_S if value else NOT_FOUND_TTL_IN_S
        except FlightsException as e:
            logger.info("no answer for %s: %s", key, e)
            value, ttl = None, ERROR_TTL_IN_S
        with self.lock:
            self.entries.pop(key, None)
            if len(self.entries) >= MAX_CACHE_SIZE:
                # oldest first (dictionaries are ordered)
                del self.entries[next(iter(self.entries))]
            self.entries[key] = (time.monotonic() + ttl, value)
        return value

    def clear(self):
        with self.lock:
            self.entries.clear()


# pylint: disable=unnecessary-lambda
# lambdas: so that functions can be replaced in tests
_route_caches = [
    _Cache(lambda callsign: api.adsbdb_route(callsign)),
    _Cache(lambda callsign: api.hexdb_route(callsign)),
]
_airline_cache = _Cache(lambda icao_code: api.adsbdb_airline(icao_code))


def clear_caches():
    for cache in _route_caches + [_airline_cache]:
        cache.clear()


def is_airline_callsign(callsign: str) -> bool:
    return AIRLINE_CALLSIGN.fullmatch(callsign) is not None


def prefetch(callsigns: list) -> None:
    """Look up several flights at the same time."""
    callsigns = [c for c in callsigns if is_airline_callsign(c)]
    jobs = [(cache, c) for c in callsigns for cache in _route_caches]
    jobs += [(_airline_cache, code) for code in {c[:3] for c in callsigns}]
    if jobs:
        with concurrent.futures.ThreadPoolExecutor(MAX_WORKERS) as executor:
            list(executor.map(lambda job: job[0].get(job[1]), jobs))


def airline(callsign: str):
    """Returns dict with name and iata, or None."""
    if not is_airline_callsign(callsign):
        return None
    return _airline_cache.get(callsign[:3])


def _length_km(origin, destination) -> float:
    return geo.distance_km(
        origin["lat"], origin["lon"], destination["lat"], destination["lon"]
    )


def _detour_km(origin, destination, lat, lon) -> float:
    return (
        geo.distance_km(origin["lat"], origin["lon"], lat, lon)
        + geo.distance_km(lat, lon, destination["lat"], destination["lon"])
        - _length_km(origin, destination)
    )


def _is_plausible(origin, destination, lat, lon, altitude) -> bool:
    max_detour = _length_km(origin, destination) * DETOUR_RATIO + DETOUR_IN_KM
    if _detour_km(origin, destination, lat, lon) > max_detour:
        return False
    if altitude is not None and altitude < LOW_ALTITUDE_IN_FT:
        nearest = min(
            geo.distance_km(a["lat"], a["lon"], lat, lon)
            for a in (origin, destination)
        )
        return nearest <= LOW_ALTITUDE_MAX_DISTANCE_IN_KM
    return True


def _plausible_leg(airports, lat, lon, altitude):
    """The leg that the aircraft is most likely to be on, or None."""
    legs = [
        leg
        for leg in zip(airports, airports[1:])
        if _is_plausible(*leg, lat, lon, altitude)
    ]
    return min(legs, key=lambda leg: _detour_km(*leg, lat, lon), default=None)


def route(callsign: str, lat: float, lon: float, altitude: float):
    """Returns dict with origin, destination (airports), and certain, or None."""
    if not is_airline_callsign(callsign):
        return None

    known = [r for r in (cache.get(callsign) for cache in _route_caches) if r]
    legs = [leg for leg in (_plausible_leg(r, lat, lon, altitude) for r in known) if leg]
    if not legs:
        return None

    def codes(leg):
        return [airport["icao"] for airport in leg]

    agree = len(legs) == len(known) and all(codes(x) == codes(legs[0]) for x in legs)
    origin, destination = legs[0]
    return {"origin": origin, "destination": destination, "certain": agree}
