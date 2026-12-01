# departure CLI cheat sheet

## Installation

```bash
pip install -e .
departure --help
```

## Environment variables


| Variable                 | Provider            | Where to get it                                                                           |
| ------------------------ | ------------------- | ----------------------------------------------------------------------------------------- |
| `TFL_APP_KEY`            | TfL Tube            | [api.tfl.gov.uk](https://api.tfl.gov.uk)                                                  |
| `LDB_TOKEN`              | National Rail       | registration page no longer available (existing tokens still work)                        |
| `NS_API_KEY`             | NS (Netherlands)    | [apiportal.ns.nl](https://apiportal.ns.nl)                                                |
| `DEPARTURE_CACHE_DIR`    | SNCF (France)       | optional: where to store the timetable (default: `~/.cache/departure`); no API key needed |
| `IDFM_API_KEY`           | IDFM (Paris region) | [prim.iledefrance-mobilites.fr](https://prim.iledefrance-mobilites.fr)                    |
| `DEPARTURE_BOARD_SERVER` | board client        | host of the Go board server (default: `127.0.0.1`)                                        |
| `DEPARTURE_BOARD_PORT`   | board client        | port of the Go board server (default: `50051`)                                            |


## General pattern

Every provider exposes the same three subcommands:

```
departure <provider> search <query>            # find station IDs
departure <provider> next   <id> [options]     # print next departures
departure <provider> board  <id> [options]     # drive the LED board (Ctrl-C to stop)
```

### `board` options (all providers)


| Option               | Default   | Description                          |
| -------------------- | --------- | ------------------------------------ |
| `--layout 192`       | `192`     | 192×32 px, 3 rows                    |
| `--layout 256`       |           | 256×64 px, 4 equal rows              |
| `--layout 256h`      |           | 256×64 px, 3 equal rows + 1 high row |
| `--limit N`          | unlimited | show at most N departures            |
| `--within-minutes N` | unlimited | hide departures beyond N minutes     |


---

## TfL Tube — `lu`

**ID format:** line ID + station ID + direction  
**Short forms accepted:** use the line initial, last 3 chars of station ID, and direction initial.

### Line short forms


| Short | Full line ID       |
| ----- | ------------------ |
| `b`   | `bakerloo`         |
| `ce`  | `central`          |
| `ci`  | `circle`           |
| `d`   | `district`         |
| `h`   | `hammersmith-city` |
| `j`   | `jubilee`          |
| `m`   | `metropolitan`     |
| `n`   | `northern`         |
| `p`   | `piccadilly`       |
| `v`   | `victoria`         |
| `w`   | `waterloo-city`    |

No short forms: `elizabeth`, and the London Overground lines (`liberty`, `lioness`, `mildmay`, `suffragette`, `weaver`, `windrush`).


### Direction short forms


| Short | Full       |
| ----- | ---------- |
| `n`   | Northbound |
| `s`   | Southbound |
| `e`   | Eastbound  |
| `w`   | Westbound  |
| `i`   | Inner Rail |
| `o`   | Outer Rail |

London Overground directions are `inbound` and `outbound` (no short forms).


### Station IDs

Full form: `940GZZLU` + 3-letter code (e.g. `940GZZLUOXC`).  
Short form: the 3-letter suffix alone (e.g. `oxc`).  
Other stations (Elizabeth line, London Overground) only have a full form (e.g. `910GGNRSBRY`).

### Commands

```bash
departure lu search "oxford"           # find station IDs
departure lu lines                     # list all lines and valid directions
departure lu next  <line> <station> <dir>
departure lu board <line> <station> <dir> [--layout 192] [--limit N] [--within-minutes N]

# examples (short form)
departure lu next  ce oxc w            # Central line, Oxford Circus, Westbound
departure lu board j wst n             # Jubilee, Westminster, Northbound
```

---

## National Rail — `national-rail`

**ID format:** 3-letter CRS code (uppercase), e.g. `VIC`, `KGX`, `MAN`.

```bash
departure national-rail search "victoria"
departure national-rail next  VIC
departure national-rail board VIC [--layout 192] [--limit N] [--within-minutes N]
```

---

## NS (Nederlandse Spoorwegen) — `ns`

**ID format:** NS station code (uppercase), e.g. `GVC` (Den Haag Centraal), `ASD` (Amsterdam Centraal).

```bash
departure ns search "amsterdam"
departure ns next  GVC [--full]        # --full shows timetable for all trains
departure ns board GVC [--layout 192] [--limit N] [--within-minutes N]
```

---

## IDFM (Île-de-France Mobilités) — `idfm`

**ID format:** SIRI MonitoringRef, e.g. `STIF:StopPoint:Q:474151:` (Châtelet–Les Halles). Use `search` to find it.

### Extra filters for `next` and `board`


| Option             | Example              | Description                                                                |
| ------------------ | -------------------- | -------------------------------------------------------------------------- |
| `--line CODE`      | `--line A`           | filter by line code (`A`, `L`, `304`, …); repeat for multiple              |
| `--mode MODE`      | `--mode metro`       | filter by mode: `bus`, `metro`, `tram`, `rer`, `rail`; repeat for multiple |
| `--direction TEXT` | `--direction boissy` | case-insensitive substring of destination name                             |


```bash
departure idfm search "châtelet"
departure idfm next "STIF:StopPoint:Q:474151:"
departure idfm next "STIF:StopPoint:Q:474151:" --line A --mode rer
departure idfm next "STIF:StopPoint:Q:474151:" --direction "boissy"
departure idfm board "STIF:StopPoint:Q:474151:" --line A --mode rer [--layout 192] [--limit N]
```

---

## SNCF (TGV, Intercités, TER) — `sncf`

**ID format:** 8-digit station code, e.g. `87391003` (Paris Montparnasse). No API key; the timetable is downloaded on first use (about 10 s) and refreshed when SNCF publishes a new one.

```bash
departure sncf search "montparnasse"
departure sncf next  87391003 [--full]  # --full shows timetable for all trains
departure sncf board 87391003 [--layout 192] [--limit N] [--within-minutes N]
```

---

## Flights near a location — `flights`

**Location:** airport code in capitals (`ORY`, `LFPO`), name of a place (`"Montmartre, Paris"`), or `latitude,longitude`. Default: `DEPARTURE_FLIGHTS_LOCATION`. `search` shows what a location matches (the first result is used). No API key.

| Option                             | Description                                         |
| ---------------------------------- | --------------------------------------------------- |
| `--radius KM`                      | maximum distance (default 15)                       |
| `--min-altitude`, `--max-altitude` | in feet                                             |
| `--limit N`                        | maximum number of flights (default 6)               |
| `--units aviation\|metric`         | feet and knots (default), or metres and km/h        |

```bash
departure flights search "montmartre"
departure flights next  ORY --radius 30
departure flights board "Montmartre, Paris" --max-altitude 15000
```

A question mark after a route means that sources disagree. Places are found using Nominatim (© OpenStreetMap contributors): see its [usage policy](https://operations.osmfoundation.org/policies/nominatim/).

---

## Typical workflow

```bash
# 1. Find the station identifier
departure national-rail search "padding"

# 2. Preview next departures in the terminal
departure national-rail next PAD

# 3. Start the Go board server (separate terminal)
cd departure-board-server-go && go run . -display virtual

# 4. Drive the board
departure national-rail board PAD --limit 3 --within-minutes 30
```

---

## Web server

```bash
departure-web          # starts FastAPI server on http://localhost:8000
                       # set DEPARTURE_STATIC_WEBROOT to serve the Vue UI too
```

