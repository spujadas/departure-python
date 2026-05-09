from tabulate import tabulate


def list_stops(stops):
    table = [
        [s["monitoring_ref"], s["lines"], s["name"]]
        for s in sorted(stops, key=lambda s: s["name"])
    ]
    print(tabulate(table, headers=["monitoring_ref", "lines", "name"]))


def list_departures(departures):
    if not departures:
        print("No departures.")
        return
    if departures["missions"]:
        print(tabulate(departures["missions"], tablefmt="plain"))
    if departures["perturbations"]:
        print(f"! {departures['perturbations']}")
