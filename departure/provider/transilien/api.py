import os
import logging

import requests

from . import commons

logger = logging.getLogger(__name__)

_BASE_URL = "https://prim.iledefrance-mobilites.fr/marketplace"


def _headers():
    return {"apikey": os.environ.get("IDFM_API_KEY", "")}


def _get(url, params=None):
    try:
        response = requests.get(url, headers=_headers(), params=params, timeout=15)
    except requests.exceptions.Timeout:
        logger.warning("IDFM API request timed out")
        return None
    except Exception as e:  # pylint: disable=broad-except
        logger.warning("IDFM API request error: %s", str(e))
        return None

    if response.status_code == 200:
        return response.json()

    logger.warning("IDFM API HTTP %d: %s", response.status_code, response.text[:500])
    return None


def stop_monitoring(monitoring_ref: str):
    """Fetch next departures for a stop (SIRI Lite)."""
    return _get(
        f"{_BASE_URL}/stop-monitoring",
        params={"MonitoringRef": monitoring_ref},
    )


def places(query: str):
    """Search for stop areas by name using Navitia."""
    return _get(
        f"{_BASE_URL}/v2/navitia/places",
        params={"q": query, "type[]": "stop_area", "count": 20},
    )


def departures(station_id):
    """Kept for compatibility; station_id is now a STIF MonitoringRef."""
    commons.check_env_vars()
    if not station_id.endswith(":"):
        station_id = station_id + ":"
    return stop_monitoring(station_id)
