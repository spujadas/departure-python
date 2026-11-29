"""
CLI for SNCF
"""

import threading
import time
import logging

import click

from departure.board import board_client

from . import ui, sncf, commons, view_model, data_updater

ONE_DAY_IN_SECONDS = 60 * 60 * 24
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """
    Information and departures for SNCF (FR).

    Uses open data from transport.data.gouv.fr (no key required). The timetable is
    downloaded on first use.
    """


@click.command()
@click.argument("query_string")
def search(query_string):
    """Search for stations containing QUERY_STRING."""
    try:
        stations = sncf.stations_by_string(query_string)
    except commons.SncfException as e:
        print(f"error: {e}")
        return

    if not stations:
        print("no matching stations")
        return

    ui.list_stations(stations)


@click.command(name="next")
@click.argument("stop_area_id")
@click.option(
    "--full",
    "timetable_for_all_trains",
    is_flag=True,
    help="displays timetable for all trains, instead of just first one",
)
def next_departures(stop_area_id, timetable_for_all_trains):
    """
    Get next departures at station STOP_AREA_ID.

    Use search to find the STOP_AREA_ID for a station.
    """

    try:
        trains = sncf.next_trains(stop_area_id, timetable_for_all_trains)
    except commons.SncfException as e:
        print(f"error: {e}")
        return

    ui.list_trains(trains)


@click.command(name="board")
@click.argument("stop_area_id")
@click.option(
    "--layout",
    type=click.Choice(["192", "256", "256h"], case_sensitive=False),
    default="192",
    help="Board layout (default: 192). Valid values are 192 (192x32, 3 rows), 256 (256x64, 4 equal-size rows), 256h (256x64, 3 equal-size rows + 1 high row).",
)
@click.option("--limit", "max_departures", type=int, default=None,
              help="Maximum number of departures to display.")
@click.option("--within-minutes", "within_minutes", type=int, default=None,
              help="Only show departures within this many minutes.")
def start_board(stop_area_id, layout, max_departures, within_minutes):
    """Update a departure board with departures at station STOP_AREA_ID.

    Use search to find the STOP_AREA_ID for a station."""

    try:
        sncf.check_params(stop_area_id)
    except commons.SncfException as e:
        logger.error("error: %s", str(e))
        return

    view_model_instances = {
        "192": view_model.ViewModelSncf_192_32_3_WebSocket,
        "256": view_model.ViewModelSncf_256_51_4_WebSocket,
        "256h": view_model.ViewModelSncf_256_51_4_WebSocket,  # reserved for future use
    }

    # start board
    board_client_instance = board_client.BoardClient()

    threading.Thread(
        target=board_client_instance.run,
        args=[
            view_model_instances[layout],
            data_updater.DataUpdaterSncf,
            {
                "stop_area_id": stop_area_id,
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
cli.add_command(next_departures)
cli.add_command(start_board)

if __name__ == "__main__":
    cli()
