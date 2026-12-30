"""A portable record of the evidence, not precomputed counts."""

import gzip
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from . import CAPACITY, Line, Machine, Point, Report, analyze


@dataclass
class Recording:
    source: str
    machines: list[Machine]
    points: list[Point]

    def report(self) -> Report:
        return analyze(self.machines, self.points)

    def save(self, path: Path):
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "xt", encoding="utf-8") as out:
            json.dump(asdict(self), out, indent=2)
            out.write("\n")

    @classmethod
    def load(cls, path: Path):
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as stream:
            data = json.load(stream)
        machines = [
            Machine(m["id"], m["point"], tuple(Line(**line) for line in m["lines"]))
            for m in data["machines"]
        ]
        points = [
            Point(
                p["id"],
                p["parent"],
                p["marker"],
                tuple(Line(**line) for line in p["history"]),
                None
                if p.get("after") is None
                else tuple(Line(**line) for line in p["after"]),
            )
            for p in data["points"]
        ]
        return cls(data["source"], machines, points)


def simulate(before: int, after: int) -> Recording:
    """Model a quiet parent and two independent writers with bounded log buffers."""

    def errors(n):
        return tuple(Line(str(i), "output", "ERROR") for i in range(n))

    marker = Line("cut", "output", "@branchlog:example")
    history = errors(before) + (marker,)
    point = Point("p1", "parent", marker.text, history)
    machines = [Machine(point.parent, None, history)]
    for name in ("left", "right"):
        lines = (history + errors(after))[-CAPACITY:]
        machines.append(Machine(name, point.id, lines))
    return Recording("simulation", machines, [point])


def display(recording: Recording) -> Report:
    report = recording.report()
    print(f"Source: {recording.source}")
    for point in recording.points:
        print(f"Capture: {point.parent} -> {point.id}")
    print(f"{'Machine':<26} {'Point':<26} {'New':>7} {'Copied':>7} {'Unknown':>7}")
    for row in report.rows:
        print(
            f"{row.machine:<26} {row.point or '-':<26} {row.fresh:7} "
            f"{row.inherited:7} {row.unknown:7}  {row.reason}".rstrip()
        )
    print(
        f"Raw: {report.raw} | Unique text: {report.distinct_text} | "
        f"Fixed skip: {report.fixed_skip} | Branchlog: {report.fresh} new, "
        f"{report.inherited} copied, {report.unknown} unknown"
    )
    return report
