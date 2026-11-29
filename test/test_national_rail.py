import threading

import pytest
import requests
from zeep.exceptions import Fault

from departure.provider.national_rail import api, commons, data_updater


@pytest.mark.parametrize(
    "error", [requests.exceptions.ConnectTimeout(), Fault("invalid token")]
)
def test_request_errors(monkeypatch, error):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setenv("LDB_TOKEN", "x")
    monkeypatch.setattr(api, "Client", fail)

    with pytest.raises(commons.NationalRailException):
        api.get_departure_board_with_details("VIC")


def test_data_updater_survives_errors(monkeypatch):
    def fail(*args, **kwargs):
        raise commons.NationalRailException("failed")

    monkeypatch.setattr(data_updater.national_rail, "next_services", fail)
    updater = data_updater.DataUpdaterNationalRail(None, 15, threading.Event(), "VIC")
    updater.update()


def test_wsdl_uses_https():
    assert api.WSDL.startswith("https://")
