import time
import threading
import logging

import departure.board.data_updater as data_updater
from departure.commons.log import log_function_stdout_to_debug
from . import view_model, transilien, ui, commons

logger = logging.getLogger(__name__)


class DataUpdaterTransilien(data_updater.DataUpdater):
    def __init__(
        self,
        target_view_model: view_model.ViewModelTransilien,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        station_id: str,
    ):
        super().__init__(target_view_model, data_refresh_delay_in_s, end_event)
        self.station_id = station_id
        self.previous_trains = None
        self.request_data = {"station_name": ""}

    def update(self):
        update_start_time = time.monotonic()
        logger.info("data refresh started at %s", update_start_time)

        try:
            trains, station_name = transilien.next_trains(self.station_id)
        except commons.TransilienException as e:
            logger.warning("%s - station_id %s", str(e), self.station_id)
            return

        if station_name and not self.request_data["station_name"]:
            self.request_data["station_name"] = station_name

        log_function_stdout_to_debug(logger, ui.list_trains, trains)

        if trains == self.previous_trains:
            logger.info("no change - no update sent to board")
        else:
            self.view_model.update(
                {
                    "request": self.request_data,
                    "trains": trains,
                }
            )
            self.previous_trains = trains

        logger.info("data refresh duration %s", time.monotonic() - update_start_time)
