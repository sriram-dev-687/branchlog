"""Opt-in experiment on a disposable virtax cluster. No automatic deletion."""

import argparse
import os
import sys
import time
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import virtax

from . import CAPACITY, Event, Line, Machine, Point, analyze
from .recording import Recording, display

TRIGGER = "/tmp/branchlog-go"
WRITER = """
set -eu
i=0
while [ "$i" -lt "$1" ]; do
    echo ERROR
    i=$((i + 1))
done
echo "$2"
while [ ! -f "$3" ]; do sleep 0.1; done
echo ERROR
exec sleep 3600
"""


def logs(client, machine) -> tuple[Line, ...]:
    with client.inside.logs(machine, follow=False, tail=CAPACITY) as stream:
        return tuple(
            Line(item.at.isoformat(), item.stream, item.line) for item in stream
        )


def read_window(client, machine, last: str, size: int) -> tuple[Line, ...]:
    deadline = time.monotonic() + 30
    while True:
        lines = logs(client, machine)
        if len(lines) == size and lines[-1].text == last:
            return lines
        if time.monotonic() >= deadline:
            raise RuntimeError(
                f"{machine.id}: expected {size} lines ending with {last!r}, got {len(lines)}"
            )
        time.sleep(0.25)


def start(client, image, name, **options):
    disk = image.disk
    print(f"{name}: disk {getattr(disk, 'id', disk)}", file=sys.stderr, flush=True)
    arrival = client.machine.create(image, name=name, wait=True, **options)
    match arrival:
        case virtax.Arrived(machine=machine):
            print(f"{name}: machine {machine.id}", file=sys.stderr, flush=True)
            return machine
        case virtax.CalledOff(why=why):
            raise RuntimeError(f"{name}: start called off: {why}")
        case virtax.Overtaken():
            raise RuntimeError(f"{name}: another request superseded the start")
        case _:
            raise TypeError("Unexpected machine start result")


def capture(client, parent, name):
    captured = client.machine.capture(parent, name=f"{name}-cut", wait=True)
    print(f"point {captured.id}", file=sys.stderr, flush=True)
    if not captured.ready or captured.failed is not None or captured.of != parent.id:
        raise RuntimeError("Capture failed or does not belong to the parent")
    return captured


def experiment(client, before: int) -> Recording:
    version = client.cluster.version().build
    run = uuid4().hex
    name = f"branchlog-{run[:8]}"
    marker = f"@branchlog:{run}"
    image = client.image.oci("docker.io/library/busybox:1.37", name=f"{name}-boot")
    parent = start(
        client,
        image,
        name,
        args=["sh", "-c", WRITER, "writer", str(before), marker, TRIGGER],
    )
    # Only the children get a trigger. The parent stays silent through capture.
    history = read_window(client, parent, marker, before + 1)
    captured = capture(client, parent, name)
    point = Point(captured.id, parent.id, marker, history)
    machines = [Machine(parent.id, None, history)]
    for side in ("left", "right"):
        boot = client.image.point(captured)
        child = start(client, boot, f"{name}-{side}")
        client.fs.write(child, TRIGGER, b"go\n")
        lines = read_window(client, child, "ERROR", min(CAPACITY, len(history) + 1))
        machines.append(Machine(child.id, boot.point, lines))
    return Recording(f"virtax {version} / SDK {virtax.__version__}", machines, [point])


REQUEST = "GET /?branchlog=probe HTTP/"


def visit(client, machine, expected):
    """Readiness is a local TCP listener, not a second HTTP access log entry."""
    command = [
        "sh",
        "-ec",
        (
            "until grep -q ':0050 .* 0A ' /proc/net/tcp; do sleep 0.1; done; "
            "exec wget -T 5 -q -O /dev/null 'http://127.0.0.1/?branchlog=probe'"
        ),
    ]
    with client.inside.exec(machine, command, timeout=timedelta(seconds=30)) as proc:
        proc.end()
        codes = [event.code for event in proc if isinstance(event, virtax.Exited)]
    if codes != [0]:
        raise RuntimeError(f"HTTP request failed in {machine.id}: {codes}")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        window = logs(client, machine)
        if sum(REQUEST in line.text for line in window) >= expected:
            return window
        time.sleep(0.2)
    raise RuntimeError(f"Missing access records on {machine.id}")


def nginx_experiment(client) -> Recording:
    version = client.cluster.version().build
    name = f"branchlog-{uuid4().hex[:8]}"
    image = client.image.oci("docker.io/library/nginx:1.28-alpine", name=f"{name}-boot")
    parent = start(client, image, name)
    before = visit(client, parent, 1)
    captured = capture(client, parent, name)
    after = logs(client, parent)
    point = Point(captured.id, parent.id, None, before, after)
    machines = [Machine(parent.id, None, after)]
    for side in ("left", "right"):
        boot = client.image.point(captured)
        child = start(client, boot, f"{name}-{side}")
        machines.append(Machine(child.id, boot.point, visit(client, child, 2)))
    return Recording(
        f"virtax {version} / SDK {virtax.__version__} / nginx", machines, [point]
    )


def check_requests(recording: Recording):
    events: list[Event] = []
    analyze(recording.machines, recording.points, emit=events.append)
    for machine in recording.machines:
        hits = [
            e.status
            for e in events
            if e.machine == machine.id and REQUEST in e.line.text
        ]
        expected = ["copied", "new"] if machine.point else ["new"]
        print(f"{machine.id} HTTP: {hits}")
        if hits != expected:
            raise SystemExit("Access log attribution disagrees with the requests sent")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provision",
        action="store_true",
        required=True,
        help="create and leave three machines, their disks and a point",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--nginx", action="store_true", help="capture unmodified Nginx without a marker"
    )
    mode.add_argument(
        "--rollover", action="store_true", help="fill the log buffer before capture"
    )
    parser.add_argument("--save", type=Path, required=True)
    args = parser.parse_args()
    if not os.environ.get("VIRTAX_API") or not os.environ.get("VIRTAX_API_KEY"):
        parser.error("Set VIRTAX_API and VIRTAX_API_KEY for your disposable cluster")
    if args.save.exists() or not args.save.parent.is_dir():
        parser.error("Choose a new recording path in an existing directory")
    before = CAPACITY - 1 if args.rollover else 1
    with virtax.Client() as client:
        recording = (
            nginx_experiment(client) if args.nginx else experiment(client, before)
        )
    recording.save(args.save)
    report = display(recording)
    if args.nginx:
        check_requests(recording)
    elif (
        report.unknown
        or report.fresh != before + 2
        or any(r.fresh != 1 for r in report.rows[1:])
    ):
        raise SystemExit(
            "Live attribution did not match the workload; inspect the recording"
        )


if __name__ == "__main__":
    main()
