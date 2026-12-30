import unittest
from pathlib import Path

from branchlog import analyze
from branchlog.recording import Recording

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"


class LiveRecordingsTests(unittest.TestCase):
    def test_identical_child_requests_are_neither_lost_nor_counted_twice(self):
        recording = Recording.load(EVIDENCE / "nginx.json")
        events = []
        analyze(recording.machines, recording.points, emit=events.append)
        requests = [e for e in events if "GET /?branchlog=probe " in e.line.text]
        new = [e for e in requests if e.status == "new"]
        copied = [e for e in requests if e.status == "copied"]
        self.assertCountEqual(
            [e.machine for e in new], [m.id for m in recording.machines]
        )
        self.assertEqual([e.line for e in copied], [new[0].line, new[0].line])
        self.assertEqual(new[1].line.text, new[2].line.text)

    def test_rollover_preserves_each_child_write(self):
        recording = Recording.load(EVIDENCE / "rollover.json.gz")
        report = recording.report()
        self.assertEqual([r.fresh for r in report.rows], [9999, 1, 1])
        self.assertEqual(report.unknown, 0)
        self.assertEqual(report.fresh - report.fixed_skip, 2)
