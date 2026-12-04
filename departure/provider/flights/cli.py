"""
CLI for flights near a location
"""

import logging
import threading
import time

import click

from departure.board import board_client

from . import commons, data_updater, flights, locations, ui, units, view_model

ONE_DAY_IN_SECONDS = 60 * 60 * 24
logger = logging.getLogger(__name__)

# so that negative latitudes aren't taken for options
LOCATION_CONTEXT = {"ignore_unknown_options": True}

FILTER_OPTIONS = [
    click.option(
        "--radius",
        "radius_km",
        type=float,
        default=flights.DEFAULT_RADIUS_IN_KM,
        show_default=True,
        help="Maximum distance, in km.",
    ),
    click.option(
        "--min-altitude",
        "min_altitude_ft",
        type=float,
        help="Ignore flights below this altitude, in feet.",
    ),
    click.option(
        "--max-altitude",
        "max_altitude_ft",
        type=float,
        help="Ignore flights above this altitude, in feet.",
    ),
    click.option(
        "--limit",
        "max_flights",
        type=click.IntRange(min=1),
        default=flights.DEFAULT_MAX_FLIGHTS,
        show_default=True,
        help="Maximum number of flights.",
    ),
    click.option(
        "--units",
        "system",
        type=click.Choice(units.SYSTEMS),
        default=units.SYSTEMS[0],
        show_default=True,
        help="aviation (feet and knots), or metric.",
    ),
]


def filter_options(function):
    for option in reversed(FILTER_OPTIONS):
        function = option(function)
    return function


@click.group()
def cli():
    """
    Flights near a location.

    LOCATION is an airport code in capitals (e.g. ORY or LFPO), the name of a place
    (e.g. "Montmartre, Paris"), or latitude,longitude (e.g. 48.86,2.35). Default: the
    flights.location setting (see departure --help).

    No key needed. Positions from adsb.fi (https://adsb.fi/), or adsb.lol if it's
    down; routes from adsbdb and hexdb.io. For personal use.

    Places © OpenStreetMap contributors, found using Nominatim, see its usage policy:
    https://operations.osmfoundation.org/policies/nominatim/
    """


@click.command(context_settings=LOCATION_CONTEXT)
@click.argument("location")
def search(location):
    """Search for LOCATION (the other commands use the first result)."""
    try:
        results = locations.search(location)
    except commons.FlightsException as e:
        print(f"error: {str(e)}")
        return
    if not results:
        print("No results.")
        return
    ui.list_locations(results)


@click.command(name="next", context_settings=LOCATION_CONTEXT)
@click.argument("location", required=False)
@filter_options
def nearest(location, radius_km, min_altitude_ft, max_altitude_ft, max_flights, system):
    """Get flights near LOCATION, nearest first.

    A question mark after a route means that sources disagree."""
    try:
        place = locations.resolve(location)
        print(f"Near {place['name']}:\n")
        result = flights.nearest(
            place["lat"],
            place["lon"],
            radius_km,
            min_altitude_ft,
            max_altitude_ft,
            max_flights,
        )
    except commons.FlightsException as e:
        print(f"error: {str(e)}")
        return
    if not result:
        print(ui.no_planes_text(radius_km))
        return
    ui.list_flights(result, system)
    ui.list_credits()


@click.command(name="board", context_settings=LOCATION_CONTEXT)
@click.argument("location", required=False)
@filter_options
def start_board(
    location, radius_km, min_altitude_ft, max_altitude_ft, max_flights, system
):
    """Update a departure board (192x32) with flights near LOCATION.

    The nearest flight is on the first two rows, the others scroll on the third one. Tail
    numbers (no known flight) are in blue."""
    try:
        place = locations.resolve(location)
        flights.check_params(place["lat"], place["lon"], radius_km)
    except commons.FlightsException as e:
        print(f"error: {str(e)}")
        return
    print(f"Near {place['name']}")

    board_client_instance = board_client.BoardClient()

    threading.Thread(
        target=board_client_instance.run,
        args=[
            view_model.ViewModelFlights_192_32_3_WebSocket,
            data_updater.DataUpdaterFlights,
            {
                "lat": place["lat"],
                "lon": place["lon"],
                "radius_km": radius_km,
                "min_altitude_ft": min_altitude_ft,
                "max_altitude_ft": max_altitude_ft,
                "max_departures": max_flights,
                "units": system,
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
cli.add_command(nearest)
cli.add_command(start_board)

if __name__ == "__main__":
    cli()
