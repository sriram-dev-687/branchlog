# Project scope

The Branchlog attribution logic, recording format, demonstration workload,
virtax experiment runner, tests and documentation were written during the
December 2026 event with AI coding assistance. No pre-existing application
code was present in the working folder.

The simulation and analyzer use the Python standard library. The optional
live experiments use the upstream virtax Python SDK and public BusyBox
1.37 and Nginx 1.28 Alpine images. They are not bundled or modified. The platform supplies machine
snapshots, disk copies and the guest log buffer.

The `demo` examples are synthetic. The [included recordings](MEASURED.md#live-runs)
come from two real virtax jobs. The video shows CLI replays of those recordings
and explanatory graphics, not a continuous recording of the cluster installation.
