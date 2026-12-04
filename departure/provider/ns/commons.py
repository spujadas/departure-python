from departure.commons import config


class NSException(Exception):
    pass


def check_settings():
    config.require("ns.api_key", NSException)
