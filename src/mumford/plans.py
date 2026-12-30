"""Rebuild just the six initial plans for the internal-change experiment."""

import json
from pathlib import Path
import random

from mumford import cost, initial


def main():
    plans = []
    for seed in range(41, 47):
        routes = initial(random.Random(seed))
        plans.append({
            "seed": seed,
            "lines": [[int(stop) + 1 for stop in route] for route in routes],
            "budget": sum(cost(route) for route in routes),
        })
    Path("starts.json").write_text(json.dumps(plans, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
