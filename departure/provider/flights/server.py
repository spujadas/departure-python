import logging
import threading
import time
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from starlette.requests import Request

from . import commons, data_updater, flights, locations, view_model

logger = logging.getLogger(__name__)

router = APIRouter()


class Location(BaseModel):
    # default: DEPARTURE_FLIGHTS_LOCATION environment variable of the server
    location: Optional[str] = None
    radius_km: float = flights.DEFAULT_RADIUS_IN_KM
    min_altitude_ft: Optional[float] = None
    max_altitude_ft: Optional[float] = None
    max_departures: Optional[int] = None
    units: Literal["aviation", "metric"] = "aviation"
    label: Optional[str] = None


# not async: requests are blocking
@router.get("/search/{query:path}")
def search(query: str):
    try:
        return locations.search(query)
    except commons.FlightsException as e:
        logger.warning(str(e))
        raise HTTPException(status_code=502, detail=str(e)) from e


@router.get("/next")
def nearest(
    location: Optional[str] = None,
    radius_km: float = flights.DEFAULT_RADIUS_IN_KM,
    min_altitude_ft: Optional[float] = None,
    max_altitude_ft: Optional[float] = None,
    max_departures: Optional[int] = None,
):
    try:
        place = locations.resolve(location)
        response = flights.nearest(
            place["lat"],
            place["lon"],
            radius_km,
            min_altitude_ft,
            max_altitude_ft,
            max_departures,
        )
    except commons.FlightsException as e:
        logger.warning(str(e))
        return {"status": "error", "message": str(e)}
    return {"status": "OK", "response": response}


@router.post("/start-client")
def start_client(location: Location, request: Request):
    try:
        place = locations.resolve(location.location)
        flights.check_params(place["lat"], place["lon"], location.radius_km)
    except commons.FlightsException as e:
        logger.warning(str(e))
        return {"status": "error", "message": str(e)}

    # stop board client if already running
    if request.app.board_client.running:
        request.app.board_client.running = False
        time.sleep(1)

    request.app.board_client.label = location.label

    # start board
    threading.Thread(
        target=request.app.board_client.run,
        args=[
            view_model.ViewModelFlights_192_32_3_WebSocket,
            data_updater.DataUpdaterFlights,
            {
                "lat": place["lat"],
                "lon": place["lon"],
                "radius_km": location.radius_km,
                "min_altitude_ft": location.min_altitude_ft,
                "max_altitude_ft": location.max_altitude_ft,
                "max_departures": location.max_departures,
                "units": location.units,
            },
        ],
    ).start()

    return {"status": "OK"}
