import os
import tempfile
import unittest
from datetime import datetime

from ritiktheme import schedule
from ritiktheme.store import Entry


def E(i, start, path="x"):
    return Entry(id=i, name=i, path=path, start=start)


DAY = 6 * 60 + 30
NIGHT = 18 * 60 + 30


class Active(unittest.TestCase):
    def setUp(self):
        self.entries = [E("night", NIGHT), E("day", DAY)]  # deliberately unsorted

    def at(self, h, m=0):
        return schedule.active_entry(self.entries, h * 60 + m).id

    def test_day_night_boundaries(self):
        self.assertEqual(self.at(6, 29), "night")
        self.assertEqual(self.at(6, 30), "day")
        self.assertEqual(self.at(12), "day")
        self.assertEqual(self.at(18, 29), "day")
        self.assertEqual(self.at(18, 30), "night")
        self.assertEqual(self.at(23, 59), "night")
        self.assertEqual(self.at(0, 0), "night")  # wrap-around past midnight

    def test_single_and_empty(self):
        self.assertIsNone(schedule.active_entry([], 100))
        one = [E("only", 500)]
        for m in (0, 499, 500, 1439):
            self.assertEqual(schedule.active_entry(one, m).id, "only")

    def test_many_entries(self):
        es = [E("a", 0), E("b", 8 * 60), E("c", 13 * 60), E("d", 20 * 60 + 15)]
        want = {0: "a", 479: "a", 480: "b", 779: "b", 780: "c", 1214: "c", 1215: "d", 1439: "d"}
        for minute, ident in want.items():
            self.assertEqual(schedule.active_entry(es, minute).id, ident, minute)


class NextChange(unittest.TestCase):
    def test_next_change(self):
        es = [E("day", DAY), E("night", NIGHT)]
        e, when = schedule.next_change(es, datetime(2026, 12, 19, 16, 2))
        self.assertEqual((e.id, when), ("night", datetime(2026, 12, 19, 18, 30)))
        e, when = schedule.next_change(es, datetime(2026, 12, 19, 19, 0))
        self.assertEqual((e.id, when), ("day", datetime(2026, 12, 20, 6, 30)))
        e, when = schedule.next_change(es, datetime(2026, 12, 19, 3, 0))
        self.assertEqual((e.id, when), ("day", datetime(2026, 12, 19, 6, 30)))
        # exactly on the boundary: the change for *now* has happened, next one is later
        e, when = schedule.next_change(es, datetime(2026, 12, 19, 18, 30, 0))
        self.assertEqual((e.id, when), ("day", datetime(2026, 12, 20, 6, 30)))

    def test_year_end(self):
        es = [E("day", DAY), E("night", NIGHT)]
        e, when = schedule.next_change(es, datetime(2026, 12, 31, 23, 0))
        self.assertEqual(when, datetime(2027, 1, 1, 6, 30))

    def test_none_for_single(self):
        self.assertIsNone(schedule.next_change([E("a", 10)], datetime.now()))
        self.assertIsNone(schedule.next_change([], datetime.now()))


class Usable(unittest.TestCase):
    def test_falls_back_when_file_missing(self):
        with tempfile.TemporaryDirectory() as d:
            real = os.path.join(d, "night.png")
            with open(real, "wb") as fh:
                fh.write(b"x")
            es = [E("day", DAY, os.path.join(d, "gone.png")), E("night", NIGHT, real)]
            got = schedule.usable_entry(es, 12 * 60)  # day should show, but its file is gone
            self.assertEqual(got.id, "night")

    def test_none_when_all_missing(self):
        self.assertIsNone(schedule.usable_entry([E("a", 1, "/nope/1.png")], 5))


class SpanEnd(unittest.TestCase):
    def test_span_end(self):
        es = [E("day", DAY), E("night", NIGHT)]
        self.assertEqual(schedule.span_end(es, es[0]), NIGHT)
        self.assertEqual(schedule.span_end(es, es[1]), DAY)
        self.assertIsNone(schedule.span_end([es[0]], es[0]))


if __name__ == "__main__":
    unittest.main()
