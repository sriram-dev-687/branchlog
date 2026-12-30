import unittest
from itertools import product

from branchlog import Line, Machine, Point, analyze

A = Line("12:00", "output", "GET /")
B = Line("12:00", "output", "GET /health")


def classify(before, after, child):
    point = Point("p1", "parent", None, before, after)
    events = []
    analyze([Machine("child", "p1", child)], [point], emit=events.append)
    return [event.status for event in events]


class CaptureWindowTests(unittest.TestCase):
    def test_unmodified_workload_can_have_an_exact_boundary(self):
        self.assertEqual(classify((A,), (A,), (A, A)), ["copied", "new"])

    def test_only_uncertain_lines_are_withheld(self):
        self.assertEqual(
            classify((A,), (A, A, B), (A, A, A)), ["copied", "unknown", "new"]
        )

    def test_reset_or_full_ring_has_no_known_offset(self):
        self.assertEqual(classify((A,), (B,), (A,)), ["unknown"])
        self.assertEqual(classify((A,), (A,), (B,)), ["unknown"])
        self.assertEqual(classify((A,), (A,), (A,) * 10_000), ["unknown"] * 10_000)

    def test_all_small_indistinguishable_histories(self):
        # Generate the *same observations* from different real fork instants.
        # A verdict is justified only if all possible worlds agree.
        histories = [s for n in range(4) for s in product((A, B), repeat=n)]
        worlds = {}
        for before, during, fresh in product(histories, repeat=3):
            after = before + during
            if len(after) > 3:
                continue
            for cut in range(len(before), len(after) + 1):
                child = after[:cut] + fresh
                if len(child) <= 3:
                    worlds.setdefault((before, after, child), set()).add(cut)
        for observations, cuts in worlds.items():
            expected = []
            for i in range(len(observations[2])):
                labels = {"copied" if i < cut else "new" for cut in cuts}
                expected.append(labels.pop() if len(labels) == 1 else "unknown")
            self.assertEqual(classify(*observations), expected, observations)
