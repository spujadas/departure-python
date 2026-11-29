import threading
import time
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from starlette.requests import Request

from . import sncf, commons, view_model, data_updater

logger = logging.getLogger(__name__)

router = APIRouter()


class Station(BaseModel):
    stop_area_id: str
    max_departures: Optional[int] = None
    within_minutes: Optional[int] = None
    label: Optional[str] = None


# routes aren't async, as they may block (timetable download and import)
@router.get("/search/{search_string}")
def search(search_string):
    try:
        return sncf.stations_by_string(search_string)
    except commons.SncfException as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


# debugging only
@router.get("/next/{stop_area_id}")
def next_trains(stop_area_id):
    stop_area_id = stop_area_id.upper()

    try:
        response = sncf.next_trains(stop_area_id)
    except commons.SncfException as e:
        return {"status": "error", "message": str(e)}

    # request next services
    return {"status": "OK", "response": response}


# curl -X POST http://localhost:8000/sncf/start-client -d {\"stop_area_id\":\"87393702\"}
@router.post("/start-client")
def start_client(station: Station, request: Request):
    # check parameters
    stop_area_id = station.stop_area_id
    try:
        sncf.check_params(stop_area_id)
    except commons.SncfException as e:
        logger.warning(str(e))
        return {"status": "error", "message": str(e)}

    # stop board client if already running
    if request.app.board_client.running:
        request.app.board_client.running = False
        time.sleep(1)

    request.app.board_client.label = station.label

    # start board
    threading.Thread(
        target=request.app.board_client.run,
        args=[
            view_model.ViewModelSncf_192_32_3_WebSocket,
            data_updater.DataUpdaterSncf,
            {
                "stop_area_id": stop_area_id,
                "max_departures": station.max_departures,
                "within_minutes": station.within_minutes,
            },
        ],
    ).start()

    return {"status": "OK"}
