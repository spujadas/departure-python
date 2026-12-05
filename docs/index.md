![Departure](images/departure.png)

This is the documentation for the Python Departure package.



## Prerequisites

Register for the transport operators you want to get information from (registration is free for all the listed transport operators at the time of writing):

- London Underground (TfL Tube) – Register for a Transport for London (TfL) Unified API application key at https://api-portal.tfl.gov.uk/, and you will receive an application key by email.
- National Rail – Get a token for the National Rail Enquiries OpenLDBWS web service (see https://www.nationalrail.co.uk/developers/).
- Nederlandse Spoorwegen – Sign up on the NS API portal at https://apiportal.ns.nl/, register for the Ns-App product (https://apiportal.ns.nl/products), and retrieve your API key from your profile page.
- Île-de-France Mobilités (IDFM) – Sign up on the PRIM portal at https://prim.iledefrance-mobilites.fr/, and generate an API key.
- Flights – No registration required.
- SNCF – No registration required (uses [open data](https://transport.data.gouv.fr/datasets/horaires-sncf) from transport.data.gouv.fr).



Install Python 3.11 or greater.

(Optional, recommended) create a Python virtual environment.



## Installation

Install Python package.


```
$ pip install departure
```

  

## Usage

There are three command line interface tools:

- `departure`, the main CLI, to get station information and departures from public transport operators, and update a virtual or physical departure board with departure information for a station,
- `departure-web`, to run the API web server, optionally with a web front end.
- `departure-server`, to run a Python departure board server, which can receive and display departure information that it has received from the `departure` CLI or the `departure-web` web server.



### Settings

`departure`, `departure-web` and `departure-server` read their settings (API keys, board server...) from, highest priority first:

1. command line options, e.g. `departure --board-server 192.168.1.2 sncf board 87391003` (options of `departure` go before the operator),
2. environment variables,
3. a configuration file.

The configuration file is the one given with `--config`, else the one in the `DEPARTURE_CONFIG` environment variable, else `departure.toml` in `%APPDATA%\departure` (Windows) or `~/.config/departure` (Linux, macOS), if there is one. To create it, copy `departure.toml.template` from the repository, and fill in what you need: each setting is explained there.

| Setting in the file | Environment variable | Option | Use |
|---|---|---|---|
| `tfl.app_key` | `TFL_APP_KEY` | `--tfl-app-key` | London Underground (TfL Tube): your TfL Unified API application key |
| `national_rail.token` | `LDB_TOKEN` | `--national-rail-token` | National Rail: your National Rail token |
| `ns.api_key` | `NS_API_KEY` | `--ns-api-key` | Nederlandse Spoorwegen: your NS API key |
| `idfm.api_key` | `IDFM_API_KEY` | `--idfm-api-key` | Île-de-France Mobilités (IDFM): your PRIM API key |
| `sncf.cache_dir` | `DEPARTURE_CACHE_DIR` | `--sncf-cache-dir` | SNCF (no key needed): where the timetable is stored, `~/.cache/departure` by default |
| `flights.location` | `DEPARTURE_FLIGHTS_LOCATION` | `--flights-location` | Flights (no key needed): default location (see below) |
| `flights.nominatim_url` | `DEPARTURE_NOMINATIM_URL` | `--flights-nominatim-url` | Flights: Nominatim server used to find places, the public one by default |
| `board.server` | `DEPARTURE_BOARD_SERVER` | `--board-server` | Hostname or IP address of the board server, `127.0.0.1` by default |
| `board.port` | `DEPARTURE_BOARD_PORT` | `--board-port` | Port of the board server, 50051 by default |
| `web.static_webroot` | `DEPARTURE_STATIC_WEBROOT` | `--web-static-webroot` | `departure-web`: front end to serve (see *Web front end*) |
| `web.reload` | `UVICORN_RELOAD` | `--web-reload` / `--no-web-reload` | `departure-web`: restart when the code changes (see *Web API server*) |
| `log.level` | `DEPARTURE_LOG_LEVEL` | `--log-level` | Logging level in the console: `DEBUG` (also lists the departures or flights at each refresh), `INFO` by default, `WARNING`, `ERROR` or `CRITICAL` |
| `server.sdl2_dll_path` | `PYSDL2_DLL_PATH` | `--server-sdl2-dll-path` | `departure-server`, SDL2 back ends: directory of `SDL2.dll`, if SDL2 isn't installed |

To set an environment variable with the name `SOME_VAR` and the value `some_value`:

- Windows: open a Command Prompt, and enter `set SOME_VAR=some_value`. The environment variable will be remembered as long as the Command Prompt is open.
- Linux: open a console, and enter `export SOME_VAR=some_value`. The environment variable will be remembered in the current shell as long as it remains open.

An empty environment variable counts as not set.



### Main CLI

*Make sure you have set the settings you need as described above.*

To get started, display the main CLI's help page.

```
$ departure
```

![departure CLI](images/departure-cli.svg)



The following command searches for SNCF (FR) stations containing "Paris".

```
$ departure sncf search paris
```

![departure sncf search paris](images/departure-sncf-search-paris.svg)



The following command shows the next departures at Den Haag Centraal (NL).

```
$ departure ns next gvc
```

![departure ns next gvc](images/departure-ns-next-gvc.svg)



The following command shows the next Westbound departures on Central Line at Oxford Circus.

```
$ departure lu next ce oxc w
```

![departure lu next ce oxc w](images/departure-lu-next.svg)



The following command updates a departure board with SNCF (FR) departures at Paris Montparnasse.

```
$ departure sncf board 87391003
```

The following command updates a departure board with the flights near Orly airport (FR). The location can be an airport code (in capitals), the name of a place, or a latitude and longitude, e.g. `48.86,2.35`.

```
$ departure flights board ORY
```

The `departure <operator> board` commands require a running departure board server – see *Departure board server* below.



### Web API server

*Make sure you have set the settings you need as described above.*

To start the Departure web API server:

```
$ departure-web
```

The server will run on port 8000, e.g. if installed locally browse to http://localhost:8000.

`web.reload` (`--web-reload`) is for development: the server restarts when the code of `departure` changes. Leave it off in production: with reload, the server runs in a second process, which keeps running (and keeps port 8000) if the console is closed instead of stopped with Ctrl+C.



The OpenAPI documentation can be found at `/docs`, e.g. http://localhost:8000/docs.

![Departure OpenAPI documentation page](images/departure-web-fastapi-doc.png)



Here is a sample cURL command to update a board, in this case with departure information for Montparnasse SNCF station (FR):

```
$ curl -X POST http://localhost:8000/sncf/start-client -d "{\"stop_area_id\": \"87391003\"}"
```



Alternatively, you can use a REST GUI client, such as [Insomnia](https://insomnia.rest/) (shown below) or [Postman](https://www.postman.com/).

![Using Insomnia as a client for Departure's web API](images/insomnia-departure-lu.gif)



#### Web front end

To use the Departure web front end:

- Download a release of the front-end from the Releases page of the [Departure front end](https://github.com/spujadas/departure-front-end) repository, and extract it to any directory.
- Set `web.static_webroot` in the configuration file (or the `DEPARTURE_STATIC_WEBROOT` environment variable, or the `--web-static-webroot` option) to the directory you have just extracted the Departure front end to.
- Start the web API server (`departure-web`, see previous section).
- Browse to the server on port 8000, e.g. http://localhost:8000.

![Departure web front end - SNCF Montparnasse](images/departure-web-sncf-montparnasse.gif)



### Departure board server

The [Go board server](https://github.com/spujadas/departure-board-server-go) is the main board server: it drives an LED matrix connected to a Raspberry Pi, or a virtual board in a terminal.

![Virtual departure board - SNCF (FR) - Paris Montparnasse](images/departure-server-sncf-paris-montparnasse.gif)



Alternatively, to run a Python board server, install one or several [Python back ends](https://github.com/spujadas/departure-board-servers-python).

Run the following command to list the available back ends.

```
$ departure-server
```

![departure-server CLI](images/departure-server.svg)



## About

Written by [Sébastien Pujadas](https://pujadas.net/), released under the [MIT license](https://github.com/spujadas/departure-python/blob/master/LICENSE), with additional provisions as per below.

All product names, logos, and brands are property of their respective owners. All company, product and service names used in this project are for identification purposes only. Use of these names, logos, and brands does not imply endorsement.

The London Underground (TfL Tube) engine is powered by TfL Open Data. Contains OS data © Crown copyright and database rights 2016' and Geomni UK Map data © and database rights [2019].

The National Rail engine is powered by [National Rail Enquiries](https://www.nationalrail.co.uk/). The built-in list of National Rail station codes was derived from https://www.nationalrail.co.uk/stations_destinations/48541.aspx.

The built-in list of Nederlandse Spoorwegen station codes was retrieved from [Rijden de Treinen](https://www.rijdendetreinen.nl/over/open-data).

The IDFM engine uses the open data published by [Île-de-France Mobilités](https://prim.iledefrance-mobilites.fr/).

The SNCF engine uses the [Réseau SNCF TGV, Intercités et TER](https://transport.data.gouv.fr/datasets/horaires-sncf) dataset published on transport.data.gouv.fr, which is released under the [ODbL (Open Database License)](https://opendatacommons.org/licenses/odbl/).

The flight engine uses aircraft positions from [adsb.fi](https://adsb.fi/) (for personal, non-commercial use), or from [adsb.lol](https://www.adsb.lol/) ([ODbL](https://opendatacommons.org/licenses/odbl/)) if it's down; routes and airlines from [adsbdb](https://www.adsbdb.com/) and [hexdb.io](https://hexdb.io/) (free for personal use that isn't public-facing); and locations of places © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), found using Nominatim ([usage policy](https://operations.osmfoundation.org/policies/nominatim/)). The flight route data in adsbdb is the work of David Taylor, Edinburgh and Jim Mason, Glasgow, and may not be copied, published, or incorporated into other databases without the explicit permission of David J Taylor, Edinburgh.
