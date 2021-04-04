"""
CLI for Transilien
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
    Information and departures for National Rail (UK).

    Note - Your Transilen API user and password must be assigned to the TRANSILIEN_USER
    and TRANSILIEN_PASSWORD environment variables.
    """


@click.command()
@click.argument("query_string")
def search(query_string):
    """Search for stations containing QUERY_STRING."""
    stations = transilien.stations_by_string(query_string)
    ui.list_stations(stations)


@click.command(name="next")
@click.argument("station_id")
def next_trains(station_id):
    """
    Get next trains at station STATION_ID.

    Use search to find the STATION_ID for a station.
    """

    try:
        trains = transilien.next_trains(station_id)
    except commons.TransilienException as e:
        print(f"error: {str(e)}")
        return

    ui.list_trains(trains)


@click.command(name="board")
@click.argument("station_id")
@click.option("--layout", type=click.Choice(['192', '256', '256h'], case_sensitive=False), default='192',
    help='Board layout (default: 192). Valid values are 192 (192x32, 3 rows), 256 (256x64, 4 equal-size rows), 256h (256x64, 3 equal-size rows + 1 high row).')
def start_board(station_id, layout):
    """
    Update a departure board with trains at station STATION_ID.

    Use search to find the STATION_ID for a station.
    """

    view_model_instances = {
        '192': view_model.ViewModelTransilien_192_32_3_ProtocolBuffers,
        '256': view_model.ViewModelTransilien_256_51_4_ProtocolBuffers,
        '256h': view_model.ViewModelTransilien_256_51_4_ProtocolBuffers,  # reserved for future use
    }

    try:
        transilien.check_params(station_id)
    except commons.TransilienException as e:
        print(f"error: {str(e)}")
        return

    # start board
    board_client_instance = board_client.BoardClient()

    threading.Thread(
        target=board_client_instance.run,
        args=[
            view_model_instances[layout],
            data_updater.DataUpdaterTransilien,
            {
                "station_id": station_id,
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
cli.add_command(next_trains)
cli.add_command(start_board)

if __name__ == "__main__":
    cli()
