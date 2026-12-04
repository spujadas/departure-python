from departure.commons import config


class IdfmException(Exception):
    pass


def check_settings():
    config.require("idfm.api_key", IdfmException)
