"""Backend commands: python -m edumesh.cli inventory|train|demo."""

import argparse
import json

from edumesh.data import data_inventory
from edumesh.scenarios import run_scenario
from edumesh.training import build_artifacts


def main(argv=None):
    parser = argparse.ArgumentParser(description="EduMesh local backend")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("inventory", help="Validate supplied source tables and report coverage")
    sub.add_parser("train", help="Rebuild local historical model artifacts")
    demo = sub.add_parser("demo", help="Solve the fictional V4 reference case")
    demo.add_argument("--total-crore", type=float, default=100)
    demo.add_argument("--rural-seats", type=int, default=700)
    demo.add_argument("--force", action="append", default=[])
    args = parser.parse_args(argv)
    if args.command == "inventory":
        result = data_inventory()
    elif args.command == "train":
        report = build_artifacts()
        result = {"status": "ARTIFACTS_WRITTEN", "lcg": report["lcg"],
                  "forecast": report["forecast"], "unavailable_models": report["unavailable_models"]}
    else:
        from edumesh.demo import BASE
        inputs = {**BASE, "rural_seats": args.rural_seats}
        run = run_scenario(local_inputs=inputs, total_crore=args.total_crore, force=args.force)
        result = {"result": run["result"], "resource_bundle": run["resource_bundle"]}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
