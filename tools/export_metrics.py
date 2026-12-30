"""Convert local Mumford outputs to route-free tables in work/metrics/."""

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work" / "metrics"

# Only selected numeric columns and fixed group labels are exported.
COLUMNS = {
    "pairs": "seed i j budget full through local localmiss localsources localn "
             "flow flowmiss flowsources flown geo geomiss geosources geon",
    "internal": "seed group i j budget via one two pred full interaction",
}


def export_series(source, series):
    fields = COLUMNS[series].split()
    ids = {}
    with (source / f"{series}.csv").open(encoding="utf-8-sig", newline="") as src, (
        OUT / f"{series}_metrics.csv"
    ).open("w", encoding="utf-8", newline="") as dst:
        writer = csv.DictWriter(dst, fieldnames=fields + ["change_a", "change_b"], lineterminator="\n")
        writer.writeheader()
        for row in csv.DictReader(src):
            item = {key: row[key] for key in fields}
            for key, value in item.items():
                if key == "group":
                    if value not in {"shared", "hub", "remote", "internal"}:
                        raise ValueError(f"Unknown group: {value}")
                else:
                    float(value)
            for line, edit, name in (("i", "editA", "change_a"), ("j", "editB", "change_b")):
                key = (row["seed"], row[line], row[edit])
                item[name] = ids.setdefault(key, len(ids) + 1)
            writer.writerow(item)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local output directory of run.py mumford")
    source = parser.parse_args().source
    plans = json.loads((source / "starts.json").read_text(encoding="utf-8-sig"))
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "plans.csv").open("w", encoding="utf-8", newline="") as dst:
        writer = csv.writer(dst, lineterminator="\n")
        writer.writerow(["seed", "routes", "covered_stops", "baseline", "budget", "pool"])
        for plan in plans:
            lines = plan["lines"]
            writer.writerow([int(plan["seed"]), len(lines), len(set().union(*lines)),
                             float(plan["baseline"]), int(plan["budget"]), int(plan["pool"])])
    for series in COLUMNS:
        export_series(source, series)


if __name__ == "__main__":
    main()
