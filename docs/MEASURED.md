# Evidence and limits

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

- **Measured locally:** `python -m unittest discover -s tests -v` passed 13 tests.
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

No live virtax results, capture overhead, restart behavior, hibernate/wake
evidence or throughput numbers. Local WSL exposed KVM but ran kernel 5.15,
below the documented 6.17 minimum. No remote endpoint was configured.

Next: record both live cases on a compatible cluster. Preserve the machine and
point IDs, version, host specs and raw results. Compare repeated capture times
with and without the marker protocol before claiming an overhead figure.
