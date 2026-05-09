from tabulate import tabulate


def list_stops(stops):
    table = [
        [s["monitoring_ref"], s["lines"], s["name"]]
        for s in sorted(stops, key=lambda s: s["name"])
    ]
    print(tabulate(table, headers=["monitoring_ref", "lines", "name"]))


def list_trains(trains):
    print(
        tabulate(
            [[train["time"], train["terminus"]] for train in trains],
            tablefmt="plain",
        )
    )


# kept for compatibility with code that still calls list_stations
list_stations = list_stops
