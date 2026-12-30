# Evidence and limits

## Live runs

**Measured on 30 December 2026.** [Workflow run 52750142650](https://github.com/sriram-dev-687/branchlog/actions/runs/52750142650)
at commit `c8a14b9` ran each workload once, on separate GitHub-hosted
Linux 7.0.0-1024-azure runners with KVM. Each installed virtax 0.1.27
(reported build `c4473dc9b62ba4b2`) and Python SDK 0.1.27. Both jobs passed.

| Workload | Observed log lines | New | Copied | Unknown |
| --- | ---: | ---: | ---: | ---: |
| [Nginx GETs only](../evidence/nginx.json) | 5 | 3 | 2 | 0 |
| Nginx including startup | 53 | 19 | 34 | 0 |
| [BusyBox rollover](../evidence/rollover.json.gz), excluding markers | 29,997 | 10,001 | 19,996 | 0 |

[Nginx job](https://github.com/sriram-dev-687/branchlog/actions/runs/52750142650/job/163264826331):
the parent reads before and after capture match. Each contains 16 startup
lines and one GET. Each child contains the same 17 lines plus one new GET.
Both new GETs have identical text. Filtering happens after classification.
The driver checked one successful request per machine independently of the
attribution logic. Fixed skip also works here.

[Rollover job](https://github.com/sriram-dev-687/branchlog/actions/runs/52750142650/job/163264826825):
the writer prints 9,999 errors and one marker before capture. In each child
it prints one more error, displacing the oldest line. Fixed skip counted
9,999 errors, missing both child writes. Branchlog counted 10,001.
The reference is the controlled writer's program, not a separate kernel probe.

The [replay commands](../README.md#replay-the-real-logs) reproduced these counts
in three fresh CLI processes per recording. These are replays, not additional
cluster runs. The bundled data matches the two original JSON files after
decompression. SHA-256 of the uncompressed bytes:

```text
1e8f00d8b3a49a1c38d6f9b119e20496e86c9e8e0127cc99b1f40fb65cb49c39  nginx.json
2cb841dfeb12a9c9cb81e2fdc7e161f54b9d31292c6c6f58470ac65750c11683  rollover.json
```

## Local simulation

30 December 2026. Windows, Python 3.13.5. These counts come from the local
simulation, not a virtax host. The workload prints identical application lines.
The parent stops at a marker; each child continues from the same retained buffer.

| `python -m branchlog demo` case | Scripted emissions | Raw lines | Distinct text | Fixed skip | New | Copied | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `siblings` | 3 | 5 | 1 | 3 | 3 | 2 | 0 |
| `rollover` | 10,001 | 29,997 | 1 | 9,999 | 10,001 | 19,996 | 0 |
| `evicted` | 20,001 | 20,001 | 1 | 19,997 | 1 | 0 | 20,000 |

The reference count is the number of writes requested by the simulator:
`before + 2 * after`. The analyzer sees retained windows and point metadata,
not that reference count. Raw counts exclude markers. Fixed skip discards the
original capture length from the beginning of each child's window.

**Why rollover matters:** 9,999 lines and one marker fill the buffer. Each new
child write removes an old line. A fixed skip drops the new write along with
the copied history. The retained marker still identifies the correct boundary.

**Where this fails:** after 10,000 child writes even the marker is gone. Raw
counting happens to be correct in this fixture. Branchlog cannot prove that from
the records alone, so it reports uncertainty and returns exit code 2.

## Verification

- **Measured locally:** `python -m unittest discover -s tests -v` passed 15 tests,
  including [replays of both live recordings](../tests/test_live_recordings.py).
  [Capture-window tests](../tests/test_capture_window.py) enumerate all possible
  fork positions for histories of up to three entries using two distinct lines.
  They derive expected classifications by comparing possible histories.
- A CLI round trip reproduced the report and emitted five per-line JSON records
  with statuses `new`, `copied`, `new`, `copied`, `new`.
- The shell writer emitted its initial line, marker and post-trigger line locally.
  Offline SDK 0.1.27 signature checks with simulated responses exercised the
  small and rollover paths. These were not network or cluster tests.
- **Verified locally:** the guest command in [visit](../branchlog/live.py) made
  one successful loopback request in each of three independently started,
  network-isolated `nginx:1.28-alpine` Docker containers. Each returned HTTP 200
  with one matching access record. This checks Nginx readiness and request syntax,
  not inheritance. [Local output](nginx-check.txt).
- **Verified configuration only:** the [cluster template](../.github/cluster.template.toml)
  passed the virtax 0.1.27 installer's `up --dry-run` with a documentation address.
  No cluster was installed by that check.

## Not yet measured

No capture overhead, restart behavior, hibernate/wake evidence or throughput
numbers. The live unmarked capture had no concurrent output. Concurrent writes,
missing markers and nested forks were exercised in local tests, not on a live
cluster. Neither experiment establishes general accuracy on arbitrary workloads.
