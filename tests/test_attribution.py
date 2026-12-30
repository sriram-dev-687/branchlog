import unittest
from dataclasses import replace

from branchlog import Line, Machine, Point, analyze

ERROR = Line("12:00", "output", "ERROR")
CUT = Line("12:01", "output", "@branchlog:alpha")
BASE = (ERROR, CUT)
ROOT = Machine("root", None, BASE)
POINT = Point("p1", "root", CUT.text, BASE)


class AttributionTests(unittest.TestCase):
    def test_same_text_and_timestamp_are_not_event_ids(self):
        machines = [
            ROOT,
            Machine("a", "p1", BASE + (ERROR,)),
            Machine("b", "p1", BASE + (ERROR,)),
        ]
        report = analyze(machines, [POINT])
        self.assertEqual((report.raw, report.distinct_text, report.fresh), (5, 1, 3))
        self.assertEqual((report.inherited, report.unknown), (2, 0))

    def test_rolling_buffer_breaks_fixed_prefix_but_not_marker(self):
        child = Machine("a", "p1", (CUT, ERROR, ERROR))
        report = analyze([ROOT, child], [POINT])
        self.assertEqual(report.fixed_skip, 2)
        self.assertEqual(report.fresh, 3)
        self.assertEqual(report.rows[1].inherited, 0)

    def test_nested_fork_uses_immediate_point_not_oldest_marker(self):
        second = Line("12:03", "output", "@branchlog:beta")
        history = BASE + (ERROR, second)
        parent = Machine("a", "p1", history)
        grandchild = Machine("b", "p2", history + (ERROR,))
        report = analyze(
            [ROOT, parent, grandchild], [POINT, Point("p2", "a", second.text, history)]
        )
        self.assertEqual((report.fresh, report.inherited, report.unknown), (3, 3, 0))

    def test_unreliable_history_never_becomes_a_confirmed_event(self):
        for lines in [
            (ERROR,),
            (ERROR, CUT, CUT),
            (replace(ERROR, text="OTHER"), CUT, ERROR),
        ]:
            with self.subTest(lines=lines):
                report = analyze([ROOT, Machine("a", "p1", lines)], [POINT])
                self.assertEqual(report.fresh, 1)
                self.assertEqual(
                    report.rows[1].unknown, sum(line != CUT for line in lines)
                )
                self.assertTrue(report.rows[1].reason)

    def test_unrecorded_point_is_not_mistaken_for_a_root(self):
        report = analyze([Machine("a", "absent", (ERROR,))], [])
        self.assertEqual((report.fresh, report.unknown), (0, 1))

    def test_two_reads_of_one_machine_cannot_be_summed(self):
        with self.assertRaises(ValueError):
            analyze([ROOT, ROOT], [POINT])

    def test_same_text_on_stderr_is_not_a_control_record(self):
        child = Machine("a", "p1", BASE + (replace(CUT, stream="errors"),))
        self.assertEqual(analyze([ROOT, child], [POINT]).fresh, 2)
