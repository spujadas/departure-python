from tabulate import tabulate


def list_stops(stops):
    table = [
        [s["monitoring_ref"], s["lines"], s["name"]]
        for s in sorted(stops, key=lambda s: s["name"])
    ]
    print(tabulate(table, headers=["monitoring_ref", "lines", "name"]))


def list_departures(departures, show_line=True):
    if not departures:
        print("No departures.")
        return
    if departures["departures"]:
        rows = []
        for d in departures["departures"]:
            row = []
            if show_line:
                row.append(d.get("line_code", ""))
            row.extend([d["time"], d["mission_code"] or "", d["destination"]])
            rows.append(row)
        print(tabulate(rows, tablefmt="plain"))
    else:
        print("No departures.")
    if departures["perturbations"]:
        print(f"! {departures['perturbations']}")
    directions = departures.get("directions", {})
    if directions:
        print("")
        print("Directions (--direction accepts a substring, e.g. 'boissy', 'lazare'):")
        for line_code, dests in sorted(directions.items()):
            print(f"  {line_code:<5} {', '.join(dests)}")
