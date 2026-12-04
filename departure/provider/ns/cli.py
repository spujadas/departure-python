"""
CLI for Nederlandse Spoorwegen
"""

import threading
import time
import logging

import click

from departure.board import board_client

from . import ui, ns, commons, view_model, data_updater

ONE_DAY_IN_SECONDS = 60 * 60 * 24
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """
    Information and departures for Nederlandse Spoorwegen (NL).

    Note - Your NS API key must be set: ns.api_key setting (see departure --help), e.g.
    the NS_API_KEY environment variable.
    """


@click.command()
@click.argument("query_string")
def search(query_string):
    """Search for stations containing QUERY_STRING."""
    stations = ns.search(query_string)
    ui.list_stations(stations)


@click.command(name="next")
@click.argument("ns_code")
@click.option(
    "--full",
    "timetable_for_all_trains",
    is_flag=True,
    help="displays timetable for all trains, instead of just first one",
)
def next_departures(ns_code, timetable_for_all_trains):
    """
    Get next departures at station NS_CODE.

    Use search to find the NS_CODE for a station.
    """

    ns_code = ns_code.upper()
    try:
        trains = ns.departures_with_schedule(ns_code, timetable_for_all_trains)
    except commons.NSException as e:
        print(f"error: {str(e)}")
        return

    ui.list_departures_with_schedule(trains, ns_code)


@click.command(name="board")
@click.argument("ns_code")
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
def start_board(ns_code, layout, max_departures, within_minutes):
    """Update a departure board with departures at station NS_CODE.

    Use search to find the NS_CODE for a station."""

    ns_code = ns_code.upper()

    try:
        ns.check_params(ns_code)
    except commons.NSException as e:
        logger.error("error: %s", str(e))
        return

    view_model_instances = {
        "192": view_model.ViewModelNS_192_32_3_WebSocket,
        "256": view_model.ViewModelNS_256_51_4_WebSocket,
        "256h": view_model.ViewModelNS_256_51_4_WebSocket,  # reserved for future use
    }

    # start board
    board_client_instance = board_client.BoardClient()

    threading.Thread(
        target=board_client_instance.run,
        args=[
            view_model_instances[layout],
            data_updater.DataUpdaterNS,
            {
                "station_ns_code": ns_code,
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
