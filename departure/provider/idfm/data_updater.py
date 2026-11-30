import time
import threading
import logging

import departure.board.data_updater as data_updater
from departure.commons.log import log_function_stdout_to_debug
from . import view_model, idfm, ui, commons

logger = logging.getLogger(__name__)

# time zone of the operator's times
TIMEZONE = "Europe/Paris"


class DataUpdaterIdfm(data_updater.DataUpdater):
    def __init__(
        self,
        target_view_model: view_model.ViewModelIdfm,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        monitoring_ref: str,
        line_refs: list = None,
        modes: list = None,
        direction: str = None,
        max_departures: int = None,
        within_minutes: int = None,
    ):
        super().__init__(target_view_model, data_refresh_delay_in_s, end_event,
                         max_departures=max_departures, within_minutes=within_minutes)
        self.monitoring_ref = monitoring_ref
        self.line_refs = line_refs
        self.modes = modes
        self.direction = direction
        self.previous_departures = None

    def update(self):
        update_start_time = time.monotonic()
        logger.info("data refresh started at %s", update_start_time)

        try:
            departures = idfm.next_departures(
                self.monitoring_ref,
                line_refs=self.line_refs,
                modes=self.modes,
                direction=self.direction,
            )
        except commons.IdfmException as e:
            logger.warning("%s - monitoring_ref %s", str(e), self.monitoring_ref)
            return

        if departures is None:
            return

        dep_list = self._filter_hhmm(departures.get("departures", []), "time", TIMEZONE)
        departures = {**departures, "departures": dep_list}

        log_function_stdout_to_debug(logger, ui.list_departures, departures)

        if departures == self.previous_departures:
            logger.info("no change - no update sent to board")
        else:
            self.view_model.update(departures)
            self.previous_departures = departures

        logger.info("data refresh duration %s", time.monotonic() - update_start_time)
