import time
import threading
import logging

import departure.board.data_updater as data_updater
from departure.commons.log import log_function_stdout_to_debug
from . import view_model, ratp, ui, commons

logger = logging.getLogger(__name__)


class DataUpdaterRatp(data_updater.DataUpdater):
    def __init__(
        self,
        target_view_model: view_model.ViewModelRatp,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        monitoring_ref: str,
        line_ref: str = None,
    ):
        super().__init__(target_view_model, data_refresh_delay_in_s, end_event)
        self.monitoring_ref = monitoring_ref
        self.line_ref = line_ref
        self.previous_departures = None
        self.request_data = {"monitoring_ref": monitoring_ref}

    def update(self):
        update_start_time = time.monotonic()
        logger.info("data refresh started at %s", update_start_time)

        try:
            departures = ratp.next_departures(self.monitoring_ref, self.line_ref)
        except commons.RatpException as e:
            logger.warning("%s - monitoring_ref %s", str(e), self.monitoring_ref)
            return

        if departures is None:
            return

        log_function_stdout_to_debug(logger, ui.list_departures, departures)

        if departures == self.previous_departures:
            logger.info("no change - no update sent to board")
        else:
            self.view_model.update(
                {
                    "request": self.request_data,
                    "departures": departures,
                }
            )
            self.previous_departures = departures

        logger.info("data refresh duration %s", time.monotonic() - update_start_time)
