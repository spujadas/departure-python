import os
import logging

import requests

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


def stop_monitoring(monitoring_ref: str, line_ref: str = None):
    """Fetch next departures for a stop (SIRI Lite)."""
    params = {"MonitoringRef": monitoring_ref}
    if line_ref:
        params["LineRef"] = line_ref
    return _get(f"{_BASE_URL}/stop-monitoring", params=params)


def places(query: str):
    """Search for stop areas by name using Navitia."""
    return _get(
        f"{_BASE_URL}/v2/navitia/places",
        params={"q": query, "type[]": "stop_area", "count": 20},
    )


def line_by_id(navitia_line_id: str):
    """Fetch Navitia line by ID (e.g. 'line:IDFM:C01275'). Returns code and commercial_mode."""
    return _get(f"{_BASE_URL}/v2/navitia/lines/{navitia_line_id}")
