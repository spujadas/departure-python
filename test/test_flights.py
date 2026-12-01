import threading

import pytest
import requests

from departure.provider.flights import (
    api,
    commons,
    data_updater,
    flights,
    geo,
    locations,
    routes,
    server,
    units,
    view_model,
)

# pylint: disable=protected-access,redefined-outer-name

PARIS = (48.86, 2.35)
CDG = {"iata": "CDG", "icao": "LFPG", "lat": 49.0097, "lon": 2.5478}
BOD = {"iata": "BOD", "icao": "LFBD", "lat": 44.8283, "lon": -0.7156}
MAD = {"iata": "MAD", "icao": "LEMD", "lat": 40.4719, "lon": -3.5626}
FRA = {"iata": "FRA", "icao": "EDDF", "lat": 50.0333, "lon": 8.5706}
AMS = {"iata": "AMS", "icao": "EHAM", "lat": 52.3086, "lon": 4.7639}
ORY = {"iata": "ORY", "icao": "LFPO", "lat": 48.7231, "lon": 2.3594}


class FakeResponse:
    def __init__(self, data=None, status_code=200):
        self.data = data
        self.status_code = status_code

    def json(self):
        if self.data is None:
            raise ValueError("not JSON")
        return self.data

    def raise_for_status(self):
        if self.status_code != 200:
            raise requests.exceptions.HTTPError()


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    def no_network(*args, **kwargs):
        raise AssertionError("request sent")

    monkeypatch.setattr(requests, "get", no_network)
    monkeypatch.setattr(api, "_adsb_fi_paused_until", 0.0)
    monkeypatch.setattr(api, "_adsb_lol_day", None)
    monkeypatch.setattr(locations, "_last_request", None)
    monkeypatch.delenv("DEPARTURE_FLIGHTS_LOCATION", raising=False)
    monkeypatch.delenv("DEPARTURE_NOMINATIM_URL", raising=False)
    routes.clear_caches()
    locations.clear_caches()
    flights.clear_callsigns()


@pytest.fixture
def no_routes(monkeypatch):
    for name in ("adsbdb_route", "hexdb_route", "adsbdb_airline"):
        monkeypatch.setattr(api, name, lambda code: None)


def aircraft(**kwargs):
    result = {
        "hex": "39bdb2",
        "flight": "AFR7442 ",
        "r": "F-HPNS",
        "t": "A320",
        "alt_baro": 11050,
        "gs": 279.4,
        "baro_rate": 1280,
        "squawk": "1000",
        "category": "A3",
        "lat": 48.87,
        "lon": 2.35,
        "seen_pos": 0.2,
    }
    result.update(kwargs)
    return {k: v for k, v in result.items() if v is not None}


def use_aircraft(monkeypatch, *values):
    monkeypatch.setattr(api, "aircraft_near", lambda *args: list(values))


# geometry


def test_geo():
    assert geo.distance_km(*PARIS, 51.5074, -0.1278) == pytest.approx(343, abs=3)
    assert geo.compass_point(geo.bearing(0, 0, 1, 0)) == "N"
    assert geo.compass_point(geo.bearing(0, 0, 0, -1)) == "W"
    assert geo.compass_point(359) == "N"


def test_units():
    assert units.altitude(11050) == "11000 ft"
    assert units.altitude(1000, "metric") == "300 m"
    assert units.altitude(None) == ""
    assert units.speed(279.4) == "280 kt"
    assert units.speed(100, "metric") == "190 km/h"
    assert units.distance(4.24) == "4.2 km"
    assert units.distance(9.97) == "10 km"


# positions


@pytest.mark.parametrize(
    "values, kept",
    [
        ({}, True),
        ({"alt_baro": "ground"}, False),
        ({"category": "C2"}, False),
        ({"category": None}, True),
        ({"seen_pos": 40}, False),
        ({"lat": None}, False),
        ({"lat": 49.0}, True),
        ({"lat": 49.2}, False),  # too far
        ({"flight": None}, True),
        ({"alt_baro": None}, True),
    ],
)
def test_selection(monkeypatch, no_routes, values, kept):
    use_aircraft(monkeypatch, aircraft(**values))
    assert len(flights.nearest(*PARIS)) == (1 if kept else 0)


def test_nearest_first(monkeypatch, no_routes):
    use_aircraft(
        monkeypatch,
        aircraft(flight="FAR1", lat=48.95),
        aircraft(flight="NEAR1", lat=48.865),
        aircraft(flight="MID1", lat=48.90),
    )
    result = flights.nearest(*PARIS, max_flights=2)
    assert [f["callsign"] for f in result] == ["NEAR1", "MID1"]


