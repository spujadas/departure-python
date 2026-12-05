# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
pip install -e .          # install in editable mode
pytest                    # run all tests
pytest test/test_board.py # run a single test file
black departure/          # format
pylint departure/         # lint
departure --help          # CLI entry point (after install)
```

## Architecture

### Data flow

Each provider follows the same pipeline:

```
Provider API  →  DataUpdater (thread)  →  ViewModel.update(data)
                                              ↓
                                     ViewModelContents.next_content(data)
                                       → pixel lists per board section
                                              ↓
                                     ViewModelRenderer.send_message(ws)
                                       → msgpack → WebSocket → Go board server
```

`BoardClient.run()` (`board/board_client.py`) wires these together: it opens the WebSocket, instantiates the `ViewModel` with the connection, starts the `DataUpdater` thread with a 15-second refresh loop, and keeps running until `self.running = False`.

### Key abstractions

**`DataUpdater`** (`board/data_updater.py`) — abstract `threading.Thread`. Subclasses implement `update()` which fetches fresh API data and calls `self.view_model.update(data)`. Called every `data_refresh_delay_in_s` seconds; skips board update if data is unchanged. Base class accepts `max_departures` and `within_minutes` kwargs and provides `_filter_hhmm(items, time_key, timezone, expected_key)` to slice the departure list after fetch (using the expected time if there is one). TfL uses `time_to_station` (seconds) so filters inline instead of using `_filter_hhmm`; IDFM wraps its nested `{"departures": [...]}` dict before filtering.

**`ViewModel`** (`board/view_model.py`) — container holding a `ViewModelContents` (pixel layout logic) and a `ViewModelRenderer` (wire transport). A concrete `ViewModel.update(data)` calls `contents.next_content(data)` then passes resulting pixel lists to `renderer.send_message()`.

**`ViewModelWebSocket`** (`board/view_model.py`) — the active renderer. Builds `messages.BoardSectionsUpdateRequest` objects and sends them as msgpack over the WebSocket.

**`messages.py`** (`board/messages.py`) — Python-side wire types mirroring the Go `messages` package. Field names must match exactly (msgpack serialisation). Includes `encode()` / `decode_response()` and pixel buffer helpers `pixels_to_bytes` / `bytes_to_pixels`.

**`BoardUpdater_192_32_3_Rows_From_Messages`** (`board/board_updater.py`) — used by the Python board servers (pygame/SDL2) receiving msgpack updates.

**`BoardText`** / `contents.py` — renders text to pixel lists using BDF bitmap fonts. Tabs are column positions with `l`/`r` alignment. Pixel format: list of `(x, y, (r, g, b))` tuples. Fonts ship in `board/fonts/`: mainly `10pt_condensed.bdf` (192-wide boards) and `12pt_condensed.bdf` (256-wide boards); TfL uses `10pt_regular.bdf`.

**`Movement`** (`board/movement.py`) — animation state machine used by Python board servers. `NoMovement`, `StaticContent`, `ScrollingContent` can be chained into `MovementCycle`. The Go server has its own equivalent; `messages.build_movement()` converts wire `Movement` objects to these Python types.

### Provider structure

Each provider under `departure/provider/<name>/` contains:

| File | Role |
|---|---|
| `api.py` / `<name>.py` | API calls, data fetching |
| `data.py` | Static data (station lists, etc.) |
| `data_updater.py` | `DataUpdater` subclass |
| `view_model.py` | `ViewModelContents` + concrete `ViewModel` classes for each board layout |
| `cli.py` | Click commands: `search`, `next`, `board` |
| `server.py` | FastAPI `APIRouter` (search, next, start-client endpoints) |
| `ui.py` | Terminal display helpers used by CLI |

Board layout variants follow the naming convention `ViewModel<Provider>_<width>_<height>_<rows>_WebSocket`, e.g. `ViewModelNationalRail_192_32_3_WebSocket`.

**TfL** — the station lists in `data/*.json` are bundled (regenerated from the API if deleted). London Overground is six separate lines. Directions are inferred from the destination (`termini` in `data.py`), then from the platform name, then from the API's `direction` field, which may be empty. `inbound` is *eastbound* on the Elizabeth line.

**SNCF** needs no API key. It merges two [transport.data.gouv.fr](https://transport.data.gouv.fr/datasets/horaires-sncf) feeds: the GTFS timetable, imported by `data.py` into a local SQLite database (conditional download, checked hourly), and GTFS-RT trip updates, decoded and cached for 60 s by `realtime.py` (`gtfs-realtime-bindings`). If real-time data is down, the timetable is used alone. Filtering is done in `sncf.py` rather than by `_filter_hhmm`.

**Flights** (`flights`) has no departures: it's the aircraft nearest to a location, without any key. `locations.py` turns an airport code, a place (Nominatim) or coordinates into a location; `api.py` gets positions from adsb.fi (adsb.lol, limited per day, if it fails); `routes.py` gets routes from adsbdb and hexdb.io, which are often wrong, so they're compared, checked against the aircraft's position, and only kept in memory (terms of use). Follow the usage policies in the docstrings: no search as you type, at most 1 Nominatim request per second. Only the 192×32 layout. The arrows aren't in the fonts (Latin-1 only): they're added by `view_model.py`.

### Web server

`departure-web` (FastAPI, `web/api_server.py`) exposes active providers under `/national-rail`, `/ns`, `/idfm`, `/sncf`, `/tfl-tube`, `/flights`. All share a single `BoardClient` instance on the app. The `web.static_webroot` setting activates static file serving for the Vue front-end.

**Disabling a provider:** add its id (e.g. `'sncf'`) to `DISABLED_PROVIDERS` near the top of `api_server.py`. The set controls which routers are registered and is exposed at `GET /providers` so the Vue front-end hides the operator automatically. Remove from the set to re-enable; no other files need changing.

A FastAPI `lifespan` handler sets `board_client.running = False` on shutdown so the DataUpdater thread exits cleanly on Ctrl-C.

### Transport

Wire format is WebSocket + MessagePack throughout. `board/messages.py` + `ViewModelWebSocket` are the only transport path. The specification is `PROTOCOL.md` in `departure-board-server-go`. The gRPC + protobuf layer has been removed.

### Settings

`commons/config.py` is the single place where settings are read: use `config.get("section.key")` (or `config.require`), never `os.environ`. Priority: command line option > environment variable (empty = not set) > configuration file (TOML, `departure.toml.template`) > default. The file: `--config`, else `DEPARTURE_CONFIG`, else `departure.toml` in `%APPDATA%\departure` or `~/.config/departure`. Relative paths in it are relative to the file.

`config.options(command)` adds `--config` and the options of the settings of `departure`, `departure-web` or `departure-server` (`Setting.commands`); `config.apply_options(kwargs)` applies them by copying them to the environment variables, so they reach the `--web-reload` subprocess of uvicorn and libraries reading the environment. `departure-server` applies its options before importing the back ends (`early_options`), since pysdl2 reads `PYSDL2_DLL_PATH` on import. Tests use an empty configuration file (`test/conftest.py`). To add a setting: an entry in `SETTINGS`, the template, `docs/index.md`.

| Setting | Variable | Effect |
|---|---|---|
| `board.server` | `DEPARTURE_BOARD_SERVER` | Board server host (default `127.0.0.1`) |
| `board.port` | `DEPARTURE_BOARD_PORT` | Board server port (default `50051`) |
| `tfl.app_key` | `TFL_APP_KEY` | TfL API key |
| `national_rail.token` | `LDB_TOKEN` | National Rail API token |
| `idfm.api_key` | `IDFM_API_KEY` | Île-de-France Mobilités (PRIM) API key |
| `ns.api_key` | `NS_API_KEY` | NS (Dutch railways) API key |
| `flights.location` | `DEPARTURE_FLIGHTS_LOCATION` | Default location for flights |
| `flights.nominatim_url` | `DEPARTURE_NOMINATIM_URL` | Nominatim server used to find places (default: the public one) |
| `sncf.cache_dir` | `DEPARTURE_CACHE_DIR` | Where the SNCF timetable database is stored (default `~/.cache/departure`) |
| `web.static_webroot` | `DEPARTURE_STATIC_WEBROOT` | Path to Vue build output for static serving |
| `web.reload` | `UVICORN_RELOAD` | uvicorn reload: development only (in production, it leaves a process holding port 8000 if the console is closed) |
| `log.level` | `DEPARTURE_LOG_LEVEL` | Logging level of the `departure` logger (default `INFO`; `DEBUG` also logs the departures at each refresh). Set by `commons/log.init_logging()`, called once options are applied |
| `server.sdl2_dll_path` | `PYSDL2_DLL_PATH` | `departure-server`, SDL2 back ends: directory of `SDL2.dll` |
