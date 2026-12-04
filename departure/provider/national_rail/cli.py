"""
CLI for National Rail
"""

import threading
import time
import logging

import click

from departure.board import board_client

from . import ui, national_rail, commons, view_model, data_updater

ONE_DAY_IN_SECONDS = 60 * 60 * 24
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """
    Information and departures for National Rail (UK).

    Note - Your National Rail authorisation token must be set: national_rail.token
    setting (see departure --help), e.g. the LDB_TOKEN environment variable.
    """


@click.command()
@click.argument("query_string")
def search(query_string):
    """Search for stations containing QUERY_STRING."""
    stations = national_rail.stations_by_string(query_string)
    ui.list_stations(stations)


@click.command(name="next")
@click.argument("station_id")
def next_services(station_id):
    """
    Get next services at station STATION_ID.

    Use search to find the STATION_ID for a station.
    """

    try:
        services = national_rail.next_services(station_id.upper())
    except commons.NationalRailException as e:
        print(f"error: {e}")
        return

    ui.list_services(services)


@click.command(name="board")
@click.argument("station_id")
@click.option(
    "--layout",
    type=click.Choice(["192", "256", "256h"], case_sensitive=False),
    default="192",
    help="Board layout (default: 192). Valid values are 192 (192x32, 3 rows), 256 (256x64, 4 equal-size rows), 256h (256x64, 3 equal-size rows + 1 high row).",
)
@click.option("--limit", "max_departures", type=int, default=None,
              help="Maximum number of departures to display.")
@click.option("--within-minutes", "within_minutes", type=int, default=None,
              help="Only show departures departing within this many minutes.")
def start_board(station_id, layout, max_departures, within_minutes):
    """
    Update a departure board with services at station STATION_ID.

    Use search to find the STATION_ID for a station.
    """

    station_id = station_id.upper()

    try:
        national_rail.check_params(station_id)
    except commons.NationalRailException as e:
        logger.warning("error: %s", str(e))
        return

    view_model_instances = {
        "192": view_model.ViewModelNationalRail_192_32_3_WebSocket,
        "256": view_model.ViewModelNationalRail_256_51_4_WebSocket,
        "256h": view_model.ViewModelNationalRail_256_51_4_WebSocket,  # reserved for future use
    }

    # start board
    board_client_instance = board_client.BoardClient()

    threading.Thread(
        target=board_client_instance.run,
        args=[
            view_model_instances[layout],
            data_updater.DataUpdaterNationalRail,
            {
                "station_id": station_id,
                "max_departures": max_departures,
                "within_minutes": within_minutes,
            },
        ],
    ).start()

    # run until interrupt
    try:
        while True:
            time.sleep(ONE_DAY_IN_SECONDS)
    except KeyboardInterrupt:
        logger.info("received interrupt")
        board_client_instance.running = False


cli.add_command(search)
cli.add_command(next_services)
cli.add_command(start_board)

if __name__ == "__main__":
    cli()
