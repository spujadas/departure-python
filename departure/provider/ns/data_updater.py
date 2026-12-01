import time
import threading
import logging

import departure.board.data_updater as data_updater
from departure.commons.log import log_function_stdout_to_debug
from . import view_model, ns, ui, commons, data

logger = logging.getLogger(__name__)

# time zone of the operator's times
TIMEZONE = "Europe/Amsterdam"


class DataUpdaterNS(data_updater.DataUpdater):
    def __init__(
        self,
        target_view_model: view_model.ViewModelNS,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        station_ns_code: str,
        max_departures: int = None,
        within_minutes: int = None,
    ):
        super().__init__(target_view_model, data_refresh_delay_in_s, end_event,
                         max_departures=max_departures, within_minutes=within_minutes)
        self.station_ns_code = station_ns_code
        self.previous_trains = None
        self.request_data = {
            "station_ns_code": station_ns_code,
            "station_name": data.STATIONS_BY_NS_CODE[station_ns_code]["name_long"],
        }

    def update(self):
        update_start_time = time.monotonic()
        logger.info("data refresh started at %s", update_start_time)

        try:
            trains = ns.departures_with_schedule(self.station_ns_code)
        except commons.NSException as e:
            logger.warning("%s - station code %s", str(e), self.station_ns_code)
            return

        trains = self._filter_hhmm(trains, "planned_time", TIMEZONE, "actual_time")

        # debugging: capture list of services to string, then log
        log_function_stdout_to_debug(
            logger, ui.list_departures_with_schedule, trains, self.station_ns_code
        )

        # update board only if there were changes
        if trains == self.previous_trains:
            logger.info("no change - no update sent to board")
        else:
            self.view_model.update({"request": self.request_data, "trains": trains})
            self.previous_trains = trains

        logger.info("data refresh duration %s", time.monotonic() - update_start_time)
