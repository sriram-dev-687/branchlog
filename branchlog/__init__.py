"""Attribute retained OCI log lines to the machine that emitted them."""

from collections.abc import Callable
from dataclasses import dataclass

CAPACITY = 10_000


@dataclass(frozen=True)
class Line:
    at: str
    stream: str
    text: str


@dataclass(frozen=True)
class Point:
    id: str
    parent: str
    marker: str | None
    history: tuple[Line, ...]
    after: tuple[Line, ...] | None = None

    def __post_init__(self):
        if not self.id or not self.parent:
            raise ValueError("Invalid point identity")
        if self.marker is None:
            if self.after is None:
                raise ValueError("An unmarked capture requires both parent windows")
            return
        if self.after is not None or not self.marker.startswith("@branchlog:"):
            raise ValueError("Invalid capture marker or mixed capture modes")
        if not self.history or not self.matches(self.history[-1]):
            raise ValueError("Capture must end with its marker")
        if sum(map(self.matches, self.history)) != 1:
            raise ValueError("Capture marker must be unique")

    def matches(self, line: Line) -> bool:
        return line.stream == "output" and line.text == self.marker


@dataclass(frozen=True)
class Machine:
    id: str
    point: str | None
    lines: tuple[Line, ...]


@dataclass(frozen=True)
class Row:
    machine: str
    point: str | None
    fresh: int
    inherited: int
    unknown: int
    reason: str = ""


@dataclass(frozen=True)
class Event:
    machine: str
    point: str | None
    position: int
    status: str
    reason: str
    line: Line


@dataclass(frozen=True)
class Report:
    rows: tuple[Row, ...]
    distinct_text: int
    fixed_skip: int

    @property
    def fresh(self):
        return sum(row.fresh for row in self.rows)

    @property
    def inherited(self):
        return sum(row.inherited for row in self.rows)

    @property
    def unknown(self):
        return sum(row.unknown for row in self.rows)

    @property
    def raw(self):
        return self.fresh + self.inherited + self.unknown


def _boundary(machine: Machine, point: Point | None) -> tuple[int, int, str]:
    """Return the minimum and maximum possible inherited prefix lengths."""
    size = len(machine.lines)
    if machine.point is None:
        return 0, 0, ""
    if point is None:
        return 0, size, "point not recorded"
    if point.after is not None:
        before, after = point.history, point.after
        if max(size, len(before), len(after)) >= CAPACITY:
            return 0, size, "unmarked history may have rotated"
        low = len(before)
        if after[:low] != before or machine.lines[:low] != before:
            return 0, size, "parent prefix changed"
        high = low
        while high < min(len(after), size) and after[high] == machine.lines[high]:
            high += 1
        return low, high, "capture raced with output" if high > low else ""
    indices = [i for i, line in enumerate(machine.lines) if point.matches(line)]
    if not indices:
        return 0, size, "marker missing or evicted"
    if len(indices) != 1:
        return 0, size, "ambiguous marker"
    end = indices[0] + 1
    # The ring may have evicted the oldest lines, but not a line in the middle.
    if machine.lines[:end] != point.history[-end:]:
        return 0, size, "history differs from capture"
    return end, end, ""


def analyze(
    machines: list[Machine],
    points: list[Point],
    *,
    emit: Callable[[Event], None] | None = None,
) -> Report:
    """Analyze one retained window per machine. Never sum overlapping polls."""
    index = {point.id: point for point in points}
    marked = [point.marker for point in points if point.marker is not None]
    markers = set(marked)
    if len(index) != len(points) or len(markers) != len(marked):
        raise ValueError("Duplicate point id or marker")
    if len({m.id for m in machines}) != len(machines) or any(
        not m.id for m in machines
    ):
        raise ValueError("Expected one window per distinct machine id")

    rows = []
    distinct = set()
    fixed_skip = 0
    for machine in machines:
        point = index.get(machine.point)
        low, high, reason = _boundary(machine, point)
        skip = len(point.history) if point else 0
        fresh = inherited = unknown = 0
        for i, line in enumerate(machine.lines):
            if line.stream == "output" and line.text in markers:
                continue
            distinct.add(line.text)
            if i >= skip:
                fixed_skip += 1
            if i < low:
                status = "copied"
                inherited += 1
            elif i < high:
                status = "unknown"
                unknown += 1
            else:
                status = "new"
                fresh += 1
            if emit:
                detail = reason if status == "unknown" else ""
                emit(Event(machine.id, machine.point, i, status, detail, line))
        rows.append(Row(machine.id, machine.point, fresh, inherited, unknown, reason))
    return Report(tuple(rows), len(distinct), fixed_skip)
