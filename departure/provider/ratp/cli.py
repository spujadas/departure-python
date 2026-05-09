"""
CLI for RATP / Île-de-France Mobilités (IDFM PRIM API)
"""

import threading
import time
import logging

import click

from departure.board import board_client

from . import ui, ratp, view_model, data_updater

ONE_DAY_IN_SECONDS = 60 * 60 * 24
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """
    Information and departures for RATP / Île-de-France Mobilités (FR).

    Requires IDFM_API_KEY environment variable (register at
    https://prim.iledefrance-mobilites.fr/).

    Stop IDs use the SIRI MonitoringRef format, e.g.
    STIF:StopPoint:Q:41003:  Use the search command to find them.
    """


@click.command()
@click.argument("query_string")
def search(query_string):
    """Search for stops containing QUERY_STRING."""
    stops = ratp.search_stops(query_string)
    if not stops:
        print("No results.")
        return
    ui.list_stops(stops)


@click.command(name="next", short_help="Get next departures at a stop.")
@click.argument("monitoring_ref")
@click.option("--line", default=None, help="Filter by STIF LineRef, e.g. STIF:Line::C01742:")
def next_departures(monitoring_ref, line):
    """
    Get next departures at MONITORING_REF.

    Use the search command to find the MONITORING_REF for a stop.
    """
    departures = ratp.next_departures(monitoring_ref, line)
    ui.list_departures(departures)


@click.command(
    name="board", short_help="Update a departure board with departures at a stop."
)
@click.argument("monitoring_ref")
@click.option("--line", default=None, help="Filter by STIF LineRef, e.g. STIF:Line::C01742:")
@click.option(
    "--layout",
    type=click.Choice(["192", "256", "256h"], case_sensitive=False),
    default="192",
    help="Board layout (default: 192).",
)
def start_board(monitoring_ref, line, layout):
    """Update a departure board with departures at MONITORING_REF.

    Use the search command to find the MONITORING_REF for a stop.
    """

    view_model_instances = {
        "192": view_model.ViewModelRatp_192_32_3_WebSocket,
        "256": view_model.ViewModelRatp_256_51_4_WebSocket,
        "256h": view_model.ViewModelRatp_256_51_4_WebSocket,  # reserved for future use
    }

    board_client_instance = board_client.BoardClient()

    threading.Thread(
        target=board_client_instance.run,
        args=[
            view_model_instances[layout],
            data_updater.DataUpdaterRatp,
            {"monitoring_ref": monitoring_ref, "line_ref": line},
        ],
    ).start()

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
