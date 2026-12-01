from tabulate import tabulate

from . import flights, units

TRENDS = {1: "climbing", 0: "", -1: "descending"}


def no_planes_text(radius_km):
    return f"No planes within {radius_km:g} km"


def list_flights(nearest, system="aviation"):
    if not nearest:
        print("No planes.")
        return
    rows = [
        [
            f["label"],
            flights.route_text(f),
            f["airline"],
            f["type"],
            units.altitude(f["altitude_ft"], system),
            TRENDS[f["trend"]],
            units.speed(f["speed_kt"], system),
            units.distance(f["distance_km"]),
            f["direction"],
            "EMERGENCY" if f["emergency"] else "",
        ]
        for f in nearest
    ]
    print(tabulate(rows, tablefmt="plain"))


def list_locations(results):
    rows = [[f"{r['lat']:.4f},{r['lon']:.4f}", r["name"]] for r in results]
    print(tabulate(rows, headers=["location", "name"], disable_numparse=True))
    print("\nPlaces: © OpenStreetMap contributors (Nominatim). Airports: hexdb.io.")


def list_credits():
    print("\nPositions: adsb.fi (https://adsb.fi/). Routes: adsbdb, hexdb.io.")
