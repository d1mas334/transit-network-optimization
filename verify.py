"""Offline checks for the archived tables. No downloads, fitting or path search."""

from collections import Counter, defaultdict
from csv import DictReader
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
M = RESULTS / "mumford"
S = RESULTS / "santiago"
SEEDS = set(range(41, 47))
TYPES = {"shared", "hub", "remote", "internal"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def close(x, y):
    return isclose(float(x), float(y), abs_tol=1e-8, rel_tol=0)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(DictReader(stream))


def check_snapshot():
    manifest = (RESULTS / "SHA256SUMS").read_text(encoding="utf-8")
    names = set()
    for entry in manifest.splitlines():
        expected, name = entry.split("  ", 1)
        require(name not in names, f"Duplicate manifest entry: {name}")
        names.add(name)
        require(sha256((ROOT / name).read_bytes()).hexdigest() == expected, f"Changed: {name}")
    require(len(names) == 12, "Incomplete manifest")


def unique_changes(data):
    return len({
        (r["seed"], r[line], r[edit])
        for r in data for line, edit in (("i", "change_a"), ("j", "change_b"))
    })


def check_mumford():
    plans = rows(M / "plans.csv")
    require(len(plans) == 6 and {int(x["seed"]) for x in plans} == SEEDS, "Initial plans")
    for plan in plans:
        require(plan["routes"] == "15" and plan["covered_stops"] == "70", "Reported coverage")

    pairs = rows(M / "pairs_metrics.csv")
    singles = rows(M / "singles.csv")
    require(Counter(int(r["seed"]) for r in pairs) == dict.fromkeys(SEEDS, 160), "Endpoints")
    require(len(singles) == len(pairs) and unique_changes(pairs) == 734, "Endpoint changes")
    missing = 0
    for i, (r, s) in enumerate(zip(pairs, singles)):
        require(int(s["index"]) == i and r["seed"] == s["seed"], f"Join at index {i}")
        if s["one"] and s["two"]:
            require(close(float(s["one"]) + float(s["two"]), s["sum_benefit"]), f"Sum {i}")
            require(close(float(r["full"]) - float(s["sum_benefit"]), s["interaction"]), f"Pair {i}")
        else:
            missing += 1
            require(not s["sum_benefit"] and not s["interaction"], f"Missing effect {i}")
    require(missing == 2, "Undefined endpoint effects")
    r = pairs[146]
    require((r["seed"], r["i"], r["j"], r["budget"]) == ("41", "8", "10", "-2"), "Plan 41")
    require(not singles[146]["one"] and close(r["full"], -3.69063997466475), "Example 146")
    tests = rows(M / "check.csv")
    require(len(tests) == 18 and {(int(r["seed"]), r["method"]) for r in tests}
            == {(s, m) for s in SEEDS for m in ("local", "geo", "flow")}, "Local methods")
    print("EXP-1  960 pairs, 734 distinct changes, 958 defined sums")

    internal = rows(M / "internal_metrics.csv")
    require(len(internal) == 1920 and unique_changes(internal) == 2031, "Internal changes")
    groups = defaultdict(list)
    for i, r in enumerate(internal):
        require(close(float(r["one"]) + float(r["two"]), r["pred"]), f"Internal sum {i}")
        require(close(float(r["full"]) - float(r["pred"]), r["interaction"]), f"Residual {i}")
        require(float(r["budget"]) <= 0, f"Time constraint {i}")
        for group in (r["group"], "pool"):
            groups[int(r["seed"]), group].append(r)
    print("EXP-2  1920 pairs, 2031 distinct changes")

    table = rows(M / "selection.csv")
    expected = {(seed, kind) for seed in SEEDS for kind in TYPES | {"pool"}}
    require(set(groups) == expected and len(table) == len(expected), "Selection groups")
    missed = set()
    for r in table:
        key = int(r["seed"]), r["group"]
        expected.remove(key)
        ranked = sorted(groups[key], key=lambda v: -float(v["pred"]))
        require(len(ranked) == int(r["N"]) == (320 if key[1] == "pool" else 80), str(key))
        best = max(float(v["full"]) for v in ranked)
        require(close(best, r["best"]), f"Best {key}")
        for k in (1, 5):
            pick = max(float(v["full"]) for v in ranked[:k])
            require(close(pick, r[f"pick{k}"]) and close(best - pick, r[f"loss{k}"]), f"{key} K={k}")
        if float(r["loss5"]) > 1e-8:
            missed.add(key)
            require(int(r["rank"]) == 8, f"Rank {key}")
    require(missed == {(41, "hub"), (44, "shared")}, "Unexpected misses")
    print("EXP-3  best found at K=5 in 6/6 pools and 22/24 groups")


def check_santiago():
    c = json.loads((S / "daily_counts.json").read_text(encoding="utf-8"))
    require(sum(c[f"n{k}"] for k in range(1, 5)) == c["rows"] == 2683405, "Daily counts")
    require(c["long"] == c["n3"] + c["n4"] == 81304, "Trips with 3-4 legs")
    freq = rows(S / "daily_repeat.csv")
    hours = rows(S / "hours.csv")
    for r in freq:
        require(sum(int(h[r["group"]]) for h in hours) == int(r["rows"]), r["group"])
    bus = next(r for r in freq if r["group"] == "bus")
    require((bus["rows"], bus["pairs"], bus["atleast2"]) == ("5850", "4616", "885"), "Bus")
    require([int(r["day"]) for r in rows(S / "santiago.csv")] == list(range(13, 18)), "Sample")
    print("EXP-4  5850 selected trips, 4616 route pairs, 885 repeated pairs")


if __name__ == "__main__":
    check_snapshot()
    check_mumford()
    check_santiago()
    print("OK: snapshot hashes and consistency checks passed.")
