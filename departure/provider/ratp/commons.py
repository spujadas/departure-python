import os


class RatpException(Exception):
    pass


def check_env_vars():
    if not os.environ.get("IDFM_API_KEY"):
        raise RatpException("IDFM_API_KEY environment variable not set")
