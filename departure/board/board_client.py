import threading
import os
import logging
import time

import websockets.sync.client
from websockets.protocol import State

from . import data_updater, view_model

logger = logging.getLogger(__name__)

RETRY_DELAY_IN_S = 15


class ReconnectingConnection:
    """WebSocket connection to the board that reconnects when it drops.

    Exposes the `send`/`recv` subset of `ClientConnection` used by the view
    models. A send that fails on a dead connection reconnects and retries once;
    if the board is still unreachable the error propagates, and the next send
    tries to reconnect again.
    """

    def __init__(self, url: str):
        self.url = url
        self._ws = None

    def connect(self):
        logger.info("connecting to %s", self.url)
        self._ws = websockets.sync.client.connect(self.url)

    def _drop(self):
        if self._ws is not None:
            try:
                self._ws.close()
            except Exception:  # pylint: disable=broad-except
                pass
            self._ws = None

    def send(self, data) -> None:
        if self._ws is None:
            self.connect()
            logger.info("reconnected to board")
        try:
            self._ws.send(data)
        except Exception as e:  # pylint: disable=broad-except
            logger.warning("board connection lost (%s), reconnecting", e)
            self._drop()
            self.connect()
            logger.info("reconnected to board")
            self._ws.send(data)

    def recv(self):
        try:
            return self._ws.recv()
        except Exception:
            self._drop()
            raise

    def is_open(self) -> bool:
        """False if the connection was closed, e.g. by keepalive pings timing out."""
        return self._ws is not None and self._ws.protocol.state is State.OPEN

    def close(self) -> None:
        self._drop()


class BoardClient:
    def __init__(self):
        self.running = False
        self.label = None

    def run(
        self,
        view_model_class: view_model.ViewModel,
        data_updater_class: data_updater.DataUpdater,
        data_updater_extra_arguments: dict,
    ) -> None:

        end_event = threading.Event()

        host = os.environ.get("DEPARTURE_BOARD_SERVER", "127.0.0.1")
        port = os.environ.get("DEPARTURE_BOARD_PORT", "50051")
        ws = ReconnectingConnection(f"ws://{host}:{port}/board")
        ws.connect()  # fail fast if the board can't be reached on startup

        try:
            target_view_model = view_model_class(ws)

            data_updater_thread = data_updater_class(
                target_view_model=target_view_model,
                data_refresh_delay_in_s=15,
                end_event=end_event,
                **data_updater_extra_arguments,
            )

            data_updater_thread.start()
            self.running = True

            renderer = target_view_model.view_model_renderer
            next_retry = time.monotonic() + RETRY_DELAY_IN_S
            while self.running:
                end_event.wait(0.5)
                if time.monotonic() >= next_retry:
                    # the data may not change for a while: don't wait for it to
                    # put the board back after a lost connection
                    renderer.resend_if_failed()  # also if the connection was closed
                    next_retry = time.monotonic() + RETRY_DELAY_IN_S

            logger.info("stopping")
            end_event.set()
            data_updater_thread.join()
            target_view_model.update(None)
        finally:
            ws.close()