def test_altitude_filters(monkeypatch, no_routes):
    values = [aircraft(alt_baro=a) for a in (-125, 5000, 36000)] + [
        aircraft(alt_baro=None)
    ]
    use_aircraft(monkeypatch, *values)

    def altitudes(**kwargs):
        return sorted(f["altitude_ft"] for f in flights.nearest(*PARIS, **kwargs))

    assert altitudes(min_altitude_ft=1000) == [5000, 36000]
    assert altitudes(max_altitude_ft=10000) == [0, 5000]
    assert altitudes(min_altitude_ft=1000, max_altitude_ft=10000) == [5000]
    assert len(flights.nearest(*PARIS)) == 4


def test_labels(monkeypatch, no_routes):
    airline = {"name": "Air France", "iata": "AF"}
    monkeypatch.setattr(api, "adsbdb_airline", lambda code: airline)

    def label(**kwargs):
        flights.clear_callsigns()
        use_aircraft(monkeypatch, aircraft(**kwargs))
        return flights.nearest(*PARIS)[0]["label"]

    assert label() == "AF7442"
    assert label(flight="AFR75ZT") == "AFR75ZT"
    assert label(flight="FGABC") == "FGABC"
    assert label(flight="   ") == "F-HPNS"
    assert label(flight=None, r=None) == "39BDB2"


def test_missing_callsign(monkeypatch, no_routes):
    def nearest(**kwargs):
        use_aircraft(monkeypatch, aircraft(**kwargs))
        return flights.nearest(*PARIS)[0]

    assert nearest(flight=None)["label"] == "F-HPNS"
    assert nearest(flight=None)["is_tail_number"]
    assert nearest()["callsign"] == "AFR7442"
    assert not nearest()["is_tail_number"]
    # remembered
    assert nearest(flight=None)["callsign"] == "AFR7442"
    assert not nearest(flight=" ")["is_tail_number"]
    # not for another aircraft
    assert nearest(flight=None, hex="000001", r="F-GABC")["label"] == "F-GABC"
    # registration entered as callsign
    assert nearest(flight="FHPNS")["is_tail_number"]
    # forgotten after a while
    nearest()
    later = flights.time.monotonic() + flights.CALLSIGN_TTL_IN_S + 1
    monkeypatch.setattr(flights.time, "monotonic", lambda: later)
    assert nearest(flight=None)["label"] == "F-HPNS"


def test_remembered_callsigns_are_limited(monkeypatch, no_routes):
    monkeypatch.setattr(flights, "MAX_CALLSIGNS", 3)
    use_aircraft(monkeypatch, *[aircraft(hex=str(i)) for i in range(10)])
    flights.nearest(*PARIS)
    assert list(flights._callsigns) == ["7", "8", "9"]


def test_radius():
    for radius in (0, -1, 401, float("nan")):
        with pytest.raises(commons.FlightsException):
            flights.nearest(*PARIS, radius_km=radius)


# sources of positions


def test_location_is_rounded(monkeypatch):
    urls = []

    def get(url, **kwargs):
        urls.append(url)
        return FakeResponse({"ac": []})

    monkeypatch.setattr(requests, "get", get)
    assert api.aircraft_near(48.858370, 2.294481, 15) == []
    assert urls == ["https://opendata.adsb.fi/api/v3/lat/48.86/lon/2.29/dist/9"]


def test_fallback(monkeypatch):
    hosts = []

    def get(url, **kwargs):
        hosts.append(url.split("/")[2])
        if "adsb.fi" in url:
            return FakeResponse(status_code=429)
        return FakeResponse({"ac": [aircraft()]})

    monkeypatch.setattr(requests, "get", get)
    assert len(api.aircraft_near(*PARIS, 15)) == 1
    assert len(api.aircraft_near(*PARIS, 15)) == 1
    # adsb.fi left alone after failure
    assert hosts == ["opendata.adsb.fi", "api.adsb.lol", "api.adsb.lol"]


def test_fallback_daily_limit(monkeypatch):
    def get(url, **kwargs):
        if "adsb.fi" in url:
            raise requests.exceptions.ConnectionError()
        return FakeResponse({"ac": []})

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(api, "ADSB_LOL_MAX_REQUESTS_PER_DAY", 2)
    api.aircraft_near(*PARIS, 15)
    api.aircraft_near(*PARIS, 15)
    with pytest.raises(commons.FlightsException, match="daily limit"):
        api.aircraft_near(*PARIS, 15)


