import logging

import requests

from departure.commons import config

logger = logging.getLogger(__name__)


def board_server_url() -> str:
    departure_board_host = config.get("board.server")
    port = config.get("board.port")
    return f"http://{departure_board_host}:{port}"


def is_board_server_up() -> dict:
    url = board_server_url()

    try:
        response = requests.get(f"{url}/health")
    except Exception as e:  # pylint: disable=broad-except
        return {"status": "OK", "server_up": False}

    if response.status_code == 200:
        return {"status": "OK", "server_up": True}

    return {"status": "error", "message": response.status_code}
