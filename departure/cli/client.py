import click

from departure.commons import config
from departure.commons.log import init_logging
from departure.provider.flights import cli as flights
from departure.provider.ns import cli as ns
from departure.provider.national_rail import cli as national_rail
from departure.provider.idfm import cli as idfm
from departure.provider.sncf import cli as sncf
from departure.provider.tfl_tube import cli as tfl_tube

# initialise logging
init_logging()


# CLI entry point
@click.group()
@config.options(config.DEPARTURE)
def entry_point(**kwargs):
    """
    Get station information and departures from public transport operators, and update
    a departure board with departure information for a station.

    Settings (keys, board server...): options before COMMAND, else environment
    variables, else the configuration file.
    """
    config.apply_options(kwargs)


# add commands
entry_point.add_command(tfl_tube.cli, name="lu")
entry_point.add_command(ns.cli, name="ns")
entry_point.add_command(national_rail.cli, name="national-rail")
entry_point.add_command(idfm.cli, name="idfm")
entry_point.add_command(sncf.cli, name="sncf")
entry_point.add_command(flights.cli, name="flights")


if __name__ == "__main__":
    entry_point()
