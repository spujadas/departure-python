"""
Distances and bearings
"""

import math

EARTH_RADIUS_IN_KM = 6371.0
KM_PER_NAUTICAL_MILE = 1.852

COMPASS_POINTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    half_lon = math.radians(lon2 - lon1) / 2
    a = (
        math.sin((phi2 - phi1) / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(half_lon) ** 2
    )
    return 2 * EARTH_RADIUS_IN_KM * math.asin(math.sqrt(min(1.0, a)))


def bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial bearing from point 1 to point 2, in degrees (0 is north, 90 is east)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta = math.radians(lon2 - lon1)
    y = math.sin(delta) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(
        delta
    )
    return math.degrees(math.atan2(y, x)) % 360


def compass_point(degrees: float) -> str:
    return COMPASS_POINTS[round(degrees / 45) % 8]