@pytest.mark.parametrize(
    "response", [FakeResponse(), FakeResponse({}), FakeResponse([]), FakeResponse({}, 404)]
)
def test_bad_responses(monkeypatch, response):
    monkeypatch.setattr(requests, "get", lambda *a, **k: response)
    with pytest.raises(commons.FlightsException):
        api.aircraft_near(*PARIS, 15)


def test_error_has_no_location(monkeypatch):
    def get(url, **kwargs):
        raise requests.exceptions.ConnectionError(url)

    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(commons.FlightsException) as e:
        api.aircraft_near(*PARIS, 15)
    assert "48.86" not in str(e.value)


# routes


def set_routes(monkeypatch, adsbdb, hexdb):
    monkeypatch.setattr(api, "adsbdb_route", lambda callsign: adsbdb)
    monkeypatch.setattr(api, "hexdb_route", lambda callsign: hexdb)


def route(*args):
    result = routes.route("AFR7442", *args)
    return result and (
        result["origin"]["iata"],
        result["destination"]["iata"],
        result["certain"],
    )


@pytest.mark.parametrize(
    "adsbdb, hexdb, expected",
    [
        ([CDG, BOD], [CDG, BOD], ("CDG", "BOD", True)),
        ([CDG, BOD], None, ("CDG", "BOD", True)),
        (None, [CDG, BOD], ("CDG", "BOD", True)),
        ([CDG, BOD], [CDG, MAD], ("CDG", "BOD", False)),  # disagree
        ([MAD, FRA], [CDG, BOD], ("MAD", "FRA", False)),  # both plausible from here
        (None, None, None),
    ],
)
def test_routes(monkeypatch, adsbdb, hexdb, expected):
    set_routes(monkeypatch, adsbdb, hexdb)
    assert route(48.9, 2.4, 11000) == expected


def test_implausible_routes(monkeypatch):
    # near Amsterdam, and low
    set_routes(monkeypatch, [MAD, FRA], [MAD, FRA])
    assert route(52.3, 4.7, 1750) is None
    set_routes(monkeypatch, [MAD, FRA], [MAD, AMS])
    routes.clear_caches()
    assert route(52.3, 4.7, 1750) == ("MAD", "AMS", False)


def test_low_far_from_airports(monkeypatch):
    # on the way, but not where it would be low
    set_routes(monkeypatch, [CDG, BOD], None)
    assert route(47.0, 0.9, 30000) == ("CDG", "BOD", True)
    assert route(47.0, 0.9, 2000) is None
    assert route(47.0, 0.9, None) == ("CDG", "BOD", True)


def test_route_with_stop(monkeypatch):
    set_routes(monkeypatch, [MAD, ORY, AMS], None)
    assert route(51.0, 3.8, 30000) == ("ORY", "AMS", True)
    assert route(44.0, -1.0, 30000) == ("MAD", "ORY", True)


def test_route_cache(monkeypatch):
    calls = []

    def fail(callsign):
        calls.append(callsign)
        raise commons.FlightsException("HTTP 500")

    monkeypatch.setattr(api, "adsbdb_route", fail)
    monkeypatch.setattr(api, "hexdb_route", lambda callsign: [CDG, BOD])
    assert route(48.9, 2.4, 11000) == ("CDG", "BOD", True)
    assert route(48.9, 2.4, 11000) == ("CDG", "BOD", True)
    assert calls == ["AFR7442"]


def test_no_lookup_for_registrations():
    # would send a request, i.e. fail
    routes.prefetch(["FGABC", "N123AB", "", "../X"])
    assert routes.route("FGABC", *PARIS, 2000) is None
    assert routes.airline("FGABC") is None


def test_route_formats(monkeypatch):
    def airport(code):
        return {
            "iata_code": code,
            "icao_code": "X" + code,
            "latitude": 1.5,
            "longitude": 2,
        }

    flightroute = {
        "origin": airport("AAA"),
        "midpoint": airport("BBB"),
        "destination": airport("CCC"),
    }
    response = FakeResponse({"response": {"flightroute": flightroute}})
    monkeypatch.setattr(requests, "get", lambda *a, **k: response)
    assert [a["iata"] for a in api.adsbdb_route("X")] == ["AAA", "BBB", "CCC"]
    response.data = {"response": "unknown callsign"}
    assert api.adsbdb_route("X") is None
    response.status_code = 404
    assert api.adsbdb_route("X") is None
    assert api.hexdb_route("X") is None


