import os


class TransilienException(Exception):
    pass


def check_env_vars():
    if not os.environ.get("IDFM_API_KEY"):
        raise TransilienException("IDFM_API_KEY environment variable not set")
