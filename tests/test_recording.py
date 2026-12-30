import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from branchlog import Line, Machine, Point, analyze
from branchlog.recording import Recording, simulate


class RecordingTests(unittest.TestCase):
    def test_replay_preserves_evidence_instead_of_just_totals(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            simulate(1, 1).save(path)
            with self.assertRaises(FileExistsError):
                simulate(1, 2).save(path)
            recording = Recording.load(path)
        events = []
        analyze(recording.machines, recording.points, emit=events.append)
        self.assertEqual(
            [(e.machine, e.status, e.line.text) for e in events],
            [
                ("parent", "new", "ERROR"),
                ("left", "copied", "ERROR"),
                ("left", "new", "ERROR"),
                ("right", "copied", "ERROR"),
                ("right", "new", "ERROR"),
            ],
        )

    def test_every_partial_history_of_a_small_buffer(self):
        event = Line("same", "output", "repeated")
        marker = Line("same", "output", "@branchlog:cut")
        for size in range(1, 10):
            history = (event,) * (size - 1) + (marker,)
            point = Point("p", "parent", marker.text, history)
            for written in range(size + 2):
                with self.subTest(size=size, written=written):
                    window = (history + (event,) * written)[-size:]
                    child = Machine("child", point.id, window)
                    report = analyze([child], [point])
                    if written < size:
                        self.assertEqual(report.fresh, written)
                        self.assertEqual(report.inherited, size - 1 - written)
                    else:
                        self.assertEqual(report.unknown, size)
                        self.assertEqual(report.fresh, 0)
