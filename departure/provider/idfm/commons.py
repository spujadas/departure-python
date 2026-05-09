import os


class IdfmException(Exception):
    pass


def check_env_vars():
    if not os.environ.get("IDFM_API_KEY"):
        raise IdfmException("IDFM_API_KEY environment variable not set")