# locations


def set_airport(monkeypatch, known):
    monkeypatch.setattr(api, "hexdb_airport", known.get)


def test_coordinates():
    assert locations.resolve("48.86,2.35") == {
        "name": "48.86,2.35",
        "lat": 48.86,
        "lon": 2.35,
    }
    assert locations.resolve(" -33.94, 151.17 ")["lat"] == -33.94
    for location in ("95,2", "48,181", "nan,2"):
        with pytest.raises(commons.FlightsException):
            locations.resolve(location)


def test_no_location():
    with pytest.raises(commons.FlightsException):
        locations.resolve()


def test_location_variable(monkeypatch):
    monkeypatch.setenv("DEPARTURE_FLIGHTS_LOCATION", "1.5,2.5")
    assert locations.resolve()["lat"] == 1.5
    assert locations.resolve("3,4")["lat"] == 3


def test_airport_or_place(monkeypatch):
    airport = {"name": "Pauk Airport (PAU)", "lat": 21.4, "lon": 94.5}
    place = {"name": "Pau, France", "lat": 43.3, "lon": -0.4}
    set_airport(monkeypatch, {"PAU": airport})
    monkeypatch.setattr(locations, "_request_places", lambda query: [place])
    assert locations.resolve("PAU") == airport
    assert locations.resolve("Pau") == place
    assert locations.resolve("LYON") == place  # not an airport code


def test_places(monkeypatch):
    requested, sleeps = [], []

    def get(url, params, headers, timeout):
        requested.append((url, params["q"], headers["User-Agent"]))
        if params["q"] == "nowhere":
            return FakeResponse([])
        return FakeResponse([{"display_name": "X", "lat": "1.5", "lon": "2.5"}])

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(locations.time, "sleep", sleeps.append)
    expected = [{"name": "X", "lat": 1.5, "lon": 2.5}]
    assert locations.search("Montmartre, Paris") == expected
    assert locations.search("montmartre,  Paris ") == expected  # cached
    assert len(requested) == 1 and not sleeps
    with pytest.raises(commons.FlightsException, match="not found"):
        locations.resolve("nowhere")
    assert len(requested) == 2
    assert sleeps[0] == pytest.approx(locations.MIN_DELAY_IN_S, abs=0.5)

    monkeypatch.setenv("DEPARTURE_NOMINATIM_URL", "http://localhost:8080/")
    locations.search("elsewhere")
    assert requested[0][0] == "https://nominatim.openstreetmap.org/search"
    assert requested[-1][0] == "http://localhost:8080/search"
    assert all(user_agent.startswith("departure/") for _, _, user_agent in requested)


def test_place_search_failure(monkeypatch):
    monkeypatch.setattr(locations.time, "sleep", lambda s: None)
    for response in (FakeResponse(status_code=403), FakeResponse(), FakeResponse([{}])):
        monkeypatch.setattr(requests, "get", lambda *a, r=response, **k: r)
        with pytest.raises(commons.FlightsException):
            locations.search("Montmartre")


# board


def flight(**kwargs):
    result = {
        "label": "AF7442",
        "airline": "Air France",
        "type": "A320",
        "altitude_ft": 11050,
        "trend": 1,
        "speed_kt": 279,
        "distance_km": 4.2,
        "direction": "NE",
        "emergency": False,
        "is_tail_number": False,
        "route": {"origin": CDG, "destination": BOD, "certain": True},
    }
    result.update(kwargs)
    return result


def board_data(*values, **kwargs):
    result = {
        "flights": list(values),
        "units": "aviation",
        "available": True,
        "radius_km": 30,
        "clock": "21:34",
    }
    result.update(kwargs)
    return result


@pytest.fixture(scope="module")
def board_contents():
    return view_model.ViewModelContentsFlights_192_32_3()


@pytest.mark.parametrize("others", [0, 1, 2, 5])
def test_board(board_contents, others):
    data = board_data(flight(), *[flight() for _ in range(others)])
    updates = board_contents.next_content(data)
    assert [u.index for u in updates] == [0, 1, 2]
    for update in updates:
        assert all(0 <= x < 192 for x, _, _ in update.pixels)
    assert updates[2].animation == ("scroll_v" if others > 1 else "static")
    if others > 1:
        assert updates[2].size == (192, 11 * others)


