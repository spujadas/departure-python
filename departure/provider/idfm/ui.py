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
    if departures["perturbations"]:
        print(f"! {departures['perturbations']}")
