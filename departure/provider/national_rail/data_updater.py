import time
import threading
import logging

import departure.board.data_updater as data_updater
from departure.commons.log import log_function_stdout_to_debug
from . import national_rail, view_model, ui, data, commons

logger = logging.getLogger(__name__)

# time zone of the operator's times
TIMEZONE = "Europe/London"


class DataUpdaterNationalRail(data_updater.DataUpdater):
    def __init__(
        self,
        target_view_model: view_model.ViewModelNationalRail,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        station_id: str,
        max_departures: int = None,
        within_minutes: int = None,
    ):
        super().__init__(target_view_model, data_refresh_delay_in_s, end_event,
                         max_departures=max_departures, within_minutes=within_minutes)
        self.station_id = station_id
        self.previous_services = None
        self.request_data = {
            "station_id": station_id,
            "station_name": data.STATIONS[station_id],
        }

    def update(self):
        update_start_time = time.monotonic()
        logger.info("data refresh started at %s", update_start_time)

        try:
            services = national_rail.next_services(self.station_id)
            services = self._filter_hhmm(services, "std", TIMEZONE, "etd")

            # debugging: capture list of services to string, then log
            log_function_stdout_to_debug(logger, ui.list_services, services)

            # update board only if there were changes
            if services == self.previous_services:
                logger.info("no change - no update sent to board")
            else:
                self.view_model.update(
                    {"request": self.request_data, "services": services}
                )
                self.previous_services = services

        except commons.NationalRailException as e:
            logger.warning("data refresh failed: %s", e)

        logger.info("data refresh duration %s", time.monotonic() - update_start_time)
