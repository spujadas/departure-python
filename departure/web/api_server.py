# 1) set provider environment variables
# 2) set IP address of board in environment variable DEPARTURE_BOARD_SERVER
# 3) uvicorn api_server:app --reload --host 0.0.0.0

import time
import os
from importlib import metadata
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.responses import FileResponse

import departure.provider.national_rail.server as national_rail_server
import departure.provider.idfm.server as idfm_server
import departure.provider.sncf.server as sncf_server
import departure.provider.tfl_tube.server as tfl_tube_server
import departure.provider.ns.server as ns_server
import departure.provider.flights.server as flights_server
from departure.board import board_client
from departure.commons.log import init_logging
from . import admin


# initialise logging
init_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    if app.board_client.running:
        app.board_client.running = False


# initialise app
app = FastAPI(
    title="Departure",
    description="Departures from public transport operators, and departure boards.",
    version=metadata.version("departure"),
    lifespan=lifespan,
)

# initialise shared board client
app.board_client = board_client.BoardClient()

# ids (route prefixes) of providers to disable, e.g. {'sncf'}
DISABLED_PROVIDERS = set()

### API routes first
if 'national-rail' not in DISABLED_PROVIDERS:
    app.include_router(national_rail_server.router, prefix="/national-rail")
if 'idfm' not in DISABLED_PROVIDERS:
    app.include_router(idfm_server.router, prefix="/idfm")
if 'sncf' not in DISABLED_PROVIDERS:
    app.include_router(sncf_server.router, prefix="/sncf")
if 'tfl-tube' not in DISABLED_PROVIDERS:
    app.include_router(tfl_tube_server.router, prefix="/tfl-tube")
if 'ns' not in DISABLED_PROVIDERS:
    app.include_router(ns_server.router, prefix="/ns")
if 'flights' not in DISABLED_PROVIDERS:
    app.include_router(flights_server.router, prefix="/flights")


@app.get("/providers")
async def get_providers():
    return {"disabled": list(DISABLED_PROVIDERS)}


@app.post("/stop-client")
async def stop_client():
    if app.board_client.running:
        app.board_client.running = False
        app.board_client.label = None
        time.sleep(1)

    return {"status": "OK"}


@app.get("/client-status")
async def client_status():
    if app.board_client.running:
        return {"client_status": "running", "label": app.board_client.label}
    return {"client_status": "stopped", "label": None}


@app.get("/board-server-status")
async def board_server_status():
    return admin.is_board_server_up()


### static files second (https://github.com/tiangolo/fastapi/issues/130) if root set
if "DEPARTURE_STATIC_WEBROOT" in os.environ:
    # index
    @app.get("/")
    async def read_index():
        return FileResponse(f"{os.environ['DEPARTURE_STATIC_WEBROOT']}/index.html")

    # other static files
    app.mount(
        "/",
        StaticFiles(directory=os.environ["DEPARTURE_STATIC_WEBROOT"]),
        name="static",
    )
