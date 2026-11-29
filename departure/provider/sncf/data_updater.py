import time
import threading
import logging

import departure.board.data_updater as data_updater
from departure.commons.log import log_function_stdout_to_debug
from . import view_model, sncf, ui, data, commons

logger = logging.getLogger(__name__)


class DataUpdaterSncf(data_updater.DataUpdater):
    def __init__(
        self,
        target_view_model: view_model.ViewModelSncf,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        stop_area_id: str,
        max_departures: int = None,
        within_minutes: int = None,
    ):
        super().__init__(target_view_model, data_refresh_delay_in_s, end_event,
                         max_departures=max_departures, within_minutes=within_minutes)
        self.stop_area_id = stop_area_id
        self.previous_trains = None
        self.request_data = {
            "stop_area_id": stop_area_id,
            "stop_area_name": data.stations()[stop_area_id]["nom"],
        }

    def update(self):
        update_start_time = time.monotonic()
        logger.info("data refresh started at %s", update_start_time)

        # filtered by provider rather than by _filter_hhmm, which would compare Paris
        # times with local time
        try:
            trains = sncf.next_trains(
                self.stop_area_id,
                max_trains=self.max_departures or sncf.DEFAULT_MAX_TRAINS,
                within_minutes=self.within_minutes,
            )
        except commons.SncfException as e:
            logger.warning("data refresh failed: %s", e)
            return

        # debugging: capture list of trains to string, then log
        log_function_stdout_to_debug(logger, ui.list_trains, trains)

        # update board only if there were changes
        if trains == self.previous_trains:
            logger.info("no change - no update sent to board")
        else:
            self.view_model.update({"request": self.request_data, "trains": trains})
            self.previous_trains = trains

        logger.info("data refresh duration %s", time.monotonic() - update_start_time)