def test_board_odd_texts(board_contents):
    long = flight(
        label="WWWWWWWWWW",
        airline="Łódź Airlines 航空 with a very long name, longer than the board",
        type="WWWWWWWW",
        altitude_ft=None,
        speed_kt=None,
        distance_km=399,
        direction="SW",
        route={"origin": CDG, "destination": BOD, "certain": False},
    )
    for system in units.SYSTEMS:
        data = board_data(
            long,
            flight(altitude_ft=45000, speed_kt=600, distance_km=399, trend=-1),
            long,
            flight(route=None, type=""),
            units=system,
        )
        for update in board_contents.next_content(data):
            assert all(0 <= x < 192 for x, _, _ in update.pixels)


def test_board_tail_number(board_contents):
    def colours(**kwargs):
        data = board_data(flight(route=None, type="", **kwargs))
        return {c for _, _, c in board_contents.next_content(data)[0].pixels}

    assert colours() == {(255, 204, 0)}
    assert colours(is_tail_number=True) == {(0, 160, 255)}
    assert colours(is_tail_number=True, emergency=True) == {(255, 0, 0)}


def test_cut_words(board_contents):
    text = "KLM Royal Dutch Airlines"
    for width, expected in (
        (500, text),
        (54, "KLM Royal"),
        (45, "KLM Royal"),
        (30, "KLM"),
        (0, ""),
    ):
        assert board_contents._cut_words(text, width) == expected
    assert board_contents._cut_words("WWWWWW", 12) == "WW"


def test_board_no_flights(board_contents):
    updates = board_contents.next_content(board_data())
    assert updates[0].pixels and not updates[1].pixels and updates[2].pixels
    other = board_contents.next_content(board_data(radius_km=12.5))
    assert other[0].pixels != updates[0].pixels
    updates = board_contents.next_content(board_data(available=False))
    assert {c for _, _, c in updates[0].pixels} == {(255, 0, 0)}
    assert updates[2].pixels
    assert not any(u.pixels for u in board_contents.next_content(None))


def test_arrows(board_contents):
    def top_row(character):
        pixels, _ = board_contents.details_text.monochrome_text_pixels(character)
        first = min(y for _, y, _ in pixels)
        return sorted(x for x, y, _ in pixels if y == first)

    assert top_row(view_model.ARROW_UP) == [2]  # point of arrow
    assert top_row(view_model.ARROW_DOWN) == [2]
    up, _ = board_contents.details_text.monochrome_text_pixels(view_model.ARROW_UP)
    down, _ = board_contents.details_text.monochrome_text_pixels(view_model.ARROW_DOWN)
    assert len(up) == len(down) and sorted(up) != sorted(down)
    # widest row is near the top for up, near the bottom for down
    middle = sum(y for _, y, _ in up) / len(up)
    assert middle < sum(y for _, y, _ in down) / len(down)


def test_data_updater(monkeypatch):
    class FakeViewModel:
        def __init__(self):
            self.updates = []

        def update(self, data):
            self.updates.append(data)

    target = FakeViewModel()
    updater = data_updater.DataUpdaterFlights(
        target, 15, threading.Event(), lat=48.86, lon=2.35
    )

    def fail(**kwargs):
        raise commons.FlightsException("down")

    monkeypatch.setattr(flights, "nearest", lambda **kwargs: [flight(type="A320")])
    updater.update()
    updater.update()  # no change
    assert len(target.updates) == 1 and target.updates[0]["flights"]

    monkeypatch.setattr(flights, "nearest", fail)
    updater.update()  # flights still displayed for a while
    assert len(target.updates) == 1
    updater.last_success -= 120
    updater.update()
    assert target.updates[-1]["flights"] == []
    assert not target.updates[-1]["available"]


def test_web_api(monkeypatch):
    queries = []

    def search(query):
        queries.append(query)
        return [{"name": "X", "lat": 1.5, "lon": 2.5}]

    monkeypatch.setattr(locations, "search", search)
    monkeypatch.setattr(flights, "nearest", lambda *args: [])
    paths = [route.path for route in server.router.routes]
    assert "/search/{query:path}" in paths  # names may contain slashes
    assert server.search("a/b")[0]["name"] == "X"
    assert server.nearest("X") == {"status": "OK", "response": []}
    monkeypatch.setattr(locations, "search", lambda query: [])
    assert server.nearest("X")["status"] == "error"
