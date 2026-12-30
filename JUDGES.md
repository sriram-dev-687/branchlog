# Inspect Branchlog

**One minute.** From this checkout with Python 3.10+, run:

```sh
python -m branchlog replay evidence/nginx.json --match "GET /"
python -m branchlog replay evidence/rollover.json.gz
```

Both commands replay [measured virtax recordings](docs/MEASURED.md#live-runs).
Compare `Fixed skip` with `Branchlog` and the workload's write count.
In the second case, one old line rolls off each child's
buffer. Skipping the original buffer length now drops both fresh events.

**Five minutes.** Run `python -m unittest discover -s tests -v`. Read
[the small-history test](tests/test_capture_window.py) and
[the boundary calculation](branchlog/__init__.py) side by side. The test
generates multiple possible timelines for identical observations. The analyzer
should commit to an origin only where all those timelines agree.

Try `python -m branchlog demo evicted`. Exit code 2 is deliberate. Without
the marker, the child windows do not establish what the parent wrote.

**On virtax.** Follow the [live experiment instructions](README.md#live-experiment).
On a completed Nginx run, download and unpack the `branchlog-nginx` artifact.

```sh
python -m branchlog replay nginx.json
python -m branchlog replay nginx.json --jsonl
```

Search the second output for `GET /?branchlog=probe`. Separate the access
records from Nginx startup messages. The [driver](branchlog/live.py) sends one
request per machine, and checks for one new access record per machine and one
copied access record per child. For any discrepancy, inspect the raw parent
reads in `points` and the child log windows in `machines`. Replay computes
the verdicts again; the recording does not store precomputed verdicts.
