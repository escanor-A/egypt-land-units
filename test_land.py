import os
import tempfile
import unittest
from decimal import Decimal

import land


def assert_close(case, a, b, tolerance="0.01"):
    """Decimal division does not land exactly, so areas are compared to the centimetre."""
    case.assertLess(abs(Decimal(a) - Decimal(b)), Decimal(tolerance))


class TheUnits(unittest.TestCase):
    """The published numbers, so a change in the code cannot pass quietly."""

    def test_a_feddan_is_4200_83_square_metres(self):
        self.assertEqual(land.FEDDAN_M2, Decimal("4200.83"))

    def test_twenty_four_qirat_make_a_feddan(self):
        self.assertEqual(land.QIRAT_PER_FEDDAN, 24)
        assert_close(self, land.QIRAT_M2 * 24, land.FEDDAN_M2)

    def test_twenty_four_sahm_make_a_qirat(self):
        self.assertEqual(land.SAHM_PER_QIRAT, 24)
        assert_close(self, land.SAHM_M2 * 24, land.QIRAT_M2)


class ReadingAnArea(unittest.TestCase):
    def test_one_feddan(self):
        parts = land.parse("1 فدان")
        self.assertEqual(parts["feddan"], 1)
        self.assertEqual(land.to_square_metres(parts), land.FEDDAN_M2)

    def test_a_unit_without_a_number_means_one(self):
        parts = land.parse("فدان")
        self.assertEqual(parts["feddan"], 1)

    def test_qirat_alone(self):
        parts = land.parse("12 قيراط")
        self.assertEqual(parts["qirat"], 12)
        self.assertEqual(parts["feddan"], 0)

    def test_the_three_units_together(self):
        parts = land.parse("2 فدان و12 قيراط و6 سهم")
        self.assertEqual((parts["feddan"], parts["qirat"], parts["sahm"]), (2, 12, 6))
        assert_close(self, land.to_square_metres(parts), "10545.83")

    def test_twenty_four_qirat_is_one_feddan(self):
        assert_close(self, land.to_square_metres(land.parse("24 قيراط")), land.FEDDAN_M2)

    def test_576_sahm_is_one_feddan(self):
        assert_close(self, land.to_square_metres(land.parse("576 سهم")), land.FEDDAN_M2)

    def test_a_decimal_feddan(self):
        parts = land.parse("2.5 feddan")
        self.assertEqual(parts["feddan"], Decimal("2.5"))

    def test_english_words(self):
        parts = land.parse("3 feddan 12 qirat 6 sahm")
        self.assertEqual((parts["feddan"], parts["qirat"], parts["sahm"]), (3, 12, 6))

    def test_arabic_indic_digits(self):
        self.assertEqual(land.to_square_metres(land.parse("١٢ قيراط")),
                         land.to_square_metres(land.parse("12 قيراط")))

    def test_a_word_that_is_not_a_unit_is_refused(self):
        with self.assertRaises(ValueError):
            land.parse("1 acre")

    def test_text_with_no_unit_is_refused(self):
        with self.assertRaises(ValueError):
            land.parse("12")


class GoingBack(unittest.TestCase):
    def test_one_feddan_in_parts(self):
        parts = land.from_square_metres(land.FEDDAN_M2)
        self.assertEqual((parts["feddan"], parts["qirat"], parts["sahm"]), (1, 0, 0))

    def test_a_feddan_and_a_half(self):
        parts = land.from_square_metres(land.FEDDAN_M2 * Decimal("1.5"))
        self.assertEqual(parts["feddan"], 1)
        self.assertEqual(parts["qirat"], 12)

    def test_the_leftover_metres_are_reported(self):
        parts = land.from_square_metres(Decimal("10500"))
        self.assertEqual((parts["feddan"], parts["qirat"], parts["sahm"]), (2, 11, 23))
        self.assertTrue(Decimal(0) <= parts["rest"] < land.SAHM_M2)

    def test_the_round_trip_keeps_the_area(self):
        for square_metres in ("1", "7.29", "175.03", "4200.83", "10500", "123456.78"):
            parts = land.from_square_metres(Decimal(square_metres))
            back = (parts["feddan"] * land.FEDDAN_M2
                    + parts["qirat"] * land.QIRAT_M2
                    + parts["sahm"] * land.SAHM_M2
                    + parts["rest"])
            self.assertLess(abs(back - Decimal(square_metres)), Decimal("0.01"), square_metres)


class Money(unittest.TestCase):
    def test_price_per_square_metre(self):
        parts = land.parse("1 فدان")
        text = land.describe(parts, price=Decimal("900000"))
        self.assertIn("214.24 EGP per m2", text)

    def test_price_per_feddan_gives_the_total(self):
        parts = land.parse("2 فدان")
        text = land.describe(parts, per_feddan=Decimal("500000"))
        self.assertIn("1,000,000.00 EGP", text)

    def test_no_price_no_money_line(self):
        self.assertNotIn("EGP", land.describe(land.parse("1 فدان")))


class TheCsv(unittest.TestCase):
    def test_a_small_file(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        handle.write("plot,area,price\nwest,2 فدان,2100000\nsmall,6 سهم,\n")
        handle.close()
        try:
            land.from_csv(handle.name, "area", "price")
        finally:
            os.unlink(handle.name)

    def test_a_missing_column_is_refused(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
        handle.write("plot,size\nwest,2 فدان\n")
        handle.close()
        try:
            with self.assertRaises(SystemExit):
                land.from_csv(handle.name, "area", "")
        finally:
            os.unlink(handle.name)


if __name__ == "__main__":
    unittest.main()
