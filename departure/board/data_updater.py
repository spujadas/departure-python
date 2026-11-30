import time
import threading
import logging
from datetime import datetime

import pytz

import departure.board.view_model as view_model

logger = logging.getLogger(__name__)


def _hhmm_to_min(time_str: str) -> int:
    return int(time_str[:2]) * 60 + int(time_str[3:5])


class DataUpdater(threading.Thread):
    def __init__(
        self,
        target_view_model: view_model.ViewModel,
        data_refresh_delay_in_s: int,
        end_event: threading.Event,
        max_departures: int = None,
        within_minutes: int = None,
    ):
        super().__init__()
        self.view_model = target_view_model
        self.data_refresh_delay_in_s = data_refresh_delay_in_s
        self.end_event = end_event
        self.max_departures = max_departures
        self.within_minutes = within_minutes

    def _filter_hhmm(self, items: list, time_key: str, timezone: str) -> list:
        """Filter a list of dicts by HH:MM time field, then apply max_departures slice.

        The times are in the operator's time zone (e.g. "Europe/London"), which may
        not be the computer's.
        """
        if self.within_minutes is not None:
            now = datetime.now(pytz.timezone(timezone))
            now_min = now.hour * 60 + now.minute
            cutoff_min = now_min + self.within_minutes
            result = []
            for item in items:
                try:
                    dep_min = _hhmm_to_min(item.get(time_key, ""))
                    adjusted = dep_min if dep_min >= now_min else dep_min + 1440
                    if adjusted <= cutoff_min:
                        result.append(item)
                except (ValueError, IndexError, TypeError):
                    result.append(item)
            items = result
        if self.max_departures is not None:
            items = items[: self.max_departures]
        return items

    def run(self):
        while not self.end_event.is_set():
            loop_start_time = time.monotonic()
            next_loop_start_time = loop_start_time + self.data_refresh_delay_in_s

            self.update()

            if next_loop_start_time > time.monotonic():
                self.end_event.wait(next_loop_start_time - time.monotonic())
            else:
                logger.warning("exceeded data update refresh delay")

        logger.info("data updater stopped running")

    def update(self):
        raise NotImplementedError()
