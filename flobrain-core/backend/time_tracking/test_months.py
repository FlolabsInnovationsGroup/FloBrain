from datetime import date
from django.test import SimpleTestCase, override_settings
from .months import InvalidMonth, month_window, parse_month

TODAY = date(2026, 12, 9)


class ParseMonthTests(SimpleTestCase):
    def test_valid(self):
        self.assertEqual(parse_month("2026-12", TODAY), (2026, 12))
        self.assertEqual(parse_month("2024-12", TODAY), (2024, 12))  # 24 back

    def test_bad_formats(self):
        for bad in ["2026-13", "2026-00", "2026-1", "26-12", "2026/12", "2026-12-01", " 2026-12", ""]:
            with self.subTest(bad), self.assertRaises(InvalidMonth):
                parse_month(bad, TODAY)

    def test_future(self):
        with self.assertRaises(InvalidMonth):
            parse_month("2027-01", TODAY)

    def test_25_months_back(self):
        with self.assertRaises(InvalidMonth):
            parse_month("2024-11", TODAY)


@override_settings(REPORT_TIMEZONE="Africa/Nairobi", WEEK_START_DAY=0)
class MonthWindowTests(SimpleTestCase):
    def test_boundaries_and_weeks(self):
        w = month_window(2026, 2)
        self.assertEqual(w.end_date, date(2026, 2, 28))
        self.assertEqual(len(w.days()), 28)
        weeks = w.weeks()
        self.assertEqual(weeks[0]["start_date"], date(2026, 2, 1))
        self.assertEqual(weeks[-1]["end_date"], date(2026, 2, 28))
        self.assertEqual(w.end, weeks[-1]["end"])

    def test_december_rolls_year(self):
        self.assertEqual(month_window(2026, 12).end.date(), date(2027, 1, 1))