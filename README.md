# Branchlog

**Three HTTP requests, five access records.** We sent one GET to Nginx, forked
the running machine twice on virtax, then sent one GET to each child. Both
children inherited the original request. Their two new requests produced
identical log text, so deduplicating by message would lose a real request.
[Measured on virtax](docs/MEASURED.md#live-runs)

Branchlog attributes each retained application log line to new work, copied history,
or an unknown origin. It can bracket a capture with reads of an unmodified app's
logs or use a cooperating writer to handle rollovers.

[Watch the 75-second replay](https://raw.githubusercontent.com/sriram-dev-687/branchlog/main/docs/branchlog.mp4)
| [Captions](docs/branchlog.srt)
| [Both live jobs](https://github.com/sriram-dev-687/branchlog/actions/runs/52750142650)

Built during the virtax Holiday Hackathon: both attribution methods, the
recording and replay CLI, the experiment runner and the tests.
[Judge walkthrough](JUDGES.md) | [Dependencies and disclosure](docs/DISCLOSURE.md)

## Replay the real logs

Python 3.10 or later, no packages or server required. From this checkout:

```sh
python -m branchlog replay evidence/nginx.json --match "GET /"
python -m branchlog replay evidence/rollover.json.gz
```

The first command shows each matching event and its origin. The second
replays a full log buffer. Skipping the original buffer length dropped both
fresh writes. Branchlog preserved them by locating the capture marker in the
retained history. [Measured results and original job links](docs/MEASURED.md#live-runs)

## Simulate edge cases

```sh
python -m branchlog demo
python -m branchlog demo rollover
python -m branchlog demo evicted
```

The last command deliberately exits with status 2: both children have lost the
capture marker, and the evidence no longer supports an exact count.

To inspect individual lines, save a recording to a new filename:

```sh
mkdir recordings
python -m branchlog demo --save recordings/example.json
python -m branchlog replay recordings/example.json
python -m branchlog replay recordings/example.json --jsonl
```

The JSON Lines stream includes `machine`, `point`, `position` (within this window),
`status` (`new`, `copied`, `unknown`), `reason` and the original `line`.
Positions are not permanent event IDs. Control markers are excluded from event counts.
Recordings contain raw logs. Keep them private unless you have reviewed them.

## How it works

[virtax points](https://docs.virtax.dev/concepts/points) include guest memory.
For an OCI command, that includes a bounded history of 10,000 log lines
([verified in the guest source](https://github.com/boxd-sh/virtax/blob/v0.1.27/guest/init/src/log.rs)).

### Without modifying the app

Read the parent's entire log before capture and again afterward. A child
must inherit at least the first read. It cannot inherit beyond the first
difference between its log and the second read. Only the lines between
those bounds are uncertain.

```text
parent before    A
parent after     A B C
child            A B D
verdict          | | +-- new: D was never in the parent at capture
                 | +---- unknown: B might be a copy or an identical new event
                 +------ copied: A predates capture
```

This assumes a continuous, append-only command lifetime and complete reads.
If a log reaches capacity or a required prefix differs, the analyzer withholds
the whole child window. It cannot detect every possible restart.

### With a cooperative writer

```text
parent      ERROR   marker    | quiet
                              | snapshot
left        ERROR   marker    | ERROR
right       ERROR   marker    | ERROR
            copied              new
```

1. A single writer prints a unique marker to stdout and waits. The controller
   observes the marker, records the history, then captures a point.
2. For each child, the controller records the point ID at creation and releases
   the writer by creating a file in that child's filesystem.
3. The analyzer finds the immediate point's marker. The retained lines through it
   must match the **suffix** of the captured history, including time, stream and text.
   A suffix is the part left at the end after older lines have rolled off.
4. Lines after that boundary are new, even if text and timestamps repeat. A
   missing, repeated or inconsistent boundary makes the child's application
   lines unknown. A root is explicitly identified by `point: null`.

Branchlog analyzes one window per machine. It trusts the recorded lineage.
In marker mode, other writers must not emit between the marker and capture.
Neither mode recovers lost history. See [measurements](docs/MEASURED.md).

## Live experiment

On GitHub, **Actions > Run Branchlog on virtax > Run workflow** requests
two disposable Ubuntu runners. One sends a GET to stock Nginx before capture
and another in each child. The other fills a BusyBox log before capture.
Each job checks for KVM, installs virtax on that runner and saves its recording
and report as a workflow artifact. No repository secrets are needed.
The [workflow](.github/workflows/virtax.yml) is manual.
Review the [installation steps](.github/runner.sh)
before running; they require administrator access on the temporary host.

### On an existing cluster

Use a **disposable** [virtax cluster](https://docs.virtax.dev/setup/one-server)
with sufficient capacity and registry access. Set `VIRTAX_API` and
`VIRTAX_API_KEY` in your environment outside this repository. Use a matching
[SDK release](https://docs.virtax.dev/reference/versions); the example uses 0.1.27.

**Each invocation creates three machines, boot disks and a point. They remain
on the cluster and can incur costs.** The runner prints resource IDs to stderr.
Keep that output and review the resources in the console after the experiment,
including after failures. The runner does not delete resources.

With `uv` available and `recordings/` already created:

```sh
uv run --isolated --no-project --with virtax==0.1.27 python -m branchlog.live --provision --rollover --save recordings/live.json
python -m branchlog replay recordings/live.json
```

Replace `--rollover` with `--nginx` for the unmodified web server. The target
is three requests from the driver and five access records, two inherited.
Omit both flags for the small three-emission BusyBox case. That path uses the
official SDK, a BusyBox OCI command and two independent copies of the same point.
Neither path falls back to simulation. A successful BusyBox experiment should show one
new line per child. The runner checks that result against the writer's expected
emission count. It does not independently instrument the guest kernel.

## Checks

```sh
python -m unittest discover -s tests -v
ruff check branchlog tests
ruff format --check branchlog tests
```

The tests use the standard library. Ruff is optional for development.
See [project scope and dependencies](docs/DISCLOSURE.md).
