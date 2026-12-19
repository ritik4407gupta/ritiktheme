import unittest

from ritiktheme.errors import UserError
from ritiktheme.timeutil import format_duration, format_time, parse_time


class ParseTime(unittest.TestCase):
    def test_12_hour_forms(self):
        cases = {
            "6:30 AM": 6 * 60 + 30,
            "6:30am": 6 * 60 + 30,
            "6.30 pm": 18 * 60 + 30,
            "6:30 p.m.": 18 * 60 + 30,
            "7 PM": 19 * 60,
            "7pm": 19 * 60,
            "630 pm": 18 * 60 + 30,
            "12 AM": 0,
            "12:00 AM": 0,
            "12 PM": 12 * 60,
            "12:59 PM": 12 * 60 + 59,
            "1 a": 60,
            "11:59 PM": 23 * 60 + 59,
            "noon": 12 * 60,
            "Midnight": 0,
            "  9:05   Am ": 9 * 60 + 5,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_time(text), expected)

    def test_24_hour_input_is_accepted_when_unambiguous(self):
        self.assertEqual(parse_time("18:30"), 18 * 60 + 30)
        self.assertEqual(parse_time("0:15"), 15)
        self.assertEqual(parse_time("1830"), 18 * 60 + 30)

    def test_rejects_ambiguous_or_invalid(self):
        for text in ["", "6:30", "6", "630", "13 PM", "0 AM", "6:60 AM", "25:00", "abc", "6:5 AM", "99"]:
            with self.subTest(text=text):
                with self.assertRaises(UserError):
                    parse_time(text)

    def test_error_is_friendly(self):
        with self.assertRaises(UserError) as ctx:
            parse_time("6:30")
        self.assertIn("AM or PM", ctx.exception.message)
        self.assertTrue(ctx.exception.hint)


class FormatTime(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_time(0), "12:00 AM")
        self.assertEqual(format_time(6 * 60 + 30), "06:30 AM")
        self.assertEqual(format_time(12 * 60), "12:00 PM")
        self.assertEqual(format_time(18 * 60 + 30), "06:30 PM")
        self.assertEqual(format_time(23 * 60 + 59), "11:59 PM")

    def test_roundtrip_every_minute(self):
        for m in range(1440):
            self.assertEqual(parse_time(format_time(m)), m)

    def test_duration(self):
        self.assertEqual(format_duration(30), "less than a minute")
        self.assertEqual(format_duration(90 * 60), "1 hr 30 min")
        self.assertEqual(format_duration(3600), "1 hr")
        self.assertEqual(format_duration(5 * 60), "5 min")


if __name__ == "__main__":
    unittest.main()
