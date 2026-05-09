import threading
import time
import logging

from fastapi import APIRouter
from pydantic import BaseModel
from starlette.requests import Request

from . import ratp, commons, view_model, data_updater

logger = logging.getLogger(__name__)

router = APIRouter()


class StopRequest(BaseModel):
    monitoring_ref: str
    line_ref: str = None


@router.get("/stops/{query}")
async def search_stops(query: str):
    return ratp.search_stops(query)


@router.get("/next/{monitoring_ref:path}")
async def next_departures(monitoring_ref: str, line_ref: str = None):
    try:
        departures = ratp.next_departures(monitoring_ref, line_ref)
    except commons.RatpException as e:
        logger.warning(str(e))
        return {"status": "error", "message": str(e)}
    return {"status": "OK", "response": departures}


@router.post("/start-client")
async def start_client(stop_request: StopRequest, request: Request):
    if request.app.board_client.running:
        request.app.board_client.running = False
        time.sleep(1)

    threading.Thread(
        target=request.app.board_client.run,
        args=[
            view_model.ViewModelRatp_192_32_3_WebSocket,
            data_updater.DataUpdaterRatp,
            {
                "monitoring_ref": stop_request.monitoring_ref,
                "line_ref": stop_request.line_ref,
            },
        ],
    ).start()

    return {"status": "OK"}
