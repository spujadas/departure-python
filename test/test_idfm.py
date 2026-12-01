import asyncio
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


def visit(line_ref="STIF:Line::C01742:", destination="Boissy-Saint-Léger"):
    return {
        "MonitoredVehicleJourney": {
            "LineRef": {"value": line_ref},
            "DestinationName": [{"value": destination}],
            "MonitoredCall": {
                "StopPointName": [{"value": "Nation"}],
                "ExpectedDepartureTime": "2026-12-01T20:30:00.000Z",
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
