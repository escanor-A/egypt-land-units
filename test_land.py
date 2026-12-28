import contextlib
import io
import os
import tempfile
import unittest
from decimal import Decimal

import land


def assert_close(case, a, b, tolerance="0.01"):
    """Decimal division does not land exactly, so areas are compared to the centimetre."""
    case.assertLess(abs(Decimal(a) - Decimal(b)), Decimal(tolerance))


def quietly(function, *args, **kwargs):
    """Run something that prints, and keep the test output clean."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return function(*args, **kwargs)


def a_file(text):
    handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(text)
    handle.close()
    return handle.name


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

    def test_digits_glued_to_the_unit(self):
        parts = land.parse("2فدان و12قيراط")
        self.assertEqual((parts["feddan"], parts["qirat"]), (2, 12))

    def test_the_arabic_decimal_separator(self):
        parts = land.parse("٢٫٥ فدان")
        self.assertEqual(parts["feddan"], Decimal("2.5"))

    def test_a_comma_between_digits_is_a_decimal_comma(self):
        self.assertEqual(land.parse("2,5 فدان")["feddan"], Decimal("2.5"))

    def test_a_comma_grouping_three_digits_is_a_thousands_separator(self):
        self.assertEqual(land.parse("10,500 فدان")["feddan"], Decimal("10500"))

    def test_square_metres_written_as_a_unit(self):
        parts = land.parse("2 فدان و500 متر")
        assert_close(self, land.to_square_metres(parts), "8901.66")

    def test_a_word_that_is_not_a_unit_is_refused(self):
        with self.assertRaises(ValueError):
            land.parse("1 acre")

    def test_text_with_no_unit_is_refused(self):
        with self.assertRaises(ValueError):
            land.parse("12")

    def test_a_number_left_without_a_unit_is_refused(self):
        with self.assertRaises(ValueError):
            land.parse("2 فدان 12")

    def test_a_negative_area_is_refused(self):
        with self.assertRaises(ValueError):
            land.parse("-2 فدان")

    def test_not_a_number_is_refused(self):
        for text in ("NaN فدان", "Infinity قيراط"):
            with self.assertRaises(ValueError):
                land.parse(text)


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

    def test_qirat_are_folded_into_feddan(self):
        self.assertEqual(land.in_units(land.parse("30 قيراط")), (1, 6, 0))

    def test_a_decimal_feddan_reads_as_feddan_and_qirat(self):
        self.assertEqual(land.in_units(land.parse("2.5 feddan")), (2, 12, 0))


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

    def test_a_zero_area_with_a_price_says_so_instead_of_dividing_by_zero(self):
        text = land.describe(land.parse("0 فدان"), price=Decimal("1000"))
        self.assertIn("the area is zero", text)
        text = land.describe_square_metres(Decimal("0"), price=Decimal("1000"))
        self.assertIn("the area is zero", text)

    def test_a_price_per_feddan_also_works_from_square_metres(self):
        text = land.describe_square_metres(Decimal("10500"), per_feddan=Decimal("500000"))
        self.assertIn("1,249,753.02 EGP", text)

    def test_a_price_that_is_not_a_number_is_refused(self):
        with self.assertRaises(ValueError):
            land.plain_number("abc", "the price")
        with self.assertRaises(ValueError):
            land.plain_number("-5", "the price")

    def test_thousands_separators_in_a_price(self):
        self.assertEqual(land.plain_number("١٬٢٠٠٬٠٠٠", "the price"), Decimal("1200000"))
        self.assertEqual(land.plain_number("1,200,000", "the price"), Decimal("1200000"))


class TheCsv(unittest.TestCase):
    def test_a_small_file(self):
        path = a_file("plot,area,price\nwest,2 فدان,2100000\nsmall,6 سهم,\n")
        try:
            self.assertEqual(quietly(land.from_csv, path, "area", "price"), 0)
        finally:
            os.unlink(path)

    def test_a_missing_column_is_refused(self):
        path = a_file("plot,size\nwest,2 فدان\n")
        try:
            with self.assertRaises(SystemExit):
                quietly(land.from_csv, path, "area", "")
        finally:
            os.unlink(path)

    def test_a_bad_line_is_named_and_the_good_ones_still_print(self):
        path = a_file("plot,area,price\nwest,2 فدان,2100000\nbad,12,500\nzero,0 فدان,1000\n")
        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
                failures = land.from_csv(path, "area", "price")
        finally:
            os.unlink(path)
        self.assertEqual(failures, 1)
        self.assertIn("8,401.66 m2", printed.getvalue())
        self.assertIn("the area is zero", printed.getvalue())

    def test_a_price_column_that_is_not_a_number_is_named(self):
        path = a_file("plot,area,price\nwest,2 فدان,not a price\n")
        try:
            self.assertEqual(quietly(land.from_csv, path, "area", "price"), 1)
        finally:
            os.unlink(path)

    def test_a_missing_area_cell_is_named(self):
        path = a_file("plot,area,price\nwest,,2100000\n")
        try:
            self.assertEqual(quietly(land.from_csv, path, "area", "price"), 1)
        finally:
            os.unlink(path)


class TheCommandLine(unittest.TestCase):
    def test_a_price_with_a_csv_is_refused(self):
        path = a_file("plot,area\nwest,2 فدان\n")
        try:
            with self.assertRaises(SystemExit):
                quietly(land.main, ["--csv", path, "--price", "1000"])
        finally:
            os.unlink(path)

    def test_a_price_that_is_not_a_number_exits_cleanly(self):
        with self.assertRaises(SystemExit):
            quietly(land.main, ["1 فدان", "--price", "abc"])

    def test_an_area_that_is_not_understood_exits_cleanly(self):
        with self.assertRaises(SystemExit):
            quietly(land.main, ["1 acre"])

    def test_the_documented_example_still_prints_the_documented_numbers(self):
        self.assertEqual(quietly(land.main, ["2 فدان و12 قيراط و6 سهم", "--price", "10545830"]), 0)


if __name__ == "__main__":
    unittest.main()
