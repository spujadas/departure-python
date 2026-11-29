"""
Real-time SNCF data: GTFS-RT trip updates, cached between requests.

In this feed, trip updates list all the calls of a trip, and departure times include
the delay.
"""

import logging
import threading
import time

from google.protobuf.message import DecodeError
from google.transit import gtfs_realtime_pb2

from . import api, commons, data

logger = logging.getLogger(__name__)

REFRESH_INTERVAL_IN_S = 60
MAX_AGE_IN_S = 10 * 60

_lock = threading.Lock()
_cache = {"trips": {}, "fetched": 0.0, "attempted": 0.0}

TRIP = gtfs_realtime_pb2.TripDescriptor
CALL = gtfs_realtime_pb2.TripUpdate.StopTimeUpdate


def parse(content: bytes):
    """Return trips, keyed by (trip_id, service date)."""
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(content)

    trips = {}
    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue
        update = entity.trip_update
        relationship = update.trip.schedule_relationship

        calls = []
        for stop in update.stop_time_update:
            station_id, mode = data.parse_stop_id(stop.stop_id)
            # terminus has no departure
            departs = stop.HasField("departure")
            event = stop.departure if departs else stop.arrival
            calls.append(
                {
                    "station_id": station_id,
                    "mode": mode,
                    "time": event.time,
                    "base_time": event.time - event.delay,
                    "departs": departs,
                    "skipped": relationship == TRIP.CANCELED
                    or stop.schedule_relationship == CALL.SKIPPED,
                }
            )

        trips[update.trip.trip_id, update.trip.start_date] = {
            "added": relationship == TRIP.ADDED,
            "calls": calls,
        }

    return trips


def trip_updates():
    """Return current trip updates (none if real-time data is unavailable)."""
    with _lock:
        now = time.time()
        if now - _cache["attempted"] >= REFRESH_INTERVAL_IN_S:
            _cache["attempted"] = now
            try:
                _cache["trips"] = parse(api.trip_updates())
                _cache["fetched"] = now
            except (commons.SncfException, DecodeError) as e:
                logger.warning("no new SNCF real-time data: %s", e)
                if now - _cache["fetched"] > MAX_AGE_IN_S:
                    _cache["trips"] = {}

        return _cache["trips"]
