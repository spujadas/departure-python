import threading
import time
import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from starlette.requests import Request

from . import idfm, commons, view_model, data_updater

logger = logging.getLogger(__name__)

router = APIRouter()


class StopRequest(BaseModel):
    monitoring_ref: str
    line_refs: Optional[List[str]] = None
    modes: Optional[List[str]] = None
    direction: Optional[str] = None
    max_departures: Optional[int] = None
    within_minutes: Optional[int] = None
    label: Optional[str] = None


@router.get("/stops/{query}")
async def search_stops(query: str):
    try:
        stops = idfm.search_stops(query)
    except commons.IdfmException as e:
        logger.warning(str(e))
        # not a list of stops: the front end tells the user that the search failed
        raise HTTPException(status_code=502, detail=str(e)) from e
    return stops


@router.get("/next/{monitoring_ref:path}")
async def next_departures(
    monitoring_ref: str,
    line_ref: Optional[str] = None,
    line_refs: Optional[List[str]] = Query(default=None),
    modes: Optional[List[str]] = Query(default=None),
    direction: Optional[str] = None,
):
    effective_line_refs = line_refs or ([line_ref] if line_ref else None)
    try:
        departures = idfm.next_departures(
            monitoring_ref,
            line_refs=effective_line_refs,
            modes=modes,
            direction=direction,
        )
    except commons.IdfmException as e:
        logger.warning(str(e))
        return {"status": "error", "message": str(e)}
    return {"status": "OK", "response": departures}


@router.post("/start-client")
async def start_client(stop_request: StopRequest, request: Request):
    if request.app.board_client.running:
        request.app.board_client.running = False
        time.sleep(1)

    request.app.board_client.label = stop_request.label

    threading.Thread(
        target=request.app.board_client.run,
        args=[
            view_model.ViewModelIdfm_192_32_3_WebSocket,
            data_updater.DataUpdaterIdfm,
            {
                "monitoring_ref": stop_request.monitoring_ref,
                "line_refs": stop_request.line_refs,
                "modes": stop_request.modes,
                "direction": stop_request.direction,
                "max_departures": stop_request.max_departures,
                "within_minutes": stop_request.within_minutes,
            },
        ],
    ).start()

    return {"status": "OK"}
