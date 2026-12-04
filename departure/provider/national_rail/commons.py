from departure.commons import config


class NationalRailException(Exception):
    pass


def check_settings():
    config.require("national_rail.token", NationalRailException)
