import logging

import requests

from departure.commons import config

from .commons import IdfmException

logger = logging.getLogger(__name__)

_BASE_URL = "https://prim.iledefrance-mobilites.fr/marketplace"


def _headers():
    return {"apikey": config.get("idfm.api_key") or ""}


def _get(url, params=None):
    try:
        response = requests.get(url, headers=_headers(), params=params, timeout=15)
    except requests.exceptions.Timeout as e:
        raise IdfmException("IDFM API request timed out") from e
    except requests.exceptions.RequestException as e:
        raise IdfmException(f"IDFM API request error: {e}") from e

    if response.status_code != 200:
        # e.g. reason for rejecting a request (rather than error page of gateway)
        if not response.text.lstrip().startswith("<"):
            logger.debug("IDFM API response: %s", response.text[:500])
        raise IdfmException(f"IDFM API returned HTTP {response.status_code}")

    try:
        return response.json()
    except ValueError as e:
        raise IdfmException("IDFM API returned an invalid response") from e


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
