# Project scope

The Branchlog attribution logic, recording format, demonstration workload,
virtax experiment runner, tests and documentation were written during the
December 2026 event with AI coding assistance. No pre-existing application
code was present in the working folder.

The simulation and analyzer use the Python standard library. The optional
live experiments use the upstream virtax Python SDK and public BusyBox
1.37 and Nginx 1.28 Alpine images. They are not bundled or modified. The platform supplies machine
snapshots, disk copies and the guest log buffer.

The local examples are synthetic. Only a recording collected by the live
runner on a real cluster should be presented as a virtax run.
