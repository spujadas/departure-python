import datetime
import logging
import threading
import time

import departure.board.data_updater as data_updater
from departure.commons.log import log_function_stdout_to_debug
from . import commons, flights, ui, view_model

logger = logging.getLogger(__name__)

# if there's no data for longer than this, flights are no longer displayed
MAX_DATA_AGE_IN_S = 60


class DataUpdaterFlights(data_updater.DataUpdater):
    def __init__(
        self,
        target_view_model: view_model.ViewModelFlights,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        lat: float,
        lon: float,
        radius_km: float = flights.DEFAULT_RADIUS_IN_KM,
        min_altitude_ft: float = None,
        max_altitude_ft: float = None,
        max_departures: int = None,
        units: str = "aviation",
    ):
        super().__init__(
            target_view_model,
            data_refresh_delay_in_s,
            end_event,
            max_departures=max_departures,
        )
        self.params = {
            "lat": lat,
            "lon": lon,
            "radius_km": radius_km,
            "min_altitude_ft": min_altitude_ft,
            "max_altitude_ft": max_altitude_ft,
            "max_flights": max_departures,
        }
        self.units = units
        self.previous_data = None
        self.last_success = None

    def update(self):
        update_start_time = time.monotonic()
        logger.info("data refresh started at %s", update_start_time)

        try:
            nearest = flights.nearest(**self.params)
            self.last_success = time.monotonic()
            available = True
        except commons.FlightsException as e:
            logger.warning("data refresh failed: %s", e)
            if (
                self.last_success is not None
                and time.monotonic() - self.last_success <= MAX_DATA_AGE_IN_S
            ):
                return
            nearest, available = [], False

        # debugging: capture list of flights to string, then log
        log_function_stdout_to_debug(logger, ui.list_flights, nearest, self.units)

        data = {
            "flights": nearest,
            "units": self.units,
            "available": available,
            "radius_km": self.params["radius_km"],
            # displayed if there are no flights
            "clock": None if nearest else datetime.datetime.now().strftime("%H:%M"),
        }

        # update board only if there were changes
        if data == self.previous_data:
            logger.info("no change - no update sent to board")
        else:
            self.view_model.update(data)
            self.previous_data = data

        logger.info("data refresh duration %s", time.monotonic() - update_start_time)
