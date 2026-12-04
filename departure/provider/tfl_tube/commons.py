from departure.commons import config


class TflTubeException(Exception):
    pass


def check_settings():
    config.require("tfl.app_key", TflTubeException)
