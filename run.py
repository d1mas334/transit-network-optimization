"""Launch a pilot in work/, keeping reference tables read-only by convention."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STAGES = {
    "endpoints": ("mumford", ["fetch", "mumford", "check", "single", "example"]),
    "internal": ("mumford", ["fetch", "plans", "internal", "validate"]),
    "mumford": ("mumford", ["fetch", "mumford", "check", "single", "internal", "validate"]),
    "santiago": ("santiago", ["full_day"]),
    "sample": ("santiago", ["audit"]),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("--dry-run", action="store_true", help="Only show the execution plan")
    parser.add_argument("--download", action="store_true", help="Allow external data downloads")
    args = parser.parse_args()
    family, steps = STAGES[args.stage]
    source = ROOT / "src" / family
    inputs = []
    if family == "santiago":
        inputs.append(source / "links.json")
    stage = ROOT / "work" / args.stage
    if not args.dry_run and not args.download:
        parser.error("Use --dry-run to inspect the plan or --download to start.")
    if sys.flags.optimize and not args.dry_run:
        parser.error("Disable Python optimization to keep scientific checks enabled.")
    if not args.dry_run:
        stage.mkdir(parents=True, exist_ok=True)
        if stage.resolve() != ROOT / "work" / args.stage:
            parser.error("Expected an ordinary working directory, not a redirected path.")
    print("Working directory:", stage, flush=True)
    for path in inputs:
        print("Input:", path.relative_to(ROOT), flush=True)
        if not args.dry_run:
            shutil.copyfile(path, stage / path.name)
    for step in steps:
        script = source / (step + ".py")
        if not script.is_file():
            raise FileNotFoundError(script)
        print("Run:", script.relative_to(ROOT), flush=True)
        if not args.dry_run:
            subprocess.run([sys.executable, "-B", str(script)], cwd=stage, check=True)


if __name__ == "__main__":
    main()
