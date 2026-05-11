import time
import threading
import logging

import departure.board.data_updater as data_updater
from departure.commons.log import log_function_stdout_to_debug
from . import view_model, tfl_tube, ui, data

logger = logging.getLogger(__name__)


class DataUpdaterTflTube(data_updater.DataUpdater):
    def __init__(
        self,
        target_view_model: view_model.ViewModelTflTube,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        line_id: str,
        station_id: str,
        direction: str,
        max_departures: int = None,
        within_minutes: int = None,
    ):
        super().__init__(target_view_model, data_refresh_delay_in_s, end_event,
                         max_departures=max_departures, within_minutes=within_minutes)
        self.line_id = line_id
        self.station_id = station_id
        self.direction = direction
        self.previous_trains = None
        self.request_data = {
            "line_id": line_id,
            "line_name": data.lines[line_id]["name"],
            "station_id": station_id,
            "station_name": data.STATIONS[station_id]["name"],
            "direction": direction,
        }

    def update(self):
        update_start_time = time.monotonic()
        logger.info("data refresh started at %s", update_start_time)

        trains = tfl_tube.next_trains(self.line_id, self.station_id, self.direction)
        if self.within_minutes is not None:
            trains = {k: v for k, v in trains.items()
                      if v.get("time_to_station", 0) <= self.within_minutes * 60}
        if self.max_departures is not None:
            trains = dict(list(trains.items())[:self.max_departures])

        # debugging: capture list of trains to string, then log
        log_function_stdout_to_debug(logger, ui.list_trains_single_station, trains)

        # update board only if there were changes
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
