"""
Downloads of SNCF open data (TGV, Intercités, TER), as listed on
https://transport.data.gouv.fr/datasets/horaires-sncf - no API key required.
"""

import logging

import requests

from . import commons

logger = logging.getLogger(__name__)

# static timetable (GTFS zip, rebuilt daily)
GTFS_URL = (
    "https://www.data.gouv.fr/api/1/datasets/r/9ae758ec-cd7a-40cd-a890-bb3963224942"
)

# real-time (GTFS-RT trip updates, rebuilt every 2 minutes)
TRIP_UPDATES_URL = (
    "https://proxy.transport.data.gouv.fr/resource/sncf-gtfs-rt-trip-updates"
)


def _get(url: str, timeout: int, headers: dict = None):
    try:
        response = requests.get(url, timeout=timeout, headers=headers)
    except requests.exceptions.RequestException as e:
        raise commons.SncfException(f"SNCF data request error: {e}") from e

    if response.status_code not in (200, 304):
        raise commons.SncfException(f"SNCF data HTTP {response.status_code} ({url})")

    return response


def gtfs(etag: str = None):
    """Return (zip content, etag), or None if unchanged since etag."""
    response = _get(
        GTFS_URL, timeout=60, headers={"If-None-Match": etag} if etag else None
    )
    if response.status_code == 304:
        return None
    return response.content, response.headers.get("ETag")


def trip_updates():
    """Return serialised GTFS-RT trip updates feed."""
    return _get(TRIP_UPDATES_URL, timeout=15).content
