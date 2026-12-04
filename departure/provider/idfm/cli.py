import threading
import time
import logging

import click

from departure.board import board_client

from . import ui, idfm, commons, view_model, data_updater

ONE_DAY_IN_SECONDS = 60 * 60 * 24
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """
    Information and departures for Île-de-France Mobilités (FR).

    Requires the idfm.api_key setting (see departure --help), e.g. the
    IDFM_API_KEY environment variable (register at
    https://prim.iledefrance-mobilites.fr/).

    Stop IDs use the SIRI MonitoringRef format, e.g.
    STIF:StopArea:SP:474151:  Use the search command to find them.
    """


@click.command()
@click.argument("query_string")
def search(query_string):
    """Search for stops containing QUERY_STRING."""
    try:
        stops = idfm.search_stops(query_string)
    except commons.IdfmException as e:
        print(f"error: {str(e)}")
        return
    if not stops:
        print("No results.")
        return
    ui.list_stops(stops)


@click.command(name="next", short_help="Get next departures at a stop.")
@click.argument("monitoring_ref")
@click.option(
    "--line", "lines", multiple=True, metavar="LINE",
    help="Filter by line code (e.g. L, A, 304) or full STIF LineRef (e.g. STIF:Line::C01742:). Repeat for multiple.",
)
@click.option(
    "--mode", "modes", multiple=True,
    type=click.Choice(["bus", "metro", "tram", "rer", "rail"], case_sensitive=False),
    help="Filter by transport mode (repeat for multiple). 'rer' matches rail services.",
)
@click.option(
    "--direction", default=None, metavar="TEXT",
    help=(
        "Filter by destination direction: case-insensitive substring of the destination name. "
        "E.g. 'boissy' matches 'Boissy-Saint-Léger', 'lazare' matches 'Paris Saint-Lazare'. "
        "Run without --direction first to see available destinations."
    ),
)
def next_departures(monitoring_ref, lines, modes, direction):
    """
    Get next departures at MONITORING_REF.

    Use the search command to find the MONITORING_REF for a stop.

    With no filter all lines are shown with their line number. With a single
    --line the line column is omitted (it is implied by the filter). With
    multiple --line or any --mode the line column is shown.
    """
    try:
        departures = idfm.next_departures(
            monitoring_ref,
            line_refs=list(lines) or None,
            modes=list(modes) or None,
            direction=direction,
        )
    except commons.IdfmException as e:
        print(f"error: {str(e)}")
        return
    show_line = len(lines) != 1 or len(modes) > 0
    ui.list_departures(departures, show_line=show_line)


@click.command(
    name="board", short_help="Update a departure board with departures at a stop."
)
@click.argument("monitoring_ref")
@click.option(
    "--line", "lines", multiple=True, metavar="LINE",
    help="Filter by line code (e.g. L, A, 304) or full STIF LineRef (e.g. STIF:Line::C01742:). Repeat for multiple.",
)
@click.option(
    "--mode", "modes", multiple=True,
    type=click.Choice(["bus", "metro", "tram", "rer", "rail"], case_sensitive=False),
    help="Filter by transport mode (repeat for multiple). 'rer' matches rail services.",
)
@click.option(
    "--direction", default=None, metavar="TEXT",
    help="Filter by destination direction: case-insensitive substring of destination name (e.g. 'boissy', 'lazare').",
)
@click.option(
    "--layout",
    type=click.Choice(["192", "256", "256h"], case_sensitive=False),
    default="192",
    help="Board layout (default: 192).",
)
@click.option("--limit", "max_departures", type=int, default=None,
              help="Maximum number of departures to display.")
@click.option("--within-minutes", "within_minutes", type=int, default=None,
              help="Only show departures within this many minutes.")
def start_board(monitoring_ref, lines, modes, direction, layout, max_departures, within_minutes):
    """Update a departure board with departures at MONITORING_REF.

    Use the search command to find the MONITORING_REF for a stop.
    """

    view_model_instances = {
        "192": view_model.ViewModelIdfm_192_32_3_WebSocket,
        "256": view_model.ViewModelIdfm_256_51_4_WebSocket,
        "256h": view_model.ViewModelIdfm_256_51_4_WebSocket,
    }

    board_client_instance = board_client.BoardClient()

    threading.Thread(
        target=board_client_instance.run,
        args=[
            view_model_instances[layout],
            data_updater.DataUpdaterIdfm,
            {
                "monitoring_ref": monitoring_ref,
                "line_refs": list(lines) or None,
                "modes": list(modes) or None,
                "direction": direction,
                "max_departures": max_departures,
                "within_minutes": within_minutes,
            },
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
