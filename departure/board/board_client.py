import threading
import os
import logging

import websockets.sync.client

from . import data_updater, view_model

logger = logging.getLogger(__name__)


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
        ws_url = f"ws://{host}:{port}/board"
        logger.info("connecting to %s", ws_url)

        with websockets.sync.client.connect(ws_url) as ws:
            target_view_model = view_model_class(ws)

            data_updater_thread = data_updater_class(
                target_view_model=target_view_model,
                data_refresh_delay_in_s=15,
                end_event=end_event,
                **data_updater_extra_arguments,
            )

            data_updater_thread.start()
            self.running = True

            while self.running:
                end_event.wait(0.5)

            logger.info("stopping")
            end_event.set()
            data_updater_thread.join()
            target_view_model.update(None)
