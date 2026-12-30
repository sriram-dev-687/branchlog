"""Offline demonstration and recording replay."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from . import CAPACITY, Event, analyze
from .recording import Recording, display, simulate

SCENARIOS = {
    "siblings": (1, 1),
    "rollover": (CAPACITY - 1, 1),
    "evicted": (1, CAPACITY),
}


def write_event(event: Event):
    print(json.dumps(asdict(event)))


def main():
    parser = argparse.ArgumentParser(prog="python -m branchlog")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="simulate two forks without a server")
    demo.add_argument("scenario", choices=SCENARIOS, default="siblings", nargs="?")
    demo.add_argument("--save", type=Path, help="write a new JSON recording")
    replay = commands.add_parser("replay", help="analyze saved evidence")
    replay.add_argument("path", type=Path)
    replay.add_argument(
        "--jsonl", action="store_true", help="print one attributed event per line"
    )
    args = parser.parse_args()
    try:
        if args.command == "replay":
            recording = Recording.load(args.path)
            if args.jsonl:
                report = analyze(recording.machines, recording.points, emit=write_event)
            else:
                report = display(recording)
        else:
            before, after = SCENARIOS[args.scenario]
            recording = simulate(before, after)
            if args.save:
                recording.save(args.save)
            report = display(recording)
            print(
                f"Workload: {before} before capture + 2 x {after} afterwards = {before + 2 * after} emissions"
            )
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    return 2 if any(row.reason for row in report.rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
