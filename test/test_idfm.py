import asyncio
import datetime
import threading

import pytest
import requests
from fastapi import HTTPException

from departure.provider.idfm import api, commons, data_updater, idfm, server


class FakeResponse:
    def __init__(self, status_code=200, data=None):
        self.status_code = status_code
        self.data = data
        self.text = ""

    def json(self):
        if self.data is None:
            raise ValueError("not JSON")
        return self.data


@pytest.fixture(autouse=True)
def idfm_env(monkeypatch):
    monkeypatch.setenv("IDFM_API_KEY", "x")
    monkeypatch.setattr(idfm, "_line_info_cache", {})


def in_minutes(minutes):
    now = datetime.datetime.now(datetime.timezone.utc)
    return (now + datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def visit(line_ref="STIF:Line::C01742:", destination="Boissy-Saint-Léger"):
    return {
        "MonitoredVehicleJourney": {
            "LineRef": {"value": line_ref},
            "DestinationName": [{"value": destination}],
            "MonitoredCall": {
                "StopPointName": [{"value": "Nation"}],
                "ExpectedDepartureTime": in_minutes(10),
            },
        }
    }


def siri(*visits):
    delivery = {"MonitoredStopVisit": list(visits)}
    return {"Siri": {"ServiceDelivery": {"StopMonitoringDelivery": [delivery]}}}


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(504),
        FakeResponse(401),
        FakeResponse(200),
        FakeResponse(200, {}),
        FakeResponse(200, {"Siri": None}),
        requests.exceptions.ReadTimeout(),
        requests.exceptions.ConnectionError(),
    ],
)
def test_failures_are_not_empty_results(monkeypatch, response):
    def get(*args, **kwargs):
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(api.requests, "get", get)
    with pytest.raises(commons.IdfmException):
        idfm.next_departures("STIF:StopPoint:Q:1:")


def test_search_failure(monkeypatch):
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(504))
    with pytest.raises(commons.IdfmException):
        idfm.search_stops("nation")
    with pytest.raises(HTTPException) as e:
        asyncio.run(server.search_stops("nation"))
    assert e.value.status_code == 502


def test_data_updater_survives_errors(monkeypatch):
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(504))
    updater = data_updater.DataUpdaterIdfm(
        None, 15, threading.Event(), "STIF:StopPoint:Q:1:"
    )
    updater.update()  # no exception, and board (None) not updated


def test_failed_line_lookup(monkeypatch):
    lookups = []

    def line_by_id(line_id):
        lookups.append(line_id)
        if len(lookups) == 1:
            raise commons.IdfmException("IDFM API returned HTTP 504")
        mode = {"id": "commercial_mode:RapidTransit"}
        return {"lines": [{"code": "A", "commercial_mode": mode}]}

    monkeypatch.setattr(api, "stop_monitoring", lambda *a: siri(visit(), visit()))
    monkeypatch.setattr(api, "line_by_id", line_by_id)

    def codes():
        departures = idfm.next_departures("STIF:StopPoint:Q:1:")["departures"]
        return [d["line_code"] for d in departures]

    assert codes() == ["", ""]  # departures shown even so
    assert lookups == ["line:IDFM:C01742"]  # looked up only once
    assert codes() == ["A", "A"]  # failure wasn't remembered
    assert codes() == ["A", "A"]
    assert len(lookups) == 2


@pytest.mark.parametrize(
    "error, message",
    [
        ({"ErrorInformation": {"ErrorDescription": "unknown stop"}}, "unknown stop"),
        ({"ErrorInformation": {"ErrorText": "unknown id"}}, "unknown id"),
        ({}, None),
        ({"ErrorInformation": {}}, "returned an error"),
        ("?", "returned an error"),
    ],
)
def test_error_condition(monkeypatch, error, message):
    response = siri()
    delivery = response["Siri"]["ServiceDelivery"]["StopMonitoringDelivery"][0]
    delivery["ErrorCondition"] = error
    monkeypatch.setattr(api, "stop_monitoring", lambda *a: response)
    if message is None:
        assert idfm.next_departures("STIF:StopPoint:Q:1:")["departures"] == []
    else:
        with pytest.raises(commons.IdfmException, match=message):
            idfm.next_departures("STIF:StopPoint:Q:1:")


@pytest.mark.parametrize(
    "call, kept",
    [
        ({}, True),
        ({"ExpectedDepartureTime": in_minutes(-2)}, True),
        ({"ExpectedDepartureTime": in_minutes(-30)}, False),
        ({"ExpectedDepartureTime": in_minutes(-30), "VehicleAtStop": True}, True),
        # ends at stop
        ({"ExpectedDepartureTime": ""}, False),
        ({"DepartureBoardingActivity": "noBoarding"}, False),
        ({"DepartureBoardingActivity": "boarding"}, True),
        # no expected time: may be late
        ({"ExpectedDepartureTime": "", "AimedDepartureTime": in_minutes(-30)}, True),
    ],
)
def test_departures_that_can_be_boarded(monkeypatch, call, kept):
    value = visit()
    value["MonitoredVehicleJourney"]["MonitoredCall"].update(call)
    monkeypatch.setattr(api, "stop_monitoring", lambda *a: siri(value))
    monkeypatch.setattr(api, "line_by_id", lambda line_id: {})
    departures = idfm.next_departures("STIF:StopPoint:Q:1:")["departures"]
    assert len(departures) == (1 if kept else 0)


def test_monitoring_ref(monkeypatch):
    area = {"id": "stop_area:IDFM:474151", "name": "X", "lines": []}
    places = {"places": [{"embedded_type": "stop_area", "stop_area": area}]}
    monkeypatch.setattr(api, "places", lambda query: places)
    assert idfm.search_stops("x")[0]["monitoring_ref"] == "STIF:StopArea:SP:474151:"
    ref = idfm._navitia_id_to_monitoring_ref  # pylint: disable=protected-access
    assert ref("stop_point:IDFM:473921") == "STIF:StopPoint:Q:473921:"
