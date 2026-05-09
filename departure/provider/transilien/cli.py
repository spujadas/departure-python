"""
CLI for Transilien / Île-de-France Mobilités (IDFM PRIM API)
"""

import threading
import time
import logging

import click

from departure.board import board_client

from . import ui, transilien, commons, view_model, data_updater

ONE_DAY_IN_SECONDS = 60 * 60 * 24
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """
    Information and departures for Transilien (FR).

    Requires IDFM_API_KEY environment variable (register at
    https://prim.iledefrance-mobilites.fr/).

    Station IDs use the SIRI MonitoringRef format, e.g.
    STIF:StopPoint:Q:63880:  Use the search command to find them.
    """


@click.command()
@click.argument("query_string")
def search(query_string):
    """Search for stops containing QUERY_STRING."""
    try:
        stops = transilien.search_stops(query_string)
    except commons.TransilienException as e:
        print(f"error: {str(e)}")
        return
    if not stops:
        print("No results.")
        return
    ui.list_stops(stops)


@click.command(name="next")
@click.argument("station_id")
def next_trains(station_id):
    """
    Get next trains at STATION_ID (a STIF MonitoringRef).

    Use the search command to find the STATION_ID for a stop.
    """
    try:
        trains, _ = transilien.next_trains(station_id)
    except commons.TransilienException as e:
        print(f"error: {str(e)}")
        return

    ui.list_trains(trains)


@click.command(name="board")
@click.argument("station_id")
@click.option(
    "--layout",
    type=click.Choice(["192", "256", "256h"], case_sensitive=False),
    default="192",
    help="Board layout (default: 192).",
)
def start_board(station_id, layout):
    """
    Update a departure board with trains at STATION_ID.

    Use the search command to find the STATION_ID for a stop.
    """

    view_model_instances = {
        "192": view_model.ViewModelTransilien_192_32_3_WebSocket,
        "256": view_model.ViewModelTransilien_256_51_4_WebSocket,
        "256h": view_model.ViewModelTransilien_256_51_4_WebSocket,  # reserved for future use
    }

    try:
        transilien.check_params(station_id)
    except commons.TransilienException as e:
        print(f"error: {str(e)}")
        return

    board_client_instance = board_client.BoardClient()

    threading.Thread(
        target=board_client_instance.run,
        args=[
            view_model_instances[layout],
            data_updater.DataUpdaterTransilien,
            {"station_id": station_id},
        ],
    ).start()

    try:
        while True:
            time.sleep(ONE_DAY_IN_SECONDS)
    except KeyboardInterrupt:
        logger.info("received interrupt")
        board_client_instance.running = False


cli.add_command(search)
cli.add_command(next_trains)
cli.add_command(start_board)

if __name__ == "__main__":
    cli()
